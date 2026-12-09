"""Verify the frozen 11-arm Vision2Code replay at the arris 0.13.0 pin."""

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
    unpaired_blockers,
    useful,
)
from benchcad_replay_cases import pilot as pilot

_RECORD = json.loads((FIXTURES / "arris-0.13.0/replay.json").read_bytes())
_CONTROL = json.loads((FIXTURES / "workplane-val/replay.json").read_bytes())
_SCALE_BLOCKERS = [
    row
    for line in (FIXTURES.parent / "workplane-val/vision2code.jsonl").read_text().splitlines()
    if (row := json.loads(line))["next"] in ("Solid.scale", "Solid.translate")
]
_PINS = {"before": "0.12.0", "after": "0.13.0"}


def _verify_versions(row: dict[str, Any], run: str) -> None:
    assert row["versions"] == row["score"]["versions"]
    assert row["versions"]["arris"] == _PINS[run]
    assert row["versions"]["numpy"] == "2.3.4"
    assert row["score"]["reward_version"] == 1


def _gym_payload(row: dict[str, Any]) -> str:
    """Compare every field other than software versions with exact float representations."""
    return json.dumps(
        {
            **{key: value for key, value in row.items() if key != "versions"},
            "score": {key: value for key, value in row["score"].items() if key != "versions"},
        },
        sort_keys=True,
    )


def _check_scale_blocker(row: dict[str, Any], first_blocker: str) -> None:
    assert row["stage"] == "program"
    assert row["program_status"] == row["score"]["status"] == "unsupported_api"
    assert row["score"]["message"] == first_blocker
    assert row["score"]["reward"] == -1.0


def test_replay_accounts_for_every_arm_record() -> None:
    assert _RECORD.keys() == _CONTROL.keys()
    assert len(_RECORD) == 11
    assert sum(arm["records"] for arm in _RECORD.values()) == 720
    assert sum(arm["upstream_scored"] for arm in _RECORD.values()) == 310
    assert sum(arm["version_only"] for arm in _RECORD.values()) == 719
    assert sum(len(arm["changed"]) for arm in _RECORD.values()) == 1
    assert Counter(
        row["first_blocker"] for arm in _RECORD.values() for row in arm["scale_blockers"].values()
    ) == {"Solid.scale": 10, "Solid.translate": 4}
    for run in _PINS:
        assert sum(arm[run]["paired"] for arm in _RECORD.values()) == 250
        assert sum(arm[run]["useful"] for arm in _RECORD.values()) == 232


@pytest.mark.parametrize("arm", _RECORD)
def test_replay_preserves_the_frozen_inputs(arm: str, pilot: dict[str, bytes]) -> None:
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
    assert evidence["version_only"] + len(changed) == len(inputs)
    assert evidence["unpaired_upstream_blockers"] == control["unpaired_upstream_blockers"]
    assert sum(evidence["unpaired_upstream_blockers"].values()) == (
        evidence["upstream_scored"] - after["paired"]
    )

    blockers = evidence["scale_blockers"]
    predictions_with_first_blocker = {
        row["record_id"]: {
            "program_sha256": row["program_sha256"],
            "first_blocker": row["next"],
        }
        for row in _SCALE_BLOCKERS
        if row["arm"] == arm
    }
    assert blockers == predictions_with_first_blocker
    for name in blockers:
        assert inputs[name][2]["outcome"] == "scored"
        assert blockers[name]["program_sha256"] == predictions[name]["program_sha256"]

    for name, row in changed.items():
        task, _, grade = inputs[name]
        assert row["upstream_voxel_iou"] == grade["iou"]
        assert _gym_payload(row["before"]) != _gym_payload(row["after"])
        for run in _PINS:
            gym = row[run]
            assert gym["name"] == name
            assert gym["program_sha256"] == predictions[name]["program_sha256"]
            assert gym["step_sha256"] == task["step_sha256"]
            assert (gym["source"], gym["licence"]) == (task["source"], task["licence"])
            assert row["paired"][run] == paired(gym, grade)
            assert row["useful"][run] == useful(gym, grade)
            _verify_versions(gym, run)
    for metric in ("paired", "useful"):
        assert after[metric] == before[metric] + sum(
            row[metric]["after"] - row[metric]["before"] for row in changed.values()
        )
        assert all(row[metric]["before"] == row[metric]["after"] for row in changed.values())


@pytest.mark.parametrize("arm", _RECORD)
def test_replay_matches_the_artifact_roots(arm: str, pilot: dict[str, bytes]) -> None:
    roots = {
        "before": os.environ.get("BENCHCAD_ARRIS_0_13_0_BEFORE"),
        "after": os.environ.get("BENCHCAD_ARRIS_0_13_0_REPLAY"),
    }
    if not any(roots.values()):
        pytest.skip("set BENCHCAD_ARRIS_0_13_0_REPLAY or BENCHCAD_ARRIS_0_13_0_BEFORE")
    evidence = _RECORD[arm]
    inputs, _ = frozen_inputs(arm, pilot)
    # Both artifacts are checked against the same arm, official IDs and program/STEP hashes.
    rows = {
        run: artifact_rows(Path(root) / arm, evidence[run], inputs)
        for run, root in roots.items()
        if root is not None
    }
    for run, gym_by_id in rows.items():
        for name, row in gym_by_id.items():
            _verify_versions(row, run)
            task = inputs[name][0]
            assert (row["source"], row["licence"]) == (task["source"], task["licence"])
        assert unpaired_blockers(gym_by_id, inputs) == evidence["unpaired_upstream_blockers"]
        for name, change in evidence["changed"].items():
            assert gym_by_id[name] == change[run]
        for name, blocker in evidence["scale_blockers"].items():
            row = gym_by_id[name]
            assert row["program_sha256"] == blocker["program_sha256"]
            _check_scale_blocker(row, blocker["first_blocker"])

    if rows.keys() == _PINS.keys():
        # Include the arm and program hash in the join, even for version-only rows.
        before, after = (
            {(arm, name, row["program_sha256"]): row for name, row in rows[run].items()}
            for run in _PINS
        )
        assert before.keys() == after.keys()
        changed = set()
        version_only = 0
        for key, old in before.items():
            new = after[key]
            if _gym_payload(old) != _gym_payload(new):
                changed.add(key[1])
            else:
                assert old != new
                version_only += 1
        assert changed == evidence["changed"].keys()
        assert version_only == evidence["version_only"]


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
                program=predictions[name]["program"],
                step=pilot[f"targets/{name}.step"].decode(),
            )
            for name in changed
        ],
        workers=4,
        score_timeout=60,
    )
    active = active_pin_changes(arm)
    for row in table.rows:
        assert row.versions == row.score.versions
        assert row.versions.arris == "0.14.0"
        assert row.versions.numpy == "2.3.4"
        assert row.score.reward_version == 1
    assert {row.name: _gym_payload(row.model_dump(mode="json")) for row in table.rows} == {
        name: _gym_payload(active.get(name, change["after"])) for name, change in changed.items()
    }
