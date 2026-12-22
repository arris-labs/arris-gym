"""Verify the frozen Vision2Code replay at the arris 0.14.0 pin."""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from arris_gym import Dialect
from arris_gym.rescore import RescoreEntry, rescore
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

_RECORD = json.loads((FIXTURES / "arris-0.14.0/replay.json").read_bytes())
_CONTROL = json.loads((FIXTURES / "solid-rotate/replay.json").read_bytes())
_PINS = {"before": "0.13.0", "after": "0.14.0"}
_ROOTS = {
    "before": "BENCHCAD_ARRIS_0_14_0_BEFORE",
    "after": "BENCHCAD_ARRIS_0_14_0_REPLAY",
}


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


def _blocker(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "source": row["source"],
        "licence": row["licence"],
        "program_sha256": row["program_sha256"],
        "stage": row["stage"],
        "status": row["score"]["status"],
        "message": row["score"]["message"],
    }


def test_replay_accounts_for_every_arm_record() -> None:
    assert _RECORD.keys() == _CONTROL.keys()
    assert len(_RECORD) == 11
    assert sum(arm["records"] for arm in _RECORD.values()) == 720
    assert sum(arm["upstream_scored"] for arm in _RECORD.values()) == 310
    assert sum(arm["version_only"] for arm in _RECORD.values()) == 662
    assert sum(len(arm["changed"]) for arm in _RECORD.values()) == 58
    for run, paired_count, useful_count, ok_count, refusal_count in (
        ("before", 297, 276, 298, 10),
        ("after", 300, 278, 301, 7),
    ):
        assert sum(arm[run]["paired"] for arm in _RECORD.values()) == paired_count
        assert sum(arm[run]["useful"] for arm in _RECORD.values()) == useful_count
        statuses: Counter[str] = Counter()
        for arm in _RECORD.values():
            statuses.update(arm["statuses"][run])
        assert statuses == {
            "ok": ok_count,
            "arris_refusal": refusal_count,
            "runtime": 5,
            "syntax": 329,
            "unsupported_api": 78,
        }


@pytest.mark.parametrize("arm", _RECORD)
def test_replay_preserves_frozen_inputs_and_reconciles_every_arm(
    arm: str, pilot: dict[str, bytes]
) -> None:
    evidence, control = _RECORD[arm], _CONTROL[arm]
    before, after = evidence["before"], evidence["after"]
    inputs, predictions = frozen_inputs(arm, pilot)
    assert before == control["after"]
    assert before["gym_timeouts"] == after["gym_timeouts"] == []
    assert evidence["statuses"]["before"] == control["statuses"]["after"]
    assert len(inputs) == evidence["records"] == control["records"]
    assert inputs_hash(inputs) == evidence["inputs_sha256"] == control["inputs_sha256"]
    assert (
        evidence["upstream_scored"]
        == control["upstream_scored"]
        == sum(grade["outcome"] == "scored" for _, _, grade in inputs.values())
    )
    changed = evidence["changed"]
    assert evidence["version_only"] + len(changed) == len(inputs)
    statuses = Counter(evidence["statuses"]["before"])
    blockers = dict(control["unpaired_upstream_rows"])
    paired_count, useful_count = before["paired"], before["useful"]
    for name, change in changed.items():
        task, _, grade = inputs[name]
        old, new = change["before"], change["after"]
        assert _gym_payload(old) != _gym_payload(new)
        for run, row in change.items():
            _verify_versions(row, run)
            assert row["name"] == name
            assert row["program_sha256"] == predictions[name]["program_sha256"]
            assert row["step_sha256"] == task["step_sha256"]
            assert (row["source"], row["licence"]) == (task["source"], task["licence"])
        statuses[old["score"]["status"]] -= 1
        statuses[new["score"]["status"]] += 1
        paired_count += paired(new, grade) - paired(old, grade)
        useful_count += useful(new, grade) - useful(old, grade)
        if grade["outcome"] == "scored":
            if not paired(old, grade):
                assert blockers.pop(name) == _blocker(old)
            if not paired(new, grade):
                blockers[name] = _blocker(new)
    assert statuses == Counter(evidence["statuses"]["after"])
    assert statuses.total() == len(inputs)
    assert blockers == evidence["unpaired_upstream_rows"]
    assert len(blockers) == evidence["upstream_scored"] - after["paired"]
    assert (paired_count, useful_count) == (after["paired"], after["useful"])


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
        assert Counter(row["score"]["status"] for row in gym_by_id.values()) == Counter(
            evidence["statuses"][run]
        )
        for name, row in gym_by_id.items():
            _verify_versions(row, run)
            task = inputs[name][0]
            assert (row["source"], row["licence"]) == (task["source"], task["licence"])
        for name, change in evidence["changed"].items():
            assert _gym_payload(gym_by_id[name]) == _gym_payload(change[run])
        expected = _CONTROL[arm] if run == "before" else evidence
        assert {
            name: _blocker(row)
            for name, row in gym_by_id.items()
            if inputs[name][2]["outcome"] == "scored" and not paired(row, inputs[name][2])
        } == expected["unpaired_upstream_rows"]

    if rows.keys() == _PINS.keys():
        before, after = rows["before"], rows["after"]
        assert before.keys() == after.keys()
        changed = {
            name for name, old in before.items() if _gym_payload(old) != _gym_payload(after[name])
        }
        assert changed == evidence["changed"].keys()
        assert len(before) - len(changed) == evidence["version_only"]


@pytest.mark.parametrize("arm", [arm for arm, evidence in _RECORD.items() if evidence["changed"]])
def test_scores_each_changed_program_offline(arm: str, pilot: dict[str, bytes]) -> None:
    inputs, predictions = frozen_inputs(arm, pilot)
    active = active_pin_changes(arm)
    changed = {name: active[name] for name in _RECORD[arm]["changed"]}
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
    for row in table.rows:
        assert row.versions == row.score.versions
        assert row.versions.arris == "0.15.0"
        assert row.versions.numpy == "2.3.4"
        assert row.score.reward_version == 1
    assert {row.name: _gym_payload(row.model_dump(mode="json")) for row in table.rows} == {
        name: _gym_payload(row) for name, row in changed.items()
    }
