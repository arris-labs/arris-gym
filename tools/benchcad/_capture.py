"""Freeze single-shot Responses API attempts and extracted programs for the matched tasks."""

from __future__ import annotations

import gzip
import json
import os
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from decimal import Decimal
from pathlib import Path
from typing import Literal

from benchcad._bundle import _Manifest, _Prediction, _Record, _sha, _Sha256, _Task, _text_sha
from benchcad._matched import _MATCHED
from benchcad._responses import _MODELS, _Attempt, _reserve_cost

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


def _validated_inputs(bundle: Path, manifest_bytes: bytes) -> tuple[dict[str, bytes], bytes]:
    if manifest_bytes != (_MATCHED / "manifest.json").read_bytes():
        raise ValueError("capture requires the committed matched manifest")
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


def _write(path: Path, data: bytes) -> None:
    """Publish a complete file, with contents and directory entry synced."""
    staging = path.with_suffix(path.suffix + ".tmp")
    with staging.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    staging.replace(path)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _attempt_path(out: Path, model: str, record_id: str) -> Path:
    return out / model / "attempts" / f"{record_id}.json"


def _record_attempt(
    path: Path,
    respond: _Respond,
    model: str,
    system: str,
    user: str,
    render: bytes,
) -> None:
    attempt = respond(model, system, user, render)
    _write(path, attempt.model_dump_json().encode("utf-8") + b"\n")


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
) -> Decimal:
    reserved = prior
    # Interleave arms in record ID order before dispatch. Reserve and journal
    # each request before any thread can submit it. Never release reservations.
    with (
        (out / "reservations.jsonl").open("x", encoding="utf-8", newline="\n") as journal,
        ThreadPoolExecutor(max_workers=workers) as pool,
    ):
        active: set[Future[None]] = set()
        for record_id, render in renders.items():
            for model in _MODELS:
                cost = _reserve_cost(model)
                if reserved + cost > budget:
                    # Close the budget for the rest of this run.
                    for future in active:
                        future.result()
                    return reserved
                while len(active) >= workers:
                    finished, active = wait(active, return_when=FIRST_COMPLETED)
                    for future in finished:
                        future.result()
                reserved += cost
                journal.write(
                    json.dumps({"record_id": record_id, "model": model, "reserved_usd": str(cost)})
                    + "\n"
                )
                journal.flush()
                os.fsync(journal.fileno())
                active.add(
                    pool.submit(
                        _record_attempt,
                        _attempt_path(out, model, record_id),
                        respond,
                        model,
                        system,
                        user,
                        render,
                    )
                )
        for future in active:
            future.result()
    return reserved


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
    prior: Decimal,
    workers: int,
    prompt: Callable[[bytes, bytes], tuple[str, str]],
    respond: _Respond,
    extract: Callable[[str], bytes],
) -> None:
    """Check frozen inputs and budget before sending any requests, then freeze all outcomes."""
    if not (budget.is_finite() and prior.is_finite() and 0 <= prior <= budget):
        raise ValueError("budget and prior reservation must be finite USD amounts within the limit")
    if workers < 1:
        raise ValueError("workers must be positive")
    manifest_bytes = (bundle / "manifest.json").read_bytes()
    renders, first_target = _validated_inputs(bundle, manifest_bytes)
    system, user = prompt(first_target, next(iter(renders.values())))
    prompt_text = json.dumps({"system": system, "user": user}, ensure_ascii=False, sort_keys=True)
    if _text_sha(prompt_text) != _PROMPT_SHA256:
        raise ValueError("capture requires the pinned default pilot prompt")

    out.mkdir(parents=True, exist_ok=False)
    _write(out / "manifest.json", manifest_bytes)
    for model in _MODELS:
        (out / model / "attempts").mkdir(parents=True)
    reserved = _capture_requests(
        out,
        renders,
        system,
        user,
        budget=budget,
        prior=prior,
        workers=workers,
        respond=respond,
    )
    manifest = _Manifest.model_validate_json(manifest_bytes)
    summary = {
        "manifest_sha256": _sha(manifest_bytes),
        "prompt_sha256": _PROMPT_SHA256,
        "reservations_sha256": _sha((out / "reservations.jsonl").read_bytes()),
        "budget_usd": str(budget),
        "prior_reserved_usd": str(prior),
        "total_reserved_usd": str(reserved),
        "arms": {
            model: _freeze_arm(out, model, manifest, prompt_text, extract) for model in _MODELS
        },
    }
    _write(out / "capture.json", (json.dumps(summary, indent=2, sort_keys=True) + "\n").encode())
