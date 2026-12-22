"""Verify the frozen Vision2Code replay for Workplane.clean."""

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

_RECORD = json.loads((FIXTURES / "workplane-clean/replay.json").read_bytes())
_CONTROL = json.loads((FIXTURES / "cq-solid/replay.json").read_bytes())
_CLEAN = "Workplane.clean"
_VAL = "Workplane.val"


def _gym_fields(row: dict[str, Any]) -> dict[str, Any]:
    """Keep the replay row fields apart from the recorded software versions."""
    return {
        **{key: value for key, value in row.items() if key != "versions"},
        "score": {key: value for key, value in row["score"].items() if key != "versions"},
    }


def test_cleanup_accounts_for_every_arm_record() -> None:
    assert _RECORD.keys() == _CONTROL.keys()
    assert len(_RECORD) == 11
    assert sum(arm["records"] for arm in _RECORD.values()) == 720
    assert sum(arm["upstream_scored"] for arm in _RECORD.values()) == 310
    changed = [row for arm in _RECORD.values() for row in arm["changed"].values()]
    assert len(changed) == 11
    assert Counter(row["after"]["program_status"] for row in changed) == {
        "ok": 6,
        "unsupported_api": 5,
    }
    assert Counter(
        row["after"]["score"]["message"]
        for row in changed
        if row["after"]["program_status"] == "unsupported_api"
    ) == {_VAL: 5}
    assert [sum(arm[run]["paired"] for arm in _RECORD.values()) for run in ("before", "after")] == [
        242,
        248,
    ]
    assert [sum(arm[run]["useful"] for arm in _RECORD.values()) for run in ("before", "after")] == [
        225,
        230,
    ]


@pytest.mark.parametrize("arm", _RECORD)
def test_cleanup_replays_the_frozen_inputs(arm: str, pilot: dict[str, bytes]) -> None:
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

    changed = evidence["changed"]
    blockers = Counter(control["unpaired_upstream_blockers"])
    assert len(changed) == blockers.pop(_CLEAN, 0)
    assert changed.keys() <= inputs.keys()
    for metric in ("paired", "useful"):
        assert after[metric] == before[metric] + sum(row[metric] for row in changed.values())
    for name, row in changed.items():
        task, _, grade = inputs[name]
        old, new = row["before"], row["after"]
        assert grade["outcome"] == "scored"
        assert old["stage"] == "program"
        assert old["program_status"] == old["score"]["status"] == "unsupported_api"
        assert old["score"]["message"] == _CLEAN
        assert old["score"]["reward"] == -1.0
        assert row["upstream_voxel_iou"] == grade["iou"]
        for gym in (old, new):
            assert gym["name"] == name
            assert gym["program_sha256"] == predictions[name]["program_sha256"]
            assert gym["step_sha256"] == task["step_sha256"]
            assert gym["source"] == task["source"]
            assert gym["licence"] == task["licence"]
            assert gym["score"]["reward_version"] == 1
        assert row["paired"] == paired(new, grade)
        assert row["useful"] == useful(new, grade)
        if not row["paired"]:
            blockers[new["score"]["message"]] += 1
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "clean"
            and not node.args
            and not node.keywords
            for node in ast.walk(ast.parse(predictions[name]["program"]))
        )
    assert blockers == evidence["unpaired_upstream_blockers"]
    assert blockers.total() == evidence["upstream_scored"] - after["paired"]

    old_rows = new_rows = None
    if control_root := os.environ.get("BENCHCAD_WORKPLANE_CLEAN_BEFORE"):
        old_rows = artifact_rows(Path(control_root) / arm, before, inputs)
        assert {
            name for name, row in old_rows.items() if row["score"]["message"] == _CLEAN
        } == changed.keys()
        assert {name: _gym_fields(old_rows[name]) for name in changed} == {
            name: row["before"] for name, row in changed.items()
        }
    if replay_root := os.environ.get("BENCHCAD_WORKPLANE_CLEAN_REPLAY"):
        new_rows = artifact_rows(Path(replay_root) / arm, after, inputs)
        assert {name: _gym_fields(new_rows[name]) for name in changed} == {
            name: row["after"] for name, row in changed.items()
        }
        assert unpaired_blockers(new_rows, inputs) == blockers
    if old_rows is not None and new_rows is not None:
        assert {name for name in inputs if old_rows[name] != new_rows[name]} == changed.keys()


@pytest.mark.parametrize(
    "arm",
    [
        arm
        for arm, evidence in _RECORD.items()
        if any(row["after"]["score"]["message"] != _VAL for row in evidence["changed"].values())
    ],
)
def test_cleanup_scores_each_changed_program_offline(arm: str, pilot: dict[str, bytes]) -> None:
    # The current outcomes of the historical val blockers are checked in test_cq_val.
    changed = {
        name: row
        for name, row in _RECORD[arm]["changed"].items()
        if row["after"]["score"]["message"] != _VAL
    }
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
    expected = {name: row["after"] for name, row in changed.items()}
    (arris_version,) = {row.versions.arris for row in table.rows}
    if arm == "matched/gpt-6.1-terra" and arris_version in ("0.13.0", "0.14.0", "0.15.0"):
        # The kernel can intersect these same two bodies on the exact route.
        knob = "lobed_knob_008148_s20260505"
        expected[knob] = {
            **expected[knob],
            "score": {
                **expected[knob]["score"],
                "iou": 0.024047244121140936,
                "iou_route": "exact",
                "reward": 0.19499933287181426,
            },
        }
    for name, row in active_pin_changes(arm).items():
        if name in expected:
            expected[name] = _gym_fields(row)
    assert {row.name: _gym_fields(row.model_dump(mode="json")) for row in table.rows} == expected
