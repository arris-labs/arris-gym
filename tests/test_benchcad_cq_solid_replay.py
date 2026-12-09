"""Verify the frozen Vision2Code replay for standalone cylinder support."""

from __future__ import annotations

import ast
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from arris_gym.rescore import RescoreEntry, rescore
from arris_gym.sandbox import Dialect
from benchcad_replay_cases import (
    FIXTURES,
    active_pin_changes,
    artifact_rows,
    frozen_inputs,
    inputs_hash,
    paired,
    unpaired_blockers,
    useful,
)
from benchcad_replay_cases import pilot as pilot

_RECORD = json.loads((FIXTURES / "cq-solid/replay.json").read_bytes())
_CONTROL = json.loads((FIXTURES / "box-centered/replay.json").read_bytes())
_SOLID_BLOCKER = "cq.Solid"
_BRIDGE = "lobed_knob_008476_s20260505"
_BRIDGE_REFUSAL = "kernel bug: one curve entered twice on a face was not found"
_CUT_TERMINALS = {
    "lobed_knob_002911_s20260505": "cut",
    "lobed_knob_008970_s20260505": "clean",
}
_CUT_PROBE = {
    row["record_id"]: row
    for row in map(
        json.loads,
        (FIXTURES.parent / "solid-cut/stages.jsonl").read_text().splitlines(),
    )
    if row["stage"] == _CUT_TERMINALS.get(row["record_id"])
}
_CONE_PROBE = {
    row["record_id"]: row
    for row in map(
        json.loads,
        (FIXTURES.parent / "solid-fuse/scores.jsonl").read_text().splitlines(),
    )
}
_CONE_FINAL_BODIES = {
    row["record_id"]: row["gym"]["body_sha256"]
    for row in map(
        json.loads,
        (FIXTURES.parent / "solid-fuse/stages.jsonl").read_text().splitlines(),
    )
    if row["record_id"] in _CONE_PROBE and row["stage"] == "final"
}


def _changed_row(gym: dict[str, Any], grade: dict[str, Any]) -> dict[str, Any]:
    return {
        **{
            key: gym[key]
            for key in (
                "candidate_sha256",
                "target_sha256",
                "program_sha256",
                "stage",
                "program_status",
                "program_refusal",
            )
        },
        "score": {key: value for key, value in gym["score"].items() if key != "versions"},
        "upstream_voxel_iou": grade["iou"],
        "paired": paired(gym, grade),
        "useful": useful(gym, grade),
    }


def _uses_cylinder_as_cut_tool(program: str) -> bool:
    nodes = list(ast.walk(ast.parse(program)))
    cylinders = {
        ast.unparse(target)
        for node in nodes
        if isinstance(node, ast.Assign)
        and isinstance(node.value, ast.Call)
        and ast.unparse(node.value.func) == "cq.Solid.makeCylinder"
        for target in node.targets
    }
    return any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "cut"
        and any(ast.unparse(arg) in cylinders for arg in node.args)
        for node in nodes
    )


def test_cq_solid_accounts_for_every_arm_record() -> None:
    assert _RECORD.keys() == _CONTROL.keys()
    assert len(_RECORD) == 11
    assert sum(arm["records"] for arm in _RECORD.values()) == 720
    assert sum(arm["upstream_scored"] for arm in _RECORD.values()) == 310
    changed = [row for arm in _RECORD.values() for row in arm["changed"].values()]
    assert len(changed) == 28
    assert [sum(arm[run]["paired"] for arm in _RECORD.values()) for run in ("before", "after")] == [
        221,
        242,
    ]
    assert [sum(arm[run]["useful"] for arm in _RECORD.values()) for run in ("before", "after")] == [
        205,
        225,
    ]
    assert Counter(row["program_status"] for row in changed) == {"ok": 21, "unsupported_api": 7}
    assert Counter(row["score"]["message"] for row in changed if not row["paired"]) == {
        "Solid.makeCone": 3,
        "Solid.fuse": 3,
        "Solid.makeLoft": 1,
    }


@pytest.mark.parametrize("arm", _RECORD)
def test_cq_solid_replays_the_frozen_inputs(arm: str, pilot: dict[str, bytes]) -> None:
    evidence = _RECORD[arm]
    control = _CONTROL[arm]
    inputs, predictions = frozen_inputs(arm, pilot)
    before, after = evidence["before"], evidence["after"]
    assert before == control["after"]
    assert before["gym_timeouts"] == after["gym_timeouts"] == []
    assert len(inputs) == evidence["records"] == control["records"]
    assert inputs_hash(inputs) == evidence["inputs_sha256"] == control["inputs_sha256"]
    assert (
        evidence["upstream_scored"]
        == control["upstream_scored"]
        == sum(grade["outcome"] == "scored" for _, _, grade in inputs.values())
    )
    assert sum(evidence["unpaired_upstream_blockers"].values()) == (
        evidence["upstream_scored"] - after["paired"]
    )

    changed = evidence["changed"]
    assert len(changed) == control["unpaired_upstream_blockers"].get(_SOLID_BLOCKER, 0)
    assert changed.keys() <= inputs.keys()
    for metric in ("paired", "useful"):
        assert after[metric] == before[metric] + sum(row[metric] for row in changed.values())
    for name, row in changed.items():
        grade = inputs[name][2]
        assert grade["outcome"] == "scored"
        assert row["upstream_voxel_iou"] == grade["iou"]
        assert row["program_sha256"] == predictions[name]["program_sha256"]
        assert row["paired"] == paired(row, grade)
        assert row["useful"] == useful(row, grade)
        if row["paired"]:
            assert _uses_cylinder_as_cut_tool(predictions[name]["program"])

    old_rows = new_rows = None
    if control_root := os.environ.get("BENCHCAD_CQ_SOLID_BEFORE"):
        old_rows = artifact_rows(Path(control_root) / arm, before, inputs)
        assert {
            name for name, row in old_rows.items() if row["score"]["message"] == _SOLID_BLOCKER
        } == changed.keys()
        for name in changed:
            row = old_rows[name]
            assert row["stage"] == "program"
            assert row["program_status"] == row["score"]["status"] == "unsupported_api"
            assert row["score"]["reward"] == -1.0
    if replay_root := os.environ.get("BENCHCAD_CQ_SOLID_REPLAY"):
        new_rows = artifact_rows(Path(replay_root) / arm, after, inputs)
        assert {name: _changed_row(new_rows[name], inputs[name][2]) for name in changed} == changed
        assert unpaired_blockers(new_rows, inputs) == evidence["unpaired_upstream_blockers"]
    if old_rows is not None and new_rows is not None:
        assert {name for name in inputs if old_rows[name] != new_rows[name]} == changed.keys()


@pytest.mark.parametrize("arm", [arm for arm, evidence in _RECORD.items() if evidence["changed"]])
def test_cq_solid_scores_each_changed_program_offline(arm: str, pilot: dict[str, bytes]) -> None:
    changed = _RECORD[arm]["changed"]
    inputs, predictions = frozen_inputs(arm, pilot)
    table = rescore(
        [
            RescoreEntry(
                name=name,
                source=inputs[name][0]["source"],
                licence=inputs[name][0]["licence"],
                dialect=Dialect.CQ,
                program=predictions[name]["program"],
                step=pilot[f"targets/{name}.step"].decode(),
            )
            for name in changed
        ],
        workers=4,
        score_timeout=60,
    )
    actual = {
        row.name: _changed_row(row.model_dump(mode="json"), inputs[row.name][2])
        for row in table.rows
    }
    expected = dict(changed)
    active = active_pin_changes(arm)
    for name, archived in changed.items():
        if name in active:
            expected[name] = _changed_row(active[name], inputs[name][2])
            continue
        if archived["score"]["message"] == "Solid.makeCone":
            probe = _CONE_PROBE[name]
            assert probe["arm"] == arm
            assert archived["program_sha256"] == probe["original"]["program_sha256"]
            assert archived["target_sha256"] == probe["target"]["body_sha256"]
            expected[name] = {
                **archived,
                "candidate_sha256": _CONE_FINAL_BODIES[name],
                "stage": "none",
                "program_status": "ok",
                "score": {key: value for key, value in probe["score"].items() if key != "versions"},
                "paired": True,
                "useful": True,
            }
        elif archived["score"]["message"] == "Solid.fuse":
            if name == _BRIDGE:
                expected[name] = {
                    **archived,
                    "program_status": "arris_refusal",
                    "program_refusal": {
                        "kind": "OpInternalError",
                        "message": _BRIDGE_REFUSAL,
                        "entities": [],
                    },
                    "score": {
                        **archived["score"],
                        "status": "arris_refusal",
                        "message": _BRIDGE_REFUSAL,
                        "reward": -0.5,
                    },
                }
            elif name in _CUT_PROBE:
                probe = _CUT_PROBE[name]
                assert archived["program_sha256"] == probe["oracle"]["program_sha256"]
                assert archived["upstream_voxel_iou"] == 0
                expected[name] = {
                    **archived,
                    "candidate_sha256": probe["gym"]["body_sha256"],
                    "stage": "none",
                    "program_status": "ok",
                    "score": {
                        key: value for key, value in probe["score"].items() if key != "versions"
                    },
                    "paired": True,
                    "useful": False,
                }
    assert actual == expected
