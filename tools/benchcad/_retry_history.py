"""Verify the frozen reservation, delivery and extraction history (ADR-0057)."""

from __future__ import annotations

import io
import re
from collections.abc import Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from arris_gym.sandbox import Status
from benchcad._bundle import UpstreamGrade, _Frozen, _Pins, _sha, _Sha256, _text_sha
from benchcad._grading import _Grader
from benchcad._responses import _Attempt, _PreparedRequest, _Response
from benchcad._retry_capture import _Original, _RetryObservation
from benchcad._retry_dispatch import _Call, _Delivery, _Entry, _overage, _RetryDispatch, _schedule
from benchcad._retry_requests import (
    _ATTEMPTS,
    _build_probe,
    _build_retry,
    _retry_schedule,
    _retry_usage,
    _RetryRates,
    _validate_probe,
)

_GRADES = "upstream.jsonl"
_GRADE_MANIFEST = "grades.json"
# BenchCAD exec_cq.extract_code at _UPSTREAM_COMMIT (MIT, see PROVENANCE.md).
_FENCED_PROGRAM = re.compile(r"```(?:python|py|cadquery)?\s*\n([\s\S]*?)```")


def _extract_program(raw: str) -> str:
    match = _FENCED_PROGRAM.search(raw)
    if match is not None:
        return match[1].strip()
    if "import cadquery" in raw or "cq.Workplane" in raw:
        return raw.strip()
    return ""


@dataclass(frozen=True)
class _Retry:
    call: _Call
    reserved_usd: Decimal
    delivery: _Attempt | None
    observation: _RetryObservation | None
    observed_usd: Decimal | None = None

    @property
    def program(self) -> str | None:
        return None if self.observation is None else self.observation.program

    @property
    def raw(self) -> str | None:
        response = None if self.delivery is None else self.delivery.response
        return None if response is None else response._text


@dataclass(frozen=True)
class _History:
    probes: tuple[_Retry, ...]
    retries: tuple[_Retry, ...]
    hashes: dict[str, str]


class _RetryGrade(_Frozen):
    call: _Call
    target_sha256: _Sha256
    raw_response_sha256: _Sha256 | None
    extracted_program_sha256: _Sha256 | None
    grade: UpstreamGrade


class _GradeManifest(_Frozen):
    pins: _Pins
    capture_sha256: dict[str, _Sha256]
    upstream_sha256: _Sha256


def _check_delivery(attempt: _Attempt, prepared: _PreparedRequest) -> None:
    if attempt.request != prepared.metadata:
        raise ValueError("retry delivery request metadata differs from its reservation")
    if attempt.response is not None and (
        attempt.failure is not None
        or attempt.payload is None
        or _Response.model_validate_json(attempt.payload) != attempt.response
    ):
        raise ValueError("retry delivery differs from the raw response payload")
    if (attempt.failure is None) != (attempt.response is not None):
        raise ValueError("retry delivery outcome differs from the parsed response")


def _check_observation(
    row: _RetryObservation,
    retry: _Retry,
    original: _Original,
) -> None:
    eligible = original.eligible
    if (
        row.call != retry.call
        or (row.source, row.licence, row.target_sha256)
        != (eligible.source, eligible.licence, eligible.target_sha256)
        or row.raw_response_sha256 != _text_sha(retry.raw)
        or row.program_sha256 != _text_sha(row.program)
    ):
        raise ValueError("retry observation identity differs from its delivery")
    assert retry.delivery is not None
    response = retry.delivery.response
    if _overage(retry.delivery):
        raise ValueError("retry observation follows a global overage")
    cost = retry.observed_usd
    failures: tuple[str | None, ...]
    if cost is None or response is None or response.status not in ("completed", "incomplete"):
        failures = ("delivery_failed",)
    elif retry.raw is None:
        failures = ("missing",)
    elif row.program is None:
        failures = ("extraction_failed",)
    else:
        failures = (None,) if row.program.strip() else ("blank",)
    if (
        row.observed_usd != cost
        or row.failure not in failures
        or (row.failure is None) != (row.diagnostic is not None)
        or (row.program is not None) != (row.failure in (None, "blank"))
    ):
        raise ValueError("retry observation outcome differs from its delivery")
    if row.program is not None:
        raw = retry.raw
        assert raw is not None
        if row.program != _extract_program(raw):
            raise ValueError("retry program differs from the pinned extraction rules")


def _observation_name(call: _Call) -> str:
    return f"{call.cohort}-{call.model}-{call.record_id}-{call.attempt}.json"


def _read_history(capture: Path, originals: Sequence[_Original]) -> _History:
    journal = (capture / "dispatch.jsonl").read_bytes()
    rate_bytes = (capture / "rates.json").read_bytes()
    rates = _RetryRates.model_validate_json(rate_bytes)
    costs = _retry_schedule([original.eligible for original in originals], rates)
    if not journal:
        raise ValueError("retry dispatch journal has no schedule")
    owner = _RetryDispatch(io.StringIO(journal.decode("utf-8")), _schedule(costs))
    current = None
    for line in journal.splitlines()[1:]:
        entry = _Entry.validate_json(line)
        if isinstance(entry, _Delivery):
            if current != entry.call:
                raise ValueError("retry delivery follows a different reservation")
            current = None
        else:
            current = entry.call

    files = {"dispatch.jsonl": _sha(journal), "rates.json": _sha(rate_bytes)}
    observed = {path.name: path for path in capture.glob("*-*.json")}
    probes = []
    retries = []

    def read(call: _Call, prepared: _PreparedRequest, original: _Original | None) -> _Retry:
        if owner._request_bodies[call] != prepared.body:
            raise ValueError("retry request body differs from its frozen inputs")
        delivery = owner._history[call]
        cost = None
        if delivery is not None:
            _check_delivery(delivery, prepared)
            with suppress(ValueError):
                cost = _retry_usage(prepared, delivery, rates)
        observation = None
        name = _observation_name(call)
        if original is not None and delivery is not None and name in observed:
            payload = observed.pop(name).read_bytes()
            files[name] = _sha(payload)
            observation = _RetryObservation.model_validate_json(payload)
        retry = _Retry(call, costs[call], delivery, observation, cost)
        if original is not None and observation is not None:
            _check_observation(observation, retry, original)
        return retry

    probe_failed = False
    for call in costs:
        if call.cohort != "probe":
            continue
        if call not in owner._history:
            probe_failed = True
            continue
        if probe_failed:
            raise ValueError("a later probe follows a failed or missing probe")
        probe = read(call, _build_probe(call), None)
        probes.append(probe)
        if probe.delivery is None:
            probe_failed = True
        else:
            try:
                _validate_probe(call, probe.delivery, rates)
            except ValueError:
                probe_failed = True
    if probe_failed and len(probes) != len(owner._history):
        raise ValueError("an official retry follows a failed or missing probe")

    missing = False
    for original in originals:
        row = original.eligible
        program, diagnostic = original.program, row.diagnostic
        for number in _ATTEMPTS:
            call = _Call(
                cohort=row.cohort, model=row.original_model, record_id=row.record_id, attempt=number
            )
            if call not in owner._history:
                missing = True
                break
            if missing:
                raise ValueError("retry history skips an eligible attempt")
            retry = read(
                call,
                _build_retry(call, original.prompt, original.render, program, diagnostic),
                original,
            )
            retries.append(retry)
            observation = retry.observation
            if observation is None or observation.diagnostic is None:
                # A reservation without delivery can be skipped on capture resume.
                missing = retry.delivery is not None and observation is None
                break
            if observation.diagnostic.status is Status.OK:
                break
            assert observation.program is not None
            program, diagnostic = observation.program, observation.diagnostic

    if list(owner._history) != [row.call for row in (*probes, *retries)] or observed:
        raise ValueError("retry history contains a reordered, extra or unreserved attempt")
    return _History(tuple(probes), tuple(retries), files)


def _grade_retry(
    retry: _Retry, target: str, extract: Callable[[str], bytes], grade: _Grader
) -> _RetryGrade:
    program = retry.program
    if program is not None:
        raw = retry.raw
        assert raw is not None
        if extract(raw) != program.encode("utf-8"):
            raise ValueError("the pinned extractor produced different retry program bytes")
    return _RetryGrade(
        call=retry.call,
        target_sha256=_sha(target.encode("utf-8")),
        raw_response_sha256=_text_sha(retry.raw),
        extracted_program_sha256=_text_sha(program),
        grade=grade(target.encode("utf-8"), None if program is None else program.encode("utf-8")),
    )
