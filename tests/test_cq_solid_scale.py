"""ADR-0042's native scale controls on the pinned wheel and the locked oracle."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

import fixture_cases
from arris_gym import Measures, Status, run
from arris_gym.fidelity import (
    FidelityOutcome,
    OracleReport,
    OracleStatus,
    compare,
    measure_deltas,
    within_tolerance,
)
from benchcad_replay_cases import frozen_inputs
from benchcad_replay_cases import pilot as pilot

_ROOT = fixture_cases.ROOT / "solid-scale"
_NATIVE = (_ROOT / "native.py").read_text()
_CONTROLS = list(map(json.loads, (_ROOT / "oracle.jsonl").read_text().splitlines()))
_VISION = list(map(json.loads, (_ROOT / "vision2code.jsonl").read_text().splitlines()))
_FACTORS = json.loads((_ROOT / "factors.json").read_text())


@pytest.mark.parametrize("row", _CONTROLS, ids=[Path(row["path"]).parent.name for row in _CONTROLS])
def test_native_scale_control_agrees_with_its_locked_oracle(row: dict[str, Any]) -> None:
    report = OracleReport.model_validate(row["report"])
    path = _ROOT.parent / "regression" / Path(row["path"]).parent.name / "program.py"
    program = path.read_text()
    assert report.program_sha256 == hashlib.sha256(program.encode()).hexdigest()
    result = run(
        "_inspect_stage = None\n" + _NATIVE + "\n" + program,
        dialect="cq",
        timeout=fixture_cases.FIXTURE_DEADLINE,
    )
    expected = json.loads(path.with_name("expected.json").read_text())
    assert fixture_cases.check(result, expected) == []
    assert compare(result, report).outcome is FidelityOutcome.AGREE


def test_native_scale_preserves_source_body_and_maps_provenance() -> None:
    result = run((_ROOT / "provenance.py").read_text(), dialect="arris")
    assert result.status is Status.OK, result.message
    assert result.measures is not None
    assert fixture_cases.close(result.measures.volume, 384)


def test_scale_stage_reports_cover_the_fourteen_frozen_blockers(pilot: dict[str, bytes]) -> None:
    historical = map(
        json.loads,
        (_ROOT.parent / "workplane-val" / "vision2code.jsonl").read_text().splitlines(),
    )
    stages = ("before_scale", "scale", "placement")
    assert [{key: value for key, value in row.items() if key != "stages"} for row in _VISION] == [
        row for row in historical if row["next"] in ("Solid.scale", "Solid.translate")
    ]
    arms = {arm: frozen_inputs(arm, pilot) for arm in sorted({row["arm"] for row in _VISION})}
    for row in _VISION:
        inputs, predictions = arms[row["arm"]]
        record_id = row["record_id"]
        task, _, grade = inputs[record_id]
        assert grade["outcome"] == "scored"
        assert predictions[record_id]["program_sha256"] == row["program_sha256"]
        assert (task["source"], task["licence"]) == (row["source"], row["licence"])
        assert row["stages"]["placement"]["oracle"]["program_sha256"] == row["program_sha256"]
        for stage in stages:
            evidence = row["stages"][stage]
            assert evidence["gym"]["status"] == "ok"
            assert evidence["gym"]["versions"]["arris"] == "0.13.0"
            actual = Measures.model_validate(evidence["gym"]["measures"])
            oracle = OracleReport.model_validate(evidence["oracle"])
            assert oracle.status is OracleStatus.OK
            assert oracle.measures is not None
            assert actual.solids == oracle.measures.solids == 1
            assert within_tolerance(measure_deltas(actual, oracle.measures))
            assert actual.faces == row["stages"]["before_scale"]["gym"]["measures"]["faces"]
            assert (
                oracle.measures.faces
                == row["stages"]["before_scale"]["oracle"]["measures"]["faces"]
            )


@pytest.mark.parametrize("case", _FACTORS, ids=[case["name"] for case in _FACTORS])
def test_native_factor_boundaries_keep_kernel_status_and_words(case: dict[str, Any]) -> None:
    report = OracleReport.model_validate(case["oracle"])
    assert report.program_sha256 == hashlib.sha256(case["oracle_program"].encode()).hexdigest()
    result = run(case["native_program"], dialect="arris")
    assert (
        result.model_dump(mode="json", include={"status", "message", "refusal", "program_sha256"})
        == case["native"]
    )
