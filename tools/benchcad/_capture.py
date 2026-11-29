"""Freeze single-shot Responses API attempts and extracted programs for the matched tasks."""

from __future__ import annotations

import gzip
import json
import os
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from decimal import Decimal
from pathlib import Path
from threading import Event
from typing import Literal

from benchcad._budget import (
    _EXPANSION_MODELS,
    _EXPANSION_TASKS_PER_ARM,
    _append_reservation,
    _check_input_estimate,
    _RateSnapshot,
    _sync_directory,
    _write,
)
from benchcad._bundle import _Manifest, _Prediction, _Record, _sha, _Sha256, _Task, _text_sha
from benchcad._matched import _EXPANSION, _MATCHED, _Cohort
from benchcad._responses import _MODELS, _SERVICE_TIER, _Attempt, _reserve_cost

_DEFAULT_WORKERS = 8
_PROMPT_SHA256 = "eb94505e1d3e73fa17a54abc4f84e7d3765e9b31dd194633d9cc2823c90391f0"
_LICENCE = "OpenAI API terms"
_Respond = Callable[[str, str, str, bytes], _Attempt]


class _CaptureRow(_Record):
    source: str
    licence: str
    target_sha256: _Sha256
    attempt: _Attempt | None
    skipped: Literal["budget"] | None = None
    extraction_error: str | None = None


def _expansion_probes(
    probes: Path, rate_bytes: bytes, rates: _RateSnapshot
) -> tuple[Decimal, dict[str, bytes]]:
    if (probes / "capture-started").exists():
        raise ValueError("this probe run already admitted an expansion capture")
    if (probes / "rates.json").read_bytes() != rate_bytes:
        raise ValueError("expansion capture rate snapshot differs from the probes")
    evidence = {name: (probes / name).read_bytes() for name in ("reservations.jsonl", "probe.png")}
    expected = [
        {
            "record_id": "probe",
            "model": model,
            "reserved_usd": str(rates.models[model]._reserve_cost()),
        }
        for model in _EXPANSION_MODELS
    ]
    if [json.loads(line) for line in evidence["reservations.jsonl"].splitlines()] != expected:
        raise ValueError("expansion probe reservations differ from the rate snapshot")
    prior = sum((Decimal(row["reserved_usd"]) for row in expected), Decimal(0))
    for model in _EXPANSION_MODELS:
        name = f"{model}.json"
        evidence[name] = (probes / name).read_bytes()
        attempt = _Attempt.model_validate_json(evidence[name])
        response = attempt.response
        if (
            attempt.request.model != model
            or attempt.request.render_sha256 != _sha(evidence["probe.png"])
            or attempt.delivery_uncertain
            or attempt.failure is not None
            or response is None
            or (response.status, response.model, response.service_tier)
            != ("completed", model, _SERVICE_TIER)
            or response.usage is None
            or response.usage.input_tokens is None
        ):
            raise ValueError(f"expansion probe lacks confirmed model, tier or usage: {model}")
        _check_input_estimate(attempt)
    return prior, evidence


def _claim_capture(probes: Path) -> None:
    # An interrupted capture cannot spend again under this run's probe reservations.
    try:
        with (probes / "capture-started").open("xb") as marker:
            os.fsync(marker.fileno())
    except FileExistsError as exc:
        raise ValueError("this probe run already admitted an expansion capture") from exc
    _sync_directory(probes)


def _validated_inputs(
    bundle: Path, manifest_bytes: bytes, cohort: _Cohort
) -> tuple[dict[str, bytes], bytes]:
    frozen = _EXPANSION if cohort == "expansion" else _MATCHED
    if manifest_bytes != (frozen / "manifest.json").read_bytes():
        raise ValueError(f"capture requires the committed {cohort} manifest")
    manifest = _Manifest.model_validate_json(manifest_bytes)
    renders: dict[str, bytes] = {}
    first_target = b""
    for task in manifest.tasks:
        record_id = task.record_id
        render = (bundle / "renders" / f"{record_id}.png").read_bytes()
        target = (bundle / "targets" / f"{record_id}.step").read_bytes()
        if _sha(render) != task.render_sha256:
            raise ValueError(f"render file hash differs at {record_id}")
        if _sha(target) != task.target_sha256:
            raise ValueError(f"target file hash differs at {record_id}")
        if not renders:
            first_target = target
        renders[record_id] = render
    return renders, first_target


def _attempt_path(out: Path, model: str, record_id: str) -> Path:
    return out / model / "attempts" / f"{record_id}.json"


def _record_attempt(
    path: Path,
    respond: _Respond,
    model: str,
    system: str,
    user: str,
    render: bytes,
    estimate_failed: Event | None,
) -> str | None:
    if estimate_failed is not None and estimate_failed.is_set():
        return None
    attempt = respond(model, system, user, render)
    overage = None
    if estimate_failed is not None:
        try:
            _check_input_estimate(attempt)
        except ValueError as exc:
            estimate_failed.set()
            overage = str(exc)
    _write(path, attempt.model_dump_json().encode("utf-8") + b"\n")
    return overage


def _capture_requests(
    out: Path,
    renders: dict[str, bytes],
    system: str,
    user: str,
    *,
    budget: Decimal,
    prior: Decimal,
    workers: int,
    respond: _Respond,
    models: tuple[str, ...],
    rates: _RateSnapshot | None,
) -> tuple[Decimal, str | None]:
    reserved = prior
    stopped = None
    estimate_failed = None if rates is None else Event()
    # Interleave arms in official record ID order. Persist each reservation before dispatch.
    requests = (
        (record_id, render, model) for record_id, render in renders.items() for model in models
    )
    with (
        (out / "reservations.jsonl").open("x", encoding="utf-8", newline="\n") as journal,
        ThreadPoolExecutor(max_workers=workers) as pool,
    ):
        _sync_directory(out)
        active: list[Future[str | None]] = []
        for record_id, render, model in requests:
            if len(active) >= workers:
                wait(active, return_when=FIRST_COMPLETED)
            for future in [future for future in active if future.done()]:
                active.remove(future)
                if stopped := future.result():
                    break
            if estimate_failed is not None and estimate_failed.is_set():
                break
            cost = _reserve_cost(model) if rates is None else rates.models[model]._reserve_cost()
            if reserved + cost > budget:
                break
            reserved += cost
            _append_reservation(journal, record_id, model, cost)
            # The estimate can fail while a reservation is syncing. It still counts.
            if estimate_failed is not None and estimate_failed.is_set():
                break
            active.append(
                pool.submit(
                    _record_attempt,
                    _attempt_path(out, model, record_id),
                    respond,
                    model,
                    system,
                    user,
                    render,
                    estimate_failed,
                )
            )
        for future in active:
            overage = future.result()
            stopped = stopped or overage
    return reserved, stopped


def _extract_row(
    task: _Task,
    model: str,
    prompt_text: str,
    attempt: _Attempt | None,
    extract: Callable[[str], bytes],
) -> tuple[_CaptureRow, _Prediction]:
    response = None if attempt is None else attempt.response
    raw = None if response is None else response._text
    program = None
    error = None
    failure: Literal["generation_failed", "extraction_failed"] | None = None
    if raw is None:
        failure = "generation_failed"
    else:
        try:
            program = extract(raw).decode("utf-8")
        except (OSError, RuntimeError, ValueError) as exc:
            failure = "extraction_failed"
            error = type(exc).__name__

    meta = None if attempt is None else attempt.request
    row = _CaptureRow(
        record_id=task.record_id,
        source=task.source,
        licence=task.licence,
        target_sha256=task.target_sha256,
        attempt=attempt,
        skipped="budget" if attempt is None else None,
        extraction_error=error,
    )
    prediction = _Prediction(
        record_id=task.record_id,
        model=model,
        model_revision="unavailable" if response is None else response.model,
        licence=_LICENCE,
        prompt=prompt_text,
        prompt_sha256=_PROMPT_SHA256,
        render_sha256=task.render_sha256,
        decoding={}
        if meta is None
        else {
            "max_output_tokens": meta.max_output_tokens,
            "image_detail": meta.image_detail,
            "reasoning_effort": meta.reasoning_effort,
            "service_tier": meta.service_tier,
        },
        raw_response=raw,
        raw_response_sha256=_text_sha(raw),
        program=program,
        program_sha256=_text_sha(program),
        failure=failure,
    )
    return row, prediction


def _freeze_arm(
    out: Path,
    model: str,
    manifest: _Manifest,
    prompt_text: str,
    extract: Callable[[str], bytes],
) -> dict[str, str | int]:
    responses = []
    predictions = []
    attempted = 0
    for task in manifest.tasks:
        path = _attempt_path(out, model, task.record_id)
        attempt = _Attempt.model_validate_json(path.read_bytes()) if path.is_file() else None
        if attempt is not None:
            if (attempt.request.model, attempt.request.render_sha256) != (
                model,
                task.render_sha256,
            ):
                raise ValueError(f"response request differs at {model}/{task.record_id}")
            attempted += 1
        row, prediction = _extract_row(task, model, prompt_text, attempt, extract)
        responses.append(row.model_dump_json().encode("utf-8") + b"\n")
        predictions.append(prediction.model_dump_json().encode("utf-8") + b"\n")

    archive = gzip.compress(b"".join(responses), mtime=0)
    rows = b"".join(predictions)
    _write(out / model / "responses.jsonl.gz", archive)
    _write(out / model / "predictions.jsonl", rows)
    return {
        "records": len(manifest.tasks),
        "attempted": attempted,
        "responses_sha256": _sha(archive),
        "predictions_sha256": _sha(rows),
    }


def _capture_matched(
    bundle: Path,
    out: Path,
    *,
    budget: Decimal,
    prior: Decimal | None = None,
    workers: int,
    prompt: Callable[[bytes, bytes], tuple[str, str]],
    respond: _Respond,
    extract: Callable[[str], bytes],
    cohort: _Cohort = "matched",
    rate_snapshot: Path | None = None,
    probes: Path | None = None,
) -> None:
    """Check frozen inputs and budget before sending any requests, then freeze all outcomes."""
    models = _MODELS
    rate_bytes = None
    rates = None
    probe_evidence: dict[str, bytes] = {}
    if cohort == "expansion":
        if rate_snapshot is None or probes is None or prior is not None:
            raise ValueError(
                "expansion requires --rate-snapshot and --probes for prior reservations"
            )
        models = _EXPANSION_MODELS
        rate_bytes = rate_snapshot.read_bytes()
        rates = _RateSnapshot.model_validate_json(rate_bytes)
        prior, probe_evidence = _expansion_probes(probes, rate_bytes, rates)
        rates._check_budget(budget, prior, _EXPANSION_TASKS_PER_ARM)
    elif rate_snapshot is not None or probes is not None or prior is None:
        raise ValueError("the matched cohort requires --prior-reserved-usd")
    if not (budget.is_finite() and prior.is_finite() and 0 <= prior <= budget):
        raise ValueError("budget and prior reservation must be finite USD amounts within the limit")
    if workers < 1:
        raise ValueError("workers must be positive")
    manifest_bytes = (bundle / "manifest.json").read_bytes()
    renders, first_target = _validated_inputs(bundle, manifest_bytes, cohort)
    system, user = prompt(first_target, next(iter(renders.values())))
    prompt_text = json.dumps({"system": system, "user": user}, ensure_ascii=False, sort_keys=True)
    if _text_sha(prompt_text) != _PROMPT_SHA256:
        raise ValueError("capture requires the pinned default pilot prompt")

    out.mkdir(parents=True, exist_ok=False)
    _write(out / "manifest.json", manifest_bytes)
    if rates is not None:
        assert probes is not None
        assert rate_bytes is not None
        _claim_capture(probes)
        _write(out / "rates.json", rate_bytes)
        (out / "probes").mkdir()
        for name, data in probe_evidence.items():
            _write(out / "probes" / name, data)
        _sync_directory(out.parent)
    for model in models:
        (out / model / "attempts").mkdir(parents=True)
    reserved, stopped = _capture_requests(
        out,
        renders,
        system,
        user,
        budget=budget,
        prior=prior,
        workers=workers,
        respond=respond,
        models=models,
        rates=rates,
    )
    manifest = _Manifest.model_validate_json(manifest_bytes)
    summary: dict[str, object] = {
        "manifest_sha256": _sha(manifest_bytes),
        "prompt_sha256": _PROMPT_SHA256,
        "reservations_sha256": _sha((out / "reservations.jsonl").read_bytes()),
        "budget_usd": str(budget),
        "prior_reserved_usd": str(prior),
        "total_reserved_usd": str(reserved),
        "arms": {
            model: _freeze_arm(out, model, manifest, prompt_text, extract) for model in models
        },
    }
    if rate_bytes is not None:
        summary["rates_sha256"] = _sha(rate_bytes)
        summary["probes_sha256"] = {name: _sha(data) for name, data in probe_evidence.items()}
        summary["budget_stop"] = stopped
    _write(out / "capture.json", (json.dumps(summary, indent=2, sort_keys=True) + "\n").encode())
    if stopped is not None:
        raise ValueError(stopped)
