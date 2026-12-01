"""ADR-0041's locked oracle and frozen prediction controls for Workplane.val."""

from __future__ import annotations

import hashlib
import json
from collections import Counter

import pytest

import fixture_cases
from arris_gym import Status, run
from arris_gym.fidelity import (
    BOUNDS_ABS,
    FidelityOutcome,
    OracleReport,
    OracleStatus,
    compare,
    measure_deltas,
    within_tolerance,
)
from benchcad_replay_cases import FIXTURES, frozen_inputs, inputs_hash
from benchcad_replay_cases import pilot as pilot

_ROOT = fixture_cases.ROOT / "workplane-val"
_REGRESSION = fixture_cases.ROOT / "regression"
_CONTROLS = json.loads((_ROOT / "bounds-controls.json").read_bytes())
_PREDICTIONS = list(map(json.loads, (_ROOT / "vision2code.jsonl").read_text().splitlines()))
_CLEANUP = json.loads((FIXTURES / "workplane-clean/replay.json").read_bytes())


@pytest.mark.parametrize(
    ("slug", "solids"),
    [
        ("placed-box", 1),
        ("compound", 2),
        ("curved-bounds", 1),
        ("centered-knob-007888", 1),
        ("centered-knob-008970", 1),
        ("points-with-stock", 0),
    ],
)
def test_oracle_report_matches_its_exact_val_program(slug: str, solids: int) -> None:
    directory = _REGRESSION / f"cq-val-{slug}"
    report = OracleReport.model_validate_json((directory / "oracle.json").read_bytes())
    assert (
        report.program_sha256 == hashlib.sha256((directory / "program.py").read_bytes()).hexdigest()
    )
    if solids == 0:
        assert report.status is OracleStatus.NO_RESULT
        assert report.message == "no shape result: Vector"
    else:
        assert report.status is OracleStatus.OK
        assert report.measures is not None
        assert report.measures.solids == solids


@pytest.mark.parametrize("number", ["007888", "008970"])
def test_sol_prefix_and_measured_translation_agree_with_oracle(number: str) -> None:
    control = _CONTROLS[f"lobed_knob_{number}_s20260505"]
    directory = _REGRESSION / f"cq-val-centered-knob-{number}"
    program = (directory / "program.py").read_text()
    prefix = program.split("part.val()", 1)[0].rsplit("\n", 1)[0]
    before = run(prefix + "\nresult = part\n", dialect="cq", timeout=fixture_cases.FIXTURE_DEADLINE)
    oracle_before = OracleReport.model_validate(control["oracle_before"])
    assert before.status is Status.OK, before.message
    assert before.program_sha256 == oracle_before.program_sha256
    assert compare(before, oracle_before).outcome is FidelityOutcome.AGREE

    lo, hi = control["arris_tight_bounds"]
    bbox = control["oracle_bounding_box"]
    for found, expected in zip(lo + hi, bbox["min"] + bbox["max"], strict=True):
        assert abs(found - expected) <= BOUNDS_ABS
    shift = tuple(0.5 - (a + b) / 2 for a, b in zip(lo, hi, strict=True))
    assert shift == tuple(control["arris_translation"]) == tuple(control["oracle_translation"])

    moved = run(
        prefix + f"\nresult = part.translate({shift!r})\n",
        dialect="cq",
        timeout=fixture_cases.FIXTURE_DEADLINE,
    )
    oracle_moved = OracleReport.model_validate_json((directory / "oracle.json").read_bytes())
    assert moved.status is Status.OK, moved.message
    assert moved.measures is not None
    assert oracle_moved.measures is not None
    assert moved.measures.solids == oracle_moved.measures.solids == 1
    assert within_tolerance(measure_deltas(moved.measures, oracle_moved.measures))


def test_next_calls_account_for_every_frozen_val_blocker(pilot: dict[str, bytes]) -> None:
    by_arm = Counter(row["arm"] for row in _PREDICTIONS)
    assert by_arm == {
        arm: count
        for arm, evidence in _CLEANUP.items()
        if (count := evidence["unpaired_upstream_blockers"].get("Workplane.val"))
    }
    assert len({(row["arm"], row["record_id"]) for row in _PREDICTIONS}) == len(_PREDICTIONS)
    assert Counter(row["next"] for row in _PREDICTIONS) == {
        "Solid.scale": 10,
        "Solid.translate": 4,
        None: 2,
    }
    for arm in by_arm:
        inputs, predictions = frozen_inputs(arm, pilot)
        assert inputs_hash(inputs) == _CLEANUP[arm]["inputs_sha256"]
        for row in _PREDICTIONS:
            if row["arm"] != arm:
                continue
            record_id = row["record_id"]
            task, _, grade = inputs[record_id]
            assert grade["outcome"] == "scored"
            assert predictions[record_id]["program_sha256"] == row["program_sha256"]
            assert (task["source"], task["licence"]) == (row["source"], row["licence"])
            if row["next"] is None:
                number = record_id.split("_")[2]
                program = _REGRESSION / f"cq-val-centered-knob-{number}/program.py"
                assert program.read_text() == predictions[record_id]["program"]
