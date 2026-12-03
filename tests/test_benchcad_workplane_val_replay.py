"""Verify the frozen Vision2Code replay for Workplane.val."""

from __future__ import annotations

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
    artifact_rows,
    frozen_inputs,
    inputs_hash,
    paired,
    unpaired_blockers,
    useful,
)
from benchcad_replay_cases import pilot as pilot

_RECORD = json.loads((FIXTURES / "workplane-val/replay.json").read_bytes())
_CONTROL = json.loads((FIXTURES / "workplane-clean/replay.json").read_bytes())
_PREDICTIONS = [
    json.loads(line)
    for line in (FIXTURES.parent / "workplane-val/vision2code.jsonl").read_text().splitlines()
]
_VAL = "Workplane.val"


def _gym_fields(row: dict[str, Any]) -> dict[str, Any]:
    """Keep row and score fields apart from the recorded software versions."""
    return {
        **{key: value for key, value in row.items() if key != "versions"},
        "score": {key: value for key, value in row["score"].items() if key != "versions"},
    }


def test_val_accounts_for_every_arm_record() -> None:
    assert _RECORD.keys() == _CONTROL.keys()
    assert len(_RECORD) == 11
    assert sum(arm["records"] for arm in _RECORD.values()) == 720
    assert sum(arm["upstream_scored"] for arm in _RECORD.values()) == 310
    changed = [row for arm in _RECORD.values() for row in arm["changed"].values()]
    assert len(changed) == 16
    assert Counter(row["after"]["program_status"] for row in changed) == {
        "ok": 2,
        "unsupported_api": 14,
    }
    assert Counter(row["after"]["score"]["message"] for row in changed if not row["paired"]) == {
        "Solid.scale": 10,
        "Solid.translate": 4,
    }
    for metric, counts in (("paired", (248, 250)), ("useful", (230, 232))):
        assert (
            tuple(sum(arm[run][metric] for arm in _RECORD.values()) for run in ("before", "after"))
            == counts
        )


@pytest.mark.parametrize("arm", _RECORD)
def test_val_replays_the_frozen_inputs(arm: str, pilot: dict[str, bytes]) -> None:
    evidence, control = _RECORD[arm], _CONTROL[arm]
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
    expected = {row["record_id"]: row for row in _PREDICTIONS if row["arm"] == arm}
    blockers = Counter(control["unpaired_upstream_blockers"])
    assert len(changed) == blockers.pop(_VAL, 0)
    assert changed.keys() == expected.keys()
    for metric in ("paired", "useful"):
        assert after[metric] == before[metric] + sum(row[metric] for row in changed.values())
    for name, row in changed.items():
        task, _, grade = inputs[name]
        old, new = row["before"], row["after"]
        assert grade["outcome"] == "scored"
        assert old["stage"] == "program"
        assert old["program_status"] == old["score"]["status"] == "unsupported_api"
        assert old["score"]["message"] == _VAL
        assert old["score"]["reward"] == -1.0
        assert row["upstream_voxel_iou"] == grade["iou"]
        for gym in (old, new):
            assert gym["name"] == name
            assert (
                gym["program_sha256"]
                == predictions[name]["program_sha256"]
                == expected[name]["program_sha256"]
            )
            assert gym["step_sha256"] == task["step_sha256"]
            assert gym["source"] == task["source"] == expected[name]["source"]
            assert gym["licence"] == task["licence"] == expected[name]["licence"]
            assert gym["score"]["reward_version"] == 1
        assert row["paired"] == paired(new, grade)
        assert row["useful"] == useful(new, grade)

        if next_call := expected[name]["next"]:
            assert new["stage"] == "program"
            assert new["program_status"] == new["score"]["status"] == "unsupported_api"
            assert new["score"]["message"] == next_call
            assert new["score"]["reward"] == -1.0
            assert not row["paired"]
            blockers[next_call] += 1
        else:
            assert new["stage"] == "none"
            assert new["program_status"] == new["score"]["status"] == "ok"
            assert row["paired"]
            assert row["useful"]
            # The unit-scale prediction fits inside the original STEP's through bore.
            assert new["score"]["iou"] == 0.0
            assert new["score"]["iou_route"] == "exact"
    assert blockers == evidence["unpaired_upstream_blockers"]
    assert blockers.total() == evidence["upstream_scored"] - after["paired"]

    old_rows = new_rows = None
    if control_root := os.environ.get("BENCHCAD_WORKPLANE_VAL_BEFORE"):
        old_rows = artifact_rows(Path(control_root) / arm, before, inputs)
        assert {
            name
            for name, row in old_rows.items()
            if inputs[name][2]["outcome"] == "scored" and row["score"]["message"] == _VAL
        } == changed.keys()
        assert {name: _gym_fields(old_rows[name]) for name in changed} == {
            name: row["before"] for name, row in changed.items()
        }
        assert unpaired_blockers(old_rows, inputs) == control["unpaired_upstream_blockers"]
    if replay_root := os.environ.get("BENCHCAD_WORKPLANE_VAL_REPLAY"):
        new_rows = artifact_rows(Path(replay_root) / arm, after, inputs)
        assert {name: _gym_fields(new_rows[name]) for name in changed} == {
            name: row["after"] for name, row in changed.items()
        }
        assert unpaired_blockers(new_rows, inputs) == blockers
    if old_rows is not None and new_rows is not None:
        assert {name for name in inputs if old_rows[name] != new_rows[name]} == changed.keys()


_VAL_SCORED = {
    arm: {name: row for name, row in evidence["changed"].items() if row["paired"]}
    for arm, evidence in _RECORD.items()
    if any(row["paired"] for row in evidence["changed"].values())
}


@pytest.mark.parametrize("arm", _VAL_SCORED)
def test_val_reproduces_its_two_paired_scores_offline(arm: str, pilot: dict[str, bytes]) -> None:
    changed = _VAL_SCORED[arm]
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
    assert {row.name: _gym_fields(row.model_dump(mode="json")) for row in table.rows} == {
        name: row["after"] for name, row in changed.items()
    }
