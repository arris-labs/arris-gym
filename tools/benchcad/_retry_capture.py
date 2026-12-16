"""Capture bounded Vision2Code retries from the frozen eligibility evidence."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

from arris_gym import Sandbox, Status
from benchcad._budget import _write
from benchcad._bundle import _by_id, _Frozen, _Prediction, _read_rows, _sha, _Sha256, _text_sha
from benchcad._responses import _Attempt, _PreparedRequest
from benchcad._retry_baseline import _RETRIES, _Eligible, _ProgramDiagnostic
from benchcad._retry_dispatch import _Call, _DispatchStopped, _own_dispatch, _RetryDispatch
from benchcad._retry_requests import (
    _ATTEMPTS,
    _build_probe,
    _build_retry,
    _retry_schedule,
    _retry_usage,
    _RetryRates,
    _validate_probe,
)


class _Eligibility(_Frozen):
    eligible: tuple[_Eligible, ...]


@dataclass(frozen=True)
class _Original:
    eligible: _Eligible
    program: str
    prompt: str
    render: bytes


class _RetryObservation(_Frozen):
    call: _Call
    source: str
    licence: str
    target_sha256: _Sha256
    raw_response_sha256: _Sha256 | None = None
    program: str | None = None
    program_sha256: _Sha256 | None = None
    diagnostic: _ProgramDiagnostic | None = None
    failure: Literal["delivery_failed", "missing", "blank", "extraction_failed"] | None = None
    message: str = ""
    observed_usd: Decimal | None = None


def _load_originals(base: Path) -> list[_Original]:
    payload = (base / "eligibility.json").read_bytes()
    if payload != (_RETRIES / "eligibility.json").read_bytes():
        raise ValueError("the prepared eligibility differs from the frozen diagnostics")
    predictions: dict[tuple[str, str], dict[str, _Prediction]] = {}
    originals = []
    for row in _Eligibility.model_validate_json(payload).eligible:
        arm = row.cohort, row.original_model
        if arm not in predictions:
            path = base / row.cohort / row.original_model / "predictions.jsonl"
            predictions[arm] = _by_id(_read_rows(path, _Prediction), "retry original")
        prediction = predictions[arm].get(row.record_id)
        if (
            row.diagnostic.status is Status.OK
            or prediction is None
            or prediction.program is None
            or prediction._outcome() != "program"
            or (
                prediction.model,
                prediction.program_sha256,
                prediction.prompt_sha256,
                prediction.render_sha256,
            )
            != (row.original_model, row.program_sha256, row.prompt_sha256, row.render_sha256)
        ):
            raise ValueError(f"the original program or prompt differs at {row.record_id}")
        render = (base / row.cohort / "renders" / f"{row.record_id}.png").read_bytes()
        if _sha(render) != row.render_sha256:
            raise ValueError(f"the original render differs at {row.record_id}")
        originals.append(_Original(row, prediction.program, prediction.prompt, render))
    return originals


def _run_program(program: str) -> _ProgramDiagnostic:
    # Each attempt uses a new Sandbox so repeated text also gets a fresh worker.
    with Sandbox() as sandbox:
        result = sandbox.run(program, dialect="cq")
    refusal = result.refusal
    return _ProgramDiagnostic(
        status=result.status,
        message=result.message,
        refusal_kind=None if refusal is None else refusal.kind,
        entities=() if refusal is None else refusal.entities,
    )


def _observe(
    call: _Call,
    original: _Eligible,
    prepared: _PreparedRequest,
    attempt: _Attempt,
    rates: _RetryRates,
    extract: Callable[[str], bytes],
) -> _RetryObservation:
    response = attempt.response
    raw = None if response is None else response._text
    row = _RetryObservation(
        call=call,
        source=original.source,
        licence=original.licence,
        target_sha256=original.target_sha256,
        raw_response_sha256=_text_sha(raw),
    )
    try:
        cost = _retry_usage(prepared, attempt, rates)
    except ValueError as exc:
        return row.model_copy(update={"failure": "delivery_failed", "message": str(exc)})
    row = row.model_copy(update={"observed_usd": cost})
    if response is None or response.status not in ("completed", "incomplete"):
        return row.model_copy(update={"failure": "delivery_failed"})
    if raw is None:
        return row.model_copy(update={"failure": "missing"})
    try:
        program = extract(raw).decode("utf-8")
    except (OSError, RuntimeError, UnicodeError) as exc:
        return row.model_copy(update={"failure": "extraction_failed", "message": str(exc)})
    row = row.model_copy(update={"program": program, "program_sha256": _text_sha(program)})
    if not program.strip():
        return row.model_copy(update={"failure": "blank"})
    # Let the warden finish its bounded job during an interrupt before releasing
    # capture ownership. An interrupted local evaluation may be repeated.
    with ThreadPoolExecutor(max_workers=1) as pool:
        diagnostic = pool.submit(_run_program, program).result()
    return row.model_copy(update={"diagnostic": diagnostic})


def _persist(path: Path, data: bytes) -> None:
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"retry capture evidence differs at {path.name}")
        return
    # A previous owner may have stopped before atomically publishing the file.
    path.with_suffix(path.suffix + ".tmp").unlink(missing_ok=True)
    _write(path, data)


def _deliver(
    owner: _RetryDispatch,
    call: _Call,
    prepared: _PreparedRequest,
    transport: Callable[[_PreparedRequest], _Attempt],
) -> _Attempt | None:
    if call in owner._history:
        if owner._request_bodies[call] != prepared.body:
            raise ValueError("the request body differs from the existing retry reservation")
        return owner._history[call]
    return owner._dispatch(call, lambda: transport(prepared), request_body=prepared.body)


def _capture_retries(
    base: Path,
    rate_path: Path,
    out: Path,
    *,
    transport: Callable[[_PreparedRequest], _Attempt],
    extract: Callable[[str], bytes],
) -> None:
    """Verify the prepared inputs and send only calls allowed by ADR-0057."""
    originals = _load_originals(base)
    rates = _RetryRates._load(rate_path, date.today())
    schedule = _retry_schedule([original.eligible for original in originals], rates)
    with _own_dispatch(out, schedule) as owner:
        _persist(out / "rates.json", (rates.model_dump_json() + "\n").encode())
        owner._check_stop()
        for call in schedule:
            if call.cohort == "probe":
                attempt = _deliver(owner, call, _build_probe(call), transport)
                if attempt is None:
                    raise _DispatchStopped("a retry probe has an interrupted reservation")
                owner._check_stop()
                _validate_probe(call, attempt, rates)
        for original in originals:
            row = original.eligible
            program, diagnostic = original.program, row.diagnostic
            for number in _ATTEMPTS:
                call = _Call(
                    cohort=row.cohort,
                    model=row.original_model,
                    record_id=row.record_id,
                    attempt=number,
                )
                prepared = _build_retry(call, original.prompt, original.render, program, diagnostic)
                attempt = _deliver(owner, call, prepared, transport)
                if attempt is None:
                    break
                owner._check_stop()
                path = out / f"{row.cohort}-{row.original_model}-{row.record_id}-{number}.json"
                if path.exists():
                    observed = _RetryObservation.model_validate_json(path.read_bytes())
                    raw = None if attempt.response is None else attempt.response._text
                    if (
                        observed.call != call
                        or observed.program_sha256 != _text_sha(observed.program)
                        or observed.raw_response_sha256 != _text_sha(raw)
                        or (observed.source, observed.licence, observed.target_sha256)
                        != (row.source, row.licence, row.target_sha256)
                    ):
                        raise ValueError(f"retry observation identity differs at {path.name}")
                else:
                    observed = _observe(call, row, prepared, attempt, rates, extract)
                    _persist(path, (observed.model_dump_json() + "\n").encode())
                if observed.diagnostic is None or observed.diagnostic.status is Status.OK:
                    break
                assert observed.program is not None
                program, diagnostic = observed.program, observed.diagnostic
