"""Check frozen retry history and ADR-0034 denominators offline."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from collections.abc import Callable
from contextlib import nullcontext
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from arris_gym.rescore import Stage
from arris_gym.sandbox import Status
from benchcad import _retry_replay, vision2code
from benchcad._bundle import UpstreamGrade, _Manifest, _text_sha
from benchcad._responses import _Attempt, _PreparedRequest
from benchcad._retry_baseline import _Eligible
from benchcad._retry_capture import _load_originals, _Original, _RetryObservation
from benchcad._retry_dispatch import _Call, _Delivery, _Reservation, _schedule
from benchcad._retry_history import _History, _observation_name, _read_history, _Retry
from benchcad._retry_replay import _AttemptRow, _Trajectory
from benchcad._retry_requests import (
    _build_probe,
    _build_retry,
    _retry_schedule,
    _retry_usage,
    _RetryRates,
)
from benchcad.probe_responses import _red_png
from benchcad_replay_cases import FIXTURES
from benchcad_replay_cases import pilot as pilot
from test_benchcad_retries_baseline import _input
from test_benchcad_retries_capture import _LUNA, _feedback, _observations, _response
from test_benchcad_retries_capture import command as command
from test_benchcad_retries_requests import rates as rates
from test_rescore_table import failed, good, row

_ELIGIBLE = FIXTURES / "retries/eligibility.json"


@given(
    st.permutations((2, 3, 4)),
    st.lists(st.text(alphabet="\u03b1\u2124\r\n z01_", min_size=1), min_size=3, max_size=3),
)
def test_retry_order_and_program_identity(order: list[int], programs: list[str]) -> None:
    report = _make_history(order, programs)
    if order != [2, 3, 4]:
        assert report is None
        return
    assert report is not None
    assert [retry.call.attempt for retry in report.retries] == order
    assert [retry.program for retry in report.retries] == [
        (program + "x").strip() for program in programs
    ]


def _make_history(order: list[int], programs: list[str]) -> _History | None:
    with tempfile.TemporaryDirectory() as directory:
        capture = Path(directory)
        frozen_rate = {
            "input": "0.10",
            "cached_input": "0.01",
            "cache_write": "0.125",
            "output": "0.5",
        }
        rates = _RetryRates.model_validate_json(
            json.dumps(
                {
                    "as_of": "2026-12-16",
                    "service_tier": "default",
                    "cache_write_minutes": 30,
                    "models": {_LUNA: frozen_rate},
                }
            )
        )
        (capture / "rates.json").write_text(rates.model_dump_json())
        source = json.loads(_ELIGIBLE.read_bytes())["eligible"][0]
        eligible = _Eligible.model_validate_json(json.dumps(source))
        original = _Original(eligible, "original", '{"system":"","user":""}', _red_png())
        costs = _retry_schedule([eligible], rates)
        probe = next(call for call in costs if call.cohort == "probe")
        request = _build_probe(probe)
        lines = [
            _schedule(costs).model_dump_json(),
            _Reservation(
                call=probe, reserved_usd=costs[probe], request_body=request.body
            ).model_dump_json(),
            _Delivery(call=probe, attempt=_response(request, "red")).model_dump_json(),
        ]
        previous = original.program
        records = {}
        for number, program in enumerate(programs, start=2):
            call = _Call(
                cohort=eligible.cohort,
                model=eligible.original_model,
                record_id=eligible.record_id,
                attempt=number,
            )
            request = _build_retry(
                call, original.prompt, original.render, previous, eligible.diagnostic
            )
            raw = f"```python\n{program}x\n```"
            program = (program + "x").strip()
            delivery = _response(request, raw)
            observation = _RetryObservation(
                call=call,
                source=eligible.source,
                licence=eligible.licence,
                target_sha256=eligible.target_sha256,
                raw_response_sha256=_text_sha(raw),
                program=program,
                program_sha256=_text_sha(program),
                diagnostic=eligible.diagnostic,
                observed_usd=_retry_usage(request, delivery, rates),
            )
            (capture / _observation_name(call)).write_text(observation.model_dump_json())
            reservation = _Reservation(
                call=call, reserved_usd=costs[call], request_body=request.body
            )
            records[number] = (
                reservation.model_dump_json(),
                _Delivery(call=call, attempt=delivery).model_dump_json(),
            )
            previous = program
        journal = capture / "dispatch.jsonl"
        journal.write_text(
            "\n".join([*lines, *(line for number in order for line in records[number])]) + "\n"
        )
        if order == [2, 3, 4]:
            return _read_history(capture, [original])
        with pytest.raises(ValueError, match="reordered"):
            _read_history(capture, [original])
        return None


def test_retry_budgets_keep_scored_zero_missing_failure_and_carried_rows(
    pilot: dict[str, bytes],
) -> None:
    tasks = _Manifest.model_validate_json((FIXTURES / "matched/manifest.json").read_bytes()).tasks
    inputs = [_input("matched", _LUNA, task.record_id, pilot) for task in tasks[:4]]
    programs = [
        row(data.task.record_id, Stage.PROGRAM, failed(Status.RUNTIME, -1)) for data in inputs
    ]
    successful = [row(data.task.record_id, Stage.NONE, good(1)) for data in inputs]
    scoring_timeout = row(inputs[3].task.record_id, Stage.SCORING, failed(Status.TIMEOUT, -1))
    starts = [
        _AttemptRow(1, "original", UpstreamGrade(outcome="scored", iou=iou), gym)
        for iou, gym in zip(
            (0.75, 0.5, 0.25, 0.75), (*programs[:2], successful[2], programs[3]), strict=True
        )
    ]
    ends = [
        _AttemptRow(2, "retry", UpstreamGrade(outcome="scored", iou=0), successful[0]),
        _AttemptRow(2, None, UpstreamGrade(outcome="missing", iou=0), programs[1], "missing"),
        None,
        _AttemptRow(2, "retry", UpstreamGrade(outcome="scored", iou=0.25), scoring_timeout),
    ]
    trajectories = [
        _Trajectory(
            ("matched", _LUNA, data.task.record_id), data, (start,) if end is None else (start, end)
        )
        for data, start, end in zip(inputs, starts, ends, strict=True)
    ]
    reserved = _Retry(
        _Call(cohort="matched", model=_LUNA, record_id=inputs[2].task.record_id, attempt=2),
        Decimal(".01"),
        None,
        None,
    )
    report, markdown = _retry_replay._compare(trajectories, _History((), (reserved,), {}), "")
    records: Any = report["tables"]
    totals = [record for record in records if record["group"] == []]
    assert [record["metrics"]["tasks"] for record in totals] == [4] * 4
    before, after = [record["metrics"] for record in totals[:2]]
    assert before["upstream_mean_voxel_iou_all"] == 0.5625
    assert after["upstream_mean_voxel_iou_all"] == 0.125
    assert after["upstream_outcomes"] == {"scored": 3, "missing": 1}
    assert after["upstream_scored_zero_iou"] == 1
    assert before["gym_mean_reward_all"] == -0.5
    assert after["gym_mean_reward_all"] == 0
    assert after["gym_stages"] == {"none": 2, "program": 1, "scoring": 1}
    assert after["paired"]["records"] == 2
    assert after["paired"]["useful"] == 1
    assert after["paired"]["upstream_iou"] == 0.125
    assert totals[3]["rows"] == totals[2]["rows"] == totals[1]["rows"]
    assert [item["attempt"] for item in totals[3]["rows"]] == [2, 2, 1, 2]
    assert "-0.7500" in markdown
    assert report["retries"] == 3
    assert report["reserved_usd"] == "0.01"
    assert report["timeouts"] == [
        {
            "key": list(trajectories[-1].key),
            "attempt": 2,
            "gym_stage": "scoring",
            "upstream_stage": None,
        }
    ]


def test_grade_and_replay_bind_raw_program_target_and_grades(
    command: Callable[..., Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    pilot: dict[str, bytes],
) -> None:
    raw = "```python\nraise RuntimeError('retry fixture')\n```"

    def respond(request: _PreparedRequest) -> _Attempt:
        feedback = _feedback(request)
        return _response(request, "red" if feedback is None else raw)

    def extract(raw: str) -> bytes:
        return raw.split("\n")[1].encode()

    capture = command(respond, count=1, extract=extract)
    base = tmp_path / "base"
    original = _load_originals(base)[0]
    eligible = original.eligible
    data = _input("matched", _LUNA, eligible.record_id, pilot)
    manifest = _Manifest.model_validate_json((FIXTURES / "matched/manifest.json").read_bytes())
    monkeypatch.setattr(
        _retry_replay,
        "_stage_originals",
        lambda _: {("matched", _LUNA): (manifest.pins, {eligible.record_id: data})},
    )
    monkeypatch.setattr(_retry_replay, "_load_originals", lambda _: [original])
    monkeypatch.setattr(_retry_replay, "_check_replay", lambda *args: None)

    def grade(target: bytes, program: bytes | None) -> UpstreamGrade:
        assert target == data.target.encode()
        assert program == b"raise RuntimeError('retry fixture')"
        return UpstreamGrade(outcome="export_error", iou=0)

    graded = tmp_path / "graded"
    monkeypatch.setattr(
        vision2code,
        "open_upstream",
        lambda _: nullcontext(SimpleNamespace(extract=extract, grade=grade)),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "vision2code",
            "grade-retries",
            "--upstream",
            str(tmp_path),
            "--capture",
            str(capture),
            "--out",
            str(graded),
        ],
    )
    vision2code._main()
    for path in graded.iterdir():
        shutil.copyfile(path, capture / path.name)
    replays = [tmp_path / "first", tmp_path / "second"]
    for out in replays:
        monkeypatch.setattr(
            sys,
            "argv",
            ["vision2code", "replay-retries", "--capture", str(capture), "--out", str(out)],
        )
        vision2code._main()

    for name in ("attempts.jsonl", "comparison.json", "comparison.md"):
        assert (replays[0] / name).read_bytes() == (replays[1] / name).read_bytes()
    attempts = [
        json.loads(line) for line in (replays[0] / "attempts.jsonl").read_bytes().splitlines()
    ]
    assert [attempt["attempt"] for attempt in attempts] == [1, 2, 3, 4]
    assert [attempt["prediction_sha256"] for attempt in attempts[1:]] == [
        _text_sha(extract(raw).decode())
    ] * 3

    journal = capture / "dispatch.jsonl"
    original_bytes = journal.read_bytes()
    lines = original_bytes.splitlines(keepends=True)
    journal.write_bytes(b"".join([*lines[:3], *lines[5:7], *lines[3:5], *lines[7:]]))
    with pytest.raises(ValueError, match=r"reordered|frozen inputs"):
        _read_history(capture, [original])
    journal.write_bytes(original_bytes)

    observed = _observations(capture)[0]
    tampered = observed.model_copy(
        update={"program": "different", "program_sha256": _text_sha("different")}
    )
    first = next(path for path in capture.glob("matched-*") if path.name.endswith("-2.json"))
    first.write_text(tampered.model_dump_json())
    with pytest.raises(ValueError, match="pinned extraction"):
        _read_history(capture, [original])
    first.write_text(observed.model_dump_json() + "\n")

    grades = capture / "upstream.jsonl"
    grades.write_bytes(grades.read_bytes().replace(b"export_error", b"missing"))
    with pytest.raises(ValueError, match="grade manifest differs"):
        _retry_replay._replay_retries(capture, tmp_path / "tampered")


@pytest.mark.parametrize("overage", [False, True])
def test_history_keeps_uncertain_reservations_and_unobserved_overages(
    command: Callable[..., Path],
    tmp_path: Path,
    overage: bool,
) -> None:
    def respond(request: _PreparedRequest) -> _Attempt:
        if _feedback(request) is None:
            return _response(request, "red")
        if overage:
            return _response(request, "overage", inputs=16_385)
        raise KeyboardInterrupt

    with pytest.raises(SystemExit if overage else KeyboardInterrupt):
        command(respond, count=1)
    original = _load_originals(tmp_path / "base")[0]
    history = _read_history(tmp_path / "out", [original])
    (retry,) = history.retries
    assert retry.call.attempt == 2
    assert retry.reserved_usd > 0
    assert (retry.delivery is not None) is overage
    assert retry.observation is None
    assert retry.observed_usd is None
