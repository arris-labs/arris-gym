"""Verify the frozen 11-arm Vision2Code replay for Workplane.rotate."""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from benchcad_replay_cases import (
    FIXTURES,
    artifact_rows,
    frozen_inputs,
    inputs_hash,
    paired,
    useful,
)
from benchcad_replay_cases import pilot as pilot

_RECORD = json.loads((FIXTURES / "workplane-rotate/replay.json").read_bytes())
_SCALE = json.loads((FIXTURES / "solid-scale/replay.json").read_bytes())
_ROOTS = {
    "before": "BENCHCAD_WORKPLANE_ROTATE_BEFORE",
    "after": "BENCHCAD_WORKPLANE_ROTATE_REPLAY",
}


def _unpaired_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "source": row["source"],
        "licence": row["licence"],
        "program_sha256": row["program_sha256"],
        "stage": row["stage"],
        "status": row["score"]["status"],
        "message": row["score"]["message"],
    }


def _verify_versions(row: dict[str, Any]) -> None:
    assert row["versions"] == row["score"]["versions"]
    assert row["versions"]["arris"] == "0.13.0"
    assert row["versions"]["numpy"] == "2.3.4"
    assert row["score"]["reward_version"] == 1


def test_replay_accounts_for_every_arm_record() -> None:
    assert _RECORD.keys() == _SCALE.keys()
    assert len(_RECORD) == 11
    assert sum(arm["records"] for arm in _RECORD.values()) == 720
    assert sum(arm["upstream_scored"] for arm in _RECORD.values()) == 310
    assert sum(len(arm["changed"]) for arm in _RECORD.values()) == 10
    for run, counts in (("before", (264, 246)), ("after", (274, 256))):
        assert (
            tuple(
                sum(arm[run][metric] for arm in _RECORD.values()) for metric in ("paired", "useful")
            )
            == counts
        )
    unpaired = [row for arm in _RECORD.values() for row in arm["unpaired_upstream_rows"].values()]
    assert Counter(row["status"] for row in unpaired) == {"unsupported_api": 27, "arris_refusal": 9}
    assert all(row["stage"] == "program" for row in unpaired)


@pytest.mark.parametrize("arm", _RECORD)
def test_replay_preserves_the_frozen_inputs(arm: str, pilot: dict[str, bytes]) -> None:
    evidence, control = _RECORD[arm], _SCALE[arm]
    before, after = evidence["before"], evidence["after"]
    inputs, predictions = frozen_inputs(arm, pilot)
    assert before == control["after"]
    assert before["gym_timeouts"] == after["gym_timeouts"] == []
    assert len(inputs) == evidence["records"] == control["records"]
    assert inputs_hash(inputs) == evidence["inputs_sha256"] == control["inputs_sha256"]
    assert (
        evidence["upstream_scored"]
        == control["upstream_scored"]
        == sum(grade["outcome"] == "scored" for _, _, grade in inputs.values())
    )

    changed = evidence["changed"]
    control_unpaired = control["unpaired_upstream_rows"]
    assert changed.keys() == {
        name for name, row in control_unpaired.items() if row["message"] == "Workplane.rotate"
    }
    for name, change in changed.items():
        task, _, grade = inputs[name]
        old, new = change["before"], change["after"]
        assert grade["outcome"] == "scored"
        assert change["upstream_voxel_iou"] == grade["iou"]
        assert _unpaired_row(old) == control_unpaired[name]
        assert change["first_blocker"] == old["score"]["message"] == "Workplane.rotate"
        assert old["stage"] == "program"
        assert old["program_status"] == old["score"]["status"] == "unsupported_api"
        assert old["score"]["reward"] == -1.0
        assert new["program_status"] == new["score"]["status"] == "ok"
        assert new["score"]["iou_route"] == "exact"
        assert change["paired"] == change["useful"] == {"before": False, "after": True}
        for run in _ROOTS:
            row = change[run]
            assert row["name"] == name
            assert row["program_sha256"] == predictions[name]["program_sha256"]
            assert row["step_sha256"] == task["step_sha256"]
            assert (row["source"], row["licence"]) == (task["source"], task["licence"])
            assert change["paired"][run] == paired(row, grade)
            assert change["useful"][run] == useful(row, grade)
            _verify_versions(row)

    for metric in ("paired", "useful"):
        assert after[metric] == before[metric] + len(changed)
    unpaired = evidence["unpaired_upstream_rows"]
    assert unpaired == {name: row for name, row in control_unpaired.items() if name not in changed}
    assert len(unpaired) == evidence["upstream_scored"] - after["paired"]
    if not changed:
        assert before == after


@pytest.mark.parametrize("arm", _RECORD)
def test_replay_matches_the_artifact_roots(arm: str, pilot: dict[str, bytes]) -> None:
    roots = {run: root for run, var in _ROOTS.items() if (root := os.environ.get(var))}
    if not roots:
        pytest.skip("set BENCHCAD_WORKPLANE_ROTATE_REPLAY or BENCHCAD_WORKPLANE_ROTATE_BEFORE")
    evidence = _RECORD[arm]
    inputs, _ = frozen_inputs(arm, pilot)
    rows = {
        run: artifact_rows(Path(root) / arm, evidence[run], inputs) for run, root in roots.items()
    }
    for run, gym_by_id in rows.items():
        for name, row in gym_by_id.items():
            _verify_versions(row)
            task = inputs[name][0]
            assert (row["source"], row["licence"]) == (task["source"], task["licence"])
        for name, change in evidence["changed"].items():
            assert json.dumps(gym_by_id[name], sort_keys=True) == json.dumps(
                change[run], sort_keys=True
            )
        expected = _SCALE[arm] if run == "before" else evidence
        assert {
            name: _unpaired_row(row)
            for name, row in gym_by_id.items()
            if inputs[name][2]["outcome"] == "scored" and not paired(row, inputs[name][2])
        } == expected["unpaired_upstream_rows"]

    if rows.keys() == _ROOTS.keys():
        before, after = (
            {(arm, name, row["program_sha256"]): row for name, row in rows[run].items()}
            for run in _ROOTS
        )
        assert before.keys() == after.keys()
        assert {
            key[1]
            for key, old in before.items()
            if json.dumps(old, sort_keys=True) != json.dumps(after[key], sort_keys=True)
        } == evidence["changed"].keys()
