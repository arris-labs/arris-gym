"""Verify the frozen 11-arm Vision2Code replay for the Solid transforms."""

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
    active_pin_changes,
    artifact_rows,
    frozen_inputs,
    inputs_hash,
    paired,
    useful,
)
from benchcad_replay_cases import pilot as pilot

_RECORD = json.loads((FIXTURES / "solid-scale/replay.json").read_bytes())
_PIN = json.loads((FIXTURES / "arris-0.13.0/replay.json").read_bytes())
_VAL = json.loads((FIXTURES / "workplane-val/replay.json").read_bytes())
_ROOTS = {
    "before": "BENCHCAD_SOLID_SCALE_BEFORE",
    "after": "BENCHCAD_SOLID_SCALE_REPLAY",
}


def _verify_versions(row: dict[str, Any]) -> None:
    assert row["versions"] == row["score"]["versions"]
    assert row["versions"]["arris"] == "0.13.0"
    assert row["versions"]["numpy"] == "2.3.4"
    assert row["score"]["reward_version"] == 1


def _unpaired_row(row: dict[str, Any]) -> dict[str, Any]:
    """Record the stage and outcome for each upstream-scored row without a pair."""
    return {
        "source": row["source"],
        "licence": row["licence"],
        "program_sha256": row["program_sha256"],
        "stage": row["stage"],
        "status": row["score"]["status"],
        "message": row["score"]["message"],
    }


def test_replay_accounts_for_every_arm_record() -> None:
    assert _RECORD.keys() == _PIN.keys() == _VAL.keys()
    assert len(_RECORD) == 11
    assert sum(arm["records"] for arm in _RECORD.values()) == 720
    assert sum(arm["upstream_scored"] for arm in _RECORD.values()) == 310
    assert sum(len(arm["pin_changed"]) for arm in _RECORD.values()) == 1
    changed = [row for arm in _RECORD.values() for row in arm["changed"].values()]
    assert Counter(row["first_blocker"] for row in changed) == {
        "Solid.scale": 10,
        "Solid.translate": 4,
    }
    for row in changed:
        assert row["after"]["program_status"] == row["after"]["score"]["status"] == "ok"
        assert row["after"]["score"]["iou_route"] == "exact"
        assert row["paired"] == row["useful"] == {"before": False, "after": True}
    for run, counts in (("before", (250, 232)), ("after", (264, 246))):
        paired_count = sum(arm[run]["paired"] for arm in _RECORD.values())
        useful_count = sum(arm[run]["useful"] for arm in _RECORD.values())
        assert (paired_count, useful_count) == counts
    unpaired = [row for arm in _RECORD.values() for row in arm["unpaired_upstream_rows"].values()]
    assert Counter(row["status"] for row in unpaired) == {"unsupported_api": 37, "arris_refusal": 9}
    assert all(row["stage"] == "program" for row in unpaired)


@pytest.mark.parametrize("arm", _RECORD)
def test_replay_preserves_the_frozen_inputs(arm: str, pilot: dict[str, bytes]) -> None:
    evidence, control, val = _RECORD[arm], _PIN[arm], _VAL[arm]
    before, after = evidence["before"], evidence["after"]
    inputs, predictions = frozen_inputs(arm, pilot)
    assert before == control["after"]
    assert control["before"] == val["after"]
    assert before["gym_timeouts"] == after["gym_timeouts"] == []
    assert len(inputs) == evidence["records"] == control["records"] == val["records"]
    assert (
        inputs_hash(inputs)
        == evidence["inputs_sha256"]
        == control["inputs_sha256"]
        == val["inputs_sha256"]
    )
    assert (
        evidence["upstream_scored"]
        == control["upstream_scored"]
        == val["upstream_scored"]
        == sum(grade["outcome"] == "scored" for _, _, grade in inputs.values())
    )
    assert evidence["pin_changed"] == sorted(control["changed"])

    changed = evidence["changed"]
    affected = control["scale_blockers"]
    assert changed.keys() == affected.keys()
    blockers = Counter(control["unpaired_upstream_blockers"])
    for name, row in changed.items():
        task, _, grade = inputs[name]
        old = row["before"]
        assert grade["outcome"] == "scored"
        assert row["upstream_voxel_iou"] == grade["iou"]
        assert row["first_blocker"] == affected[name]["first_blocker"]
        assert old["program_sha256"] == affected[name]["program_sha256"]
        assert old["stage"] == "program"
        assert old["program_status"] == old["score"]["status"] == "unsupported_api"
        assert old["score"]["message"] == row["first_blocker"]
        assert old["score"]["reward"] == -1.0
        blockers[old["score"]["message"]] -= 1
        for run in _ROOTS:
            gym = row[run]
            assert gym["name"] == name
            assert gym["program_sha256"] == predictions[name]["program_sha256"]
            assert gym["step_sha256"] == task["step_sha256"]
            assert (gym["source"], gym["licence"]) == (task["source"], task["licence"])
            assert row["paired"][run] == paired(gym, grade)
            assert row["useful"][run] == useful(gym, grade)
            _verify_versions(gym)

    for metric in ("paired", "useful"):
        assert after[metric] == before[metric] + sum(
            row[metric]["after"] - row[metric]["before"] for row in changed.values()
        )
    unpaired = evidence["unpaired_upstream_rows"]
    assert Counter(row["message"] for row in unpaired.values()) == blockers
    assert len(unpaired) == evidence["upstream_scored"] - after["paired"]
    assert unpaired.keys().isdisjoint(changed)
    for name, row in unpaired.items():
        task, _, grade = inputs[name]
        assert grade["outcome"] == "scored"
        assert row["program_sha256"] == predictions[name]["program_sha256"]
        assert (row["source"], row["licence"]) == (task["source"], task["licence"])


@pytest.mark.parametrize("arm", _RECORD)
def test_replay_matches_the_artifact_roots(arm: str, pilot: dict[str, bytes]) -> None:
    roots = {run: root for run, var in _ROOTS.items() if (root := os.environ.get(var))}
    if not roots:
        pytest.skip("set BENCHCAD_SOLID_SCALE_REPLAY or BENCHCAD_SOLID_SCALE_BEFORE")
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
        if run == "before":
            for name in evidence["pin_changed"]:
                assert gym_by_id[name] == _PIN[arm]["changed"][name]["after"]
        else:
            assert {
                name: _unpaired_row(row)
                for name, row in gym_by_id.items()
                if inputs[name][2]["outcome"] == "scored" and not paired(row, inputs[name][2])
            } == evidence["unpaired_upstream_rows"]

    if rows.keys() == _ROOTS.keys():
        # The arm, official ID and program hash identify the prediction across runs.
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


@pytest.mark.parametrize("arm", [arm for arm, evidence in _RECORD.items() if evidence["changed"]])
def test_scores_each_changed_program_offline(arm: str, pilot: dict[str, bytes]) -> None:
    inputs, predictions = frozen_inputs(arm, pilot)
    changed = _RECORD[arm]["changed"]
    table = rescore(
        [
            RescoreEntry(
                name=name,
                source=inputs[name][0]["source"],
                licence=inputs[name][0]["licence"],
                dialect=Dialect.CQ,
                program=predictions[name]["program"] or "",
                step=pilot[f"targets/{name}.step"].decode(),
            )
            for name in changed
        ],
        workers=4,
        score_timeout=60,
    )
    assert len(table.rows) == len(changed)
    active = active_pin_changes(arm)
    for row in table.rows:
        expected = active.get(row.name, changed[row.name]["after"])
        actual = row.model_dump(mode="json")
        assert row.versions == row.score.versions
        assert row.versions.arris == "0.14.0"
        assert row.versions.numpy == "2.3.4"
        assert row.score.reward_version == 1
        versions = {
            **actual["versions"],
            "arris": expected["versions"]["arris"],
            "arris_gym": expected["versions"]["arris_gym"],
        }
        actual["versions"] = actual["score"]["versions"] = versions
        assert json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True)
