"""Verify the frozen 11-arm Vision2Code replay for solid cone and Boolean forms."""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from arris_gym import Score
from benchcad_replay_cases import (
    FIXTURES,
    artifact_rows,
    frozen_inputs,
    inputs_hash,
    paired,
    useful,
)
from benchcad_replay_cases import pilot as pilot

_RECORD = json.loads((FIXTURES / "solid-fuse/replay.json").read_bytes())
_CONTROL = json.loads((FIXTURES / "cq-plane/replay.json").read_bytes())
_ROOTS = {
    "before": "BENCHCAD_SOLID_FUSE_BEFORE",
    "after": "BENCHCAD_SOLID_FUSE_REPLAY",
}
_PROGRAM_DEADLINE = 5.0
_TARGET_DEADLINE = 5.0
_SCORE_DEADLINE = 60.0
_WORKERS = 4
_EXPECTED_CHANGES = {
    ("expansion/gpt-6.1-terra", "venturi_tube_001778_s20260505"): ("Solid.makeCone", "ok", ""),
    ("expansion/gpt-6.1-terra", "venturi_tube_005998_s20260505"): ("Solid.makeCone", "ok", ""),
    ("matched/gpt-6.2-sol", "venturi_tube_009069_s20260505"): ("Solid.makeCone", "ok", ""),
    ("matched/gpt-6-luna", "lobed_knob_002911_s20260505"): (
        "Solid.fuse",
        "unsupported_api",
        "Solid.cut(Solid)",
    ),
    ("matched/gpt-6-luna", "lobed_knob_008970_s20260505"): (
        "Solid.fuse",
        "unsupported_api",
        "Solid.cut(Solid)",
    ),
    ("matched/gpt-6-luna", "lobed_knob_008476_s20260505"): (
        "Solid.fuse",
        "arris_refusal",
        "kernel bug: one curve entered twice on a face was not found",
    ),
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
    assert _RECORD.keys() == _CONTROL.keys()
    assert len(_RECORD) == 11
    assert sum(arm["records"] for arm in _RECORD.values()) == 720
    assert sum(arm["upstream_scored"] for arm in _RECORD.values()) == 310
    assert {
        (arm, name) for arm, evidence in _RECORD.items() for name in evidence["changed"]
    } == _EXPECTED_CHANGES.keys()
    for run, counts in (("before", (289, 271)), ("after", (292, 274))):
        assert (
            tuple(
                sum(arm[run][metric] for arm in _RECORD.values()) for metric in ("paired", "useful")
            )
            == counts
        )
        statuses: Counter[str] = Counter()
        for arm in _RECORD.values():
            statuses.update(arm["statuses"][run])
        unsupported, refusals, ok = (87, 9, 290) if run == "before" else (83, 10, 293)
        assert statuses == {
            "syntax": 329,
            "ok": ok,
            "unsupported_api": unsupported,
            "arris_refusal": refusals,
            "runtime": 5,
        }
        assert statuses.total() == 720

    unpaired = [row for arm in _RECORD.values() for row in arm["unpaired_upstream_rows"].values()]
    assert Counter(row["status"] for row in unpaired) == {"unsupported_api": 8, "arris_refusal": 10}
    assert all(row["stage"] == "program" for row in unpaired)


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

    changes = evidence["changed"]
    expected_unpaired = dict(control["unpaired_upstream_rows"])
    for name, change in changes.items():
        task, _, grade = inputs[name]
        old, new = change["before"], change["after"]
        assert change["upstream_outcome"] == grade["outcome"]
        assert change["upstream_voxel_iou"] == grade["iou"]
        assert old["target_sha256"] == new["target_sha256"]
        old_message, status, message = _EXPECTED_CHANGES[arm, name]
        assert old["score"]["message"] == old_message
        assert old["stage"] == "program"
        assert old["program_status"] == old["score"]["status"] == "unsupported_api"
        assert new["program_status"] == new["score"]["status"] == status
        assert new["score"]["message"] == message
        assert new["stage"] == ("none" if status == "ok" else "program")
        assert grade["outcome"] == "scored"
        assert _blocker(old) == expected_unpaired.pop(name)
        assert change["paired"] == change["useful"] == {"before": False, "after": status == "ok"}
        if status != "ok":
            expected_unpaired[name] = _blocker(new)

        for run in _ROOTS:
            row = change[run]
            assert row["name"] == name
            assert row["program_sha256"] == predictions[name]["program_sha256"]
            assert row["step_sha256"] == task["step_sha256"]
            assert (row["source"], row["licence"]) == (task["source"], task["licence"])
            assert change["paired"][run] == paired(row, grade)
            assert change["useful"][run] == useful(row, grade)
            _verify_versions(row)

        timing = change["timing"]
        assert 0 < timing["program_wall_margin_seconds"] <= _PROGRAM_DEADLINE
        assert 0 < timing["target_wall_margin_seconds"] <= _TARGET_DEADLINE
        concurrent = timing["concurrent_score_wall_margins_seconds"]
        if new["stage"] == "none":
            assert 0 < timing["scoring_wall_margin_seconds"] <= _SCORE_DEADLINE
            assert len(concurrent) == _WORKERS
            assert all(0 < margin <= _SCORE_DEADLINE for margin in concurrent)
            assert timing["score_digest"] == Score.model_validate(new["score"]).digest()
        else:
            assert timing["scoring_wall_margin_seconds"] is timing["score_digest"] is None
            assert concurrent == []

    statuses = Counter(evidence["statuses"]["before"])
    for change in changes.values():
        statuses.subtract([change["before"]["score"]["status"]])
        statuses.update([change["after"]["score"]["status"]])
    assert statuses == Counter(evidence["statuses"]["after"])
    assert statuses.total() == len(inputs)
    for metric in ("paired", "useful"):
        assert after[metric] == before[metric] + sum(
            change[metric]["after"] - change[metric]["before"] for change in changes.values()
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
        assert Counter(row["score"]["status"] for row in gym_by_id.values()) == Counter(
            evidence["statuses"][run]
        )
        for name, row in gym_by_id.items():
            task = inputs[name][0]
            assert (row["source"], row["licence"]) == (task["source"], task["licence"])
            _verify_versions(row)
        for name, change in evidence["changed"].items():
            assert json.dumps(gym_by_id[name], sort_keys=True) == json.dumps(
                change[run], sort_keys=True
            )
        expected = _CONTROL[arm] if run == "before" else evidence
        assert {
            name: _blocker(row)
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
