"""Verify the frozen 11-arm Vision2Code replay for Workplane.translate(list)."""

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

_RECORD = json.loads((FIXTURES / "workplane-translate-list/replay.json").read_bytes())
_ROTATION = json.loads((FIXTURES / "workplane-rotate/replay.json").read_bytes())
_ROOTS = {
    "before": "BENCHCAD_WORKPLANE_TRANSLATE_LIST_BEFORE",
    "after": "BENCHCAD_WORKPLANE_TRANSLATE_LIST_REPLAY",
}
_LIST_BLOCKER = "Workplane.translate(list)"
_STACK_BLOCKER = "Workplane.translate on a stack without a solid"
_SOLIDS = {"phone_stand_007788_s20260505", "venturi_tube_006562_s20260505"}
_EXPORT_ERRORS = {
    "lobed_knob_007888_s20260505": _STACK_BLOCKER,
    "phone_stand_000985_s20260505": _STACK_BLOCKER,
    "venturi_tube_002456_s20260505": "Workplane.rotate(call, num)",
}


def _blocker(row: dict[str, Any]) -> dict[str, Any]:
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
    assert _RECORD.keys() == _ROTATION.keys()
    assert len(_RECORD) == 11
    assert sum(arm["records"] for arm in _RECORD.values()) == 720
    assert sum(arm["upstream_scored"] for arm in _RECORD.values()) == 310
    changed_arms = {name: arm["changed"] for name, arm in _RECORD.items() if arm["changed"]}
    assert changed_arms.keys() == {"matched/bonsai"}
    changes = changed_arms["matched/bonsai"]
    assert Counter(change["upstream_outcome"] for change in changes.values()) == {
        "scored": 9,
        "export_error": 3,
    }
    assert {name for name, change in changes.items() if change["useful"]["after"]} == _SOLIDS
    assert {
        name for name, change in changes.items() if change["upstream_outcome"] == "export_error"
    } == _EXPORT_ERRORS.keys()
    for run, counts in (("before", (274, 256)), ("after", (276, 258))):
        assert (
            tuple(
                sum(arm[run][metric] for arm in _RECORD.values()) for metric in ("paired", "useful")
            )
            == counts
        )
    unpaired = [row for arm in _RECORD.values() for row in arm["unpaired_upstream_rows"].values()]
    assert Counter(row["status"] for row in unpaired) == {"unsupported_api": 25, "arris_refusal": 9}
    assert all(row["stage"] == "program" for row in unpaired)
    assert sum(row["message"] == _STACK_BLOCKER for row in unpaired) == 7


@pytest.mark.parametrize("arm", _RECORD)
def test_replay_preserves_the_frozen_inputs(arm: str, pilot: dict[str, bytes]) -> None:
    evidence, control = _RECORD[arm], _ROTATION[arm]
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

    changes = evidence["changed"]
    control_unpaired = control["unpaired_upstream_rows"]
    expected_unpaired = dict(control_unpaired)
    assert {name for name, change in changes.items() if change["upstream_outcome"] == "scored"} == {
        name for name, row in control_unpaired.items() if row["message"] == _LIST_BLOCKER
    }
    for name, change in changes.items():
        task, _, grade = inputs[name]
        old, new = change["before"], change["after"]
        assert change["upstream_outcome"] == grade["outcome"]
        assert change["upstream_voxel_iou"] == grade["iou"]
        assert old["score"]["message"] == _LIST_BLOCKER
        assert old["stage"] == "program"
        assert old["program_status"] == old["score"]["status"] == "unsupported_api"
        assert old["score"]["reward"] == -1.0
        assert old["target_sha256"] == new["target_sha256"]
        if grade["outcome"] == "scored":
            assert _blocker(old) == expected_unpaired.pop(name)
        if name in _SOLIDS:
            assert new["program_status"] == new["score"]["status"] == "ok"
            assert new["stage"] == "none"
            assert new["score"]["iou_route"] == "exact"
        else:
            assert new == {
                **old,
                "score": {**old["score"], "message": _EXPORT_ERRORS.get(name, _STACK_BLOCKER)},
            }
            if grade["outcome"] == "scored":
                expected_unpaired[name] = _blocker(new)

        for run in _ROOTS:
            row = change[run]
            assert row["name"] == name
            assert row["program_sha256"] == predictions[name]["program_sha256"]
            assert row["step_sha256"] == task["step_sha256"]
            assert (row["source"], row["licence"]) == (task["source"], task["licence"])
            assert (
                change["paired"][run] == paired(row, grade) == (run == "after" and name in _SOLIDS)
            )
            assert (
                change["useful"][run] == useful(row, grade) == (run == "after" and name in _SOLIDS)
            )
            _verify_versions(row)

    for metric in ("paired", "useful"):
        assert after[metric] == before[metric] + sum(
            change[metric]["after"] for change in changes.values()
        )
    assert evidence["unpaired_upstream_rows"] == expected_unpaired
    assert len(expected_unpaired) == evidence["upstream_scored"] - after["paired"]
    if not changes:
        assert before == after


@pytest.mark.parametrize("arm", _RECORD)
def test_replay_matches_the_artifact_roots(arm: str, pilot: dict[str, bytes]) -> None:
    roots = {run: root for run, var in _ROOTS.items() if (root := os.environ.get(var))}
    if not roots:
        pytest.skip("set " + " or ".join(_ROOTS.values()))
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
        expected = _ROTATION[arm] if run == "before" else evidence
        assert {
            name: _blocker(row)
            for name, row in gym_by_id.items()
            if inputs[name][2]["outcome"] == "scored" and not paired(row, inputs[name][2])
        } == expected["unpaired_upstream_rows"]

    if "before" in rows:
        assert {
            name for name, row in rows["before"].items() if row["score"]["message"] == _LIST_BLOCKER
        } == evidence["changed"].keys()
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
