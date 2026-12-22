"""Verify Vision2Code retry selection at the program stage."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from arris_gym.rescore import RescoreRow, RescoreTable, Stage, rescore
from arris_gym.reward import failed_score
from arris_gym.sandbox import Sandbox, Status
from benchcad import _retry_baseline
from benchcad._bundle import _by_id, _Grade, _Input, _load, _Manifest, _Prediction, _read_rows
from benchcad._replay import _entry, _report
from benchcad._retry_baseline import _Eligible, _eligible
from benchcad_replay_cases import FIXTURES
from benchcad_replay_cases import pilot as pilot

_FROZEN = FIXTURES / "retries/eligibility.json"
_MODEL = "gpt-6.1-terra"
_UPSTREAM_ONLY_TIMEOUT = "lobed_knob_004155_s20260505"


def _input(cohort: str, model: str, name: str, pilot: dict[str, bytes]) -> _Input:
    root = FIXTURES / cohort
    manifest = _Manifest.model_validate_json((root / "manifest.json").read_bytes())
    arm = root / model
    prediction = _by_id(_read_rows(arm / "predictions.jsonl", _Prediction), "prediction")[name]
    grade = _by_id(_read_rows(arm / "upstream.jsonl", _Grade), "upstream")[name]
    return _Input(
        task=_by_id(manifest.tasks, "manifest")[name],
        prediction=prediction,
        upstream=grade.grade,
        target=pilot[f"targets/{name}.step"].decode(),
    )


def test_stale_step_input_is_rejected(tmp_path: Path, pilot: dict[str, bytes]) -> None:
    data = _input("expansion", _MODEL, _UPSTREAM_ONLY_TIMEOUT, pilot)
    manifest = _Manifest.model_validate_json(
        (FIXTURES / "expansion/manifest.json").read_bytes()
    ).model_copy(update={"tasks": (data.task,)})
    assert data.prediction is not None
    grade = _Grade(
        record_id=data.task.record_id,
        target_sha256=data.task.target_sha256,
        program_sha256=data.prediction.program_sha256,
        grade=data.upstream,
    )
    (tmp_path / "manifest.json").write_text(manifest.model_dump_json())
    (tmp_path / "predictions.jsonl").write_text(data.prediction.model_dump_json() + "\n")
    (tmp_path / "upstream.jsonl").write_text(grade.model_dump_json() + "\n")
    (tmp_path / "targets").mkdir()
    target = tmp_path / "targets" / f"{data.task.record_id}.step"
    target.write_text(data.target)
    _load(tmp_path)
    target.write_text(data.target + "\n")
    with pytest.raises(ValueError, match="target file hash differs"):
        _load(tmp_path)


def test_target_scoring_and_upstream_failures_never_qualify(pilot: dict[str, bytes]) -> None:
    data = _input("expansion", _MODEL, _UPSTREAM_ONLY_TIMEOUT, pilot)
    assert data.upstream.outcome == "timeout"
    (row,) = rescore([_entry(data)], score_timeout=60).rows
    assert row.stage is Stage.NONE
    assert _eligible(data, row, "expansion", _MODEL) is None
    for stage in (Stage.TARGET, Stage.SCORING):
        simulated = RescoreRow.model_validate(
            {
                **row.model_dump(),
                "stage": stage,
                "score": failed_score(Status.TIMEOUT, "synthetic timeout"),
            }
        )
        assert _eligible(data, simulated, "expansion", _MODEL) is None


def _pin_rows() -> dict[str, Any]:
    records: dict[str, Any] = json.loads((FIXTURES / "arris-0.14.0/replay.json").read_bytes())
    return records


def test_eligible_ids_and_verbatim_worker_diagnostics(pilot: dict[str, bytes]) -> None:
    rows = [
        _Eligible.model_validate_json(json.dumps(row))
        for row in json.loads(_FROZEN.read_bytes())["eligible"]
    ]
    historical = _pin_rows()
    expected = {
        (arm, name)
        for arm, info in historical.items()
        if "/gpt-" in arm
        for name in info["unpaired_upstream_rows"]
    }
    # This Luna program reaches Workplane.add and has no upstream score.
    expected.add(("matched/gpt-6-luna", "phone_stand_003541_s20260505"))
    assert len(rows) == len(expected) == 11
    assert {(f"{row.cohort}/{row.original_model}", row.record_id) for row in rows} == expected
    with Sandbox() as sandbox:
        for row in rows:
            data = _input(row.cohort, row.original_model, row.record_id, pilot)
            assert data.prediction is not None
            assert row.program_sha256 == data.prediction.program_sha256
            assert row.prompt_sha256 == data.prediction.prompt_sha256
            assert row.source == data.task.source
            assert row.licence == data.task.licence
            assert row.render_sha256 == data.task.render_sha256
            assert row.target_sha256 == data.task.target_sha256
            result = sandbox.run(data._program(), dialect=_entry(data).dialect)
            assert row.diagnostic.status is result.status
            assert row.diagnostic.message == result.message
            assert row.diagnostic.refusal_kind == (result.refusal.kind if result.refusal else None)
            assert row.diagnostic.entities == (result.refusal.entities if result.refusal else ())


@pytest.mark.parametrize(("pin", "gym_label"), [("0.14.0", "0.3.1.dev0"), ("0.15.0", "0.6.0.dev0")])
def test_retry_baseline_binds_both_digests_to_the_kernel_pin(
    pin: str,
    gym_label: str,
    pilot: dict[str, bytes],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    arm = "matched/gpt-6-luna"
    name = "phone_stand_003541_s20260505"
    data = _input("matched", "gpt-6-luna", name, pilot)
    inputs = {name: data}
    manifest = _Manifest.model_validate_json((FIXTURES / "matched/manifest.json").read_bytes())
    (row,) = rescore([_entry(data)]).rows
    assert row.program_status is Status.UNSUPPORTED_API
    assert row.stage is Stage.PROGRAM
    versions = row.versions.model_copy(update={"arris": pin})
    actual = RescoreTable.of(
        [
            row.model_copy(
                update={
                    "versions": versions,
                    "score": row.score.model_copy(update={"versions": versions}),
                }
            )
        ]
    )
    historical_versions = versions.model_copy(update={"arris_gym": gym_label})
    historical = RescoreTable.of(
        [
            row.model_copy(
                update={
                    "versions": historical_versions,
                    "score": row.score.model_copy(update={"versions": historical_versions}),
                }
            )
        ]
    )
    summary = {
        "comparison_digest": _report(manifest.pins, inputs, historical)["digest"],
        "gym_digest": actual.digest,
        "gym_timeouts": [],
        "mean_reward_all": actual.mean_reward,
        "paired": 0,
        "useful": 0,
    }
    record = {arm: {"records": 1, "statuses": {"after": {"unsupported_api": 1}}, "after": summary}}
    monkeypatch.setattr(_retry_baseline, "_FIXTURES", tmp_path)
    for arris_pin in ("0.14.0", "0.15.0"):
        directory = tmp_path / f"arris-{arris_pin}"
        directory.mkdir()
        (directory / "replay.json").write_text(
            json.dumps(record if arris_pin == pin else {}), encoding="utf-8"
        )
    evidence = tmp_path / f"arris-{pin}" / "replay.json"
    _retry_baseline._check_replay(arm, manifest.pins, inputs, actual)
    for key in ("comparison_digest", "gym_digest"):
        digest = summary[key]
        summary[key] = "0" * 64
        evidence.write_text(json.dumps(record), encoding="utf-8")
        with pytest.raises(ValueError, match="fresh replay differs from arris"):
            _retry_baseline._check_replay(arm, manifest.pins, inputs, actual)
        summary[key] = digest
