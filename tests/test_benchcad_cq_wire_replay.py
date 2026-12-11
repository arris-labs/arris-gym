"""Verify the frozen 11-arm Vision2Code replay for wires and placed boxes."""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from arris_gym import Dialect, Score
from arris_gym.rescore import RescoreEntry, RescoreRow, rescore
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

_RECORD = json.loads((FIXTURES / "cq-wire/replay.json").read_bytes())
_CONTROL = json.loads((FIXTURES / "workplane-translate-vector/replay.json").read_bytes())
_ROOTS = {
    "before": "BENCHCAD_CQ_WIRE_BEFORE",
    "after": "BENCHCAD_CQ_WIRE_REPLAY",
}
_ASTRA_ARM = "matched/gpt-6.2-astra"
_ASTRA = "phone_stand_000985_s20260505"
_LUNA_ARM = "matched/gpt-6-luna"
_LUNA = "phone_stand_007788_s20260505"
_CHANGED = {_ASTRA_ARM: _ASTRA, _LUNA_ARM: _LUNA}
_PROGRAM_DEADLINE = 5.0
_TARGET_DEADLINE = 5.0
_SCORE_DEADLINE = 60.0
_WORKERS = 4


def _blocker(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "source": row["source"],
        "licence": row["licence"],
        "program_sha256": row["program_sha256"],
        "stage": row["stage"],
        "status": row["score"]["status"],
        "message": row["score"]["message"],
    }


def _row_bytes(row: dict[str, Any]) -> bytes:
    return json.dumps(row, sort_keys=True).encode()


def test_replay_accounts_for_every_arm_record() -> None:
    assert _RECORD.keys() == _CONTROL.keys()
    assert len(_RECORD) == 11
    assert sum(arm["records"] for arm in _RECORD.values()) == 720
    assert sum(arm["upstream_scored"] for arm in _RECORD.values()) == 310
    assert {
        (arm, name) for arm, evidence in _RECORD.items() for name in evidence["changed"]
    } == set(_CHANGED.items())
    for run, counts, ok, unsupported in (
        ("before", (295, 275), 296, 80),
        ("after", (296, 276), 297, 79),
    ):
        assert (
            tuple(
                sum(arm[run][metric] for arm in _RECORD.values()) for metric in ("paired", "useful")
            )
            == counts
        )
        statuses: Counter[str] = Counter()
        for arm in _RECORD.values():
            assert arm[run]["gym_timeouts"] == []
            statuses.update(arm["statuses"][run])
        assert statuses == {
            "syntax": 329,
            "ok": ok,
            "unsupported_api": unsupported,
            "arris_refusal": 10,
            "runtime": 5,
        }
        assert statuses.total() == 720

    blockers = [row for arm in _RECORD.values() for row in arm["unpaired_upstream_rows"].values()]
    assert Counter(row["status"] for row in blockers) == {"unsupported_api": 4, "arris_refusal": 10}
    assert all(row["stage"] == "program" for row in blockers)
    assert Counter(row["message"] for row in blockers if row["status"] == "unsupported_api") == {
        "Solid.rotate": 1,
        "Solid.makeLoft": 1,
        "Vector.normalized": 1,
        "Workplane.add": 1,
    }


@pytest.mark.parametrize("arm", _RECORD)
def test_replay_preserves_frozen_inputs_and_reconciles_every_arm(
    arm: str, pilot: dict[str, bytes]
) -> None:
    evidence, control = _RECORD[arm], _CONTROL[arm]
    before, after = evidence["before"], evidence["after"]
    inputs, _ = frozen_inputs(arm, pilot)
    assert before == control["after"]
    assert evidence["statuses"]["before"] == control["statuses"]["after"]
    assert len(inputs) == evidence["records"] == control["records"]
    assert inputs_hash(inputs) == evidence["inputs_sha256"] == control["inputs_sha256"]
    assert (
        evidence["upstream_scored"]
        == control["upstream_scored"]
        == sum(grade["outcome"] == "scored" for _, _, grade in inputs.values())
    )

    statuses = Counter(evidence["statuses"]["before"])
    blockers = dict(control["unpaired_upstream_rows"])
    for name, change in evidence["changed"].items():
        task, prediction, grade = inputs[name]
        assert change["upstream_outcome"] == grade["outcome"] == "scored"
        assert change["upstream_voxel_iou"] == grade["iou"]
        assert blockers.pop(name) == _blocker(change["before"])
        statuses.subtract([change["before"]["score"]["status"]])
        statuses.update([change["after"]["score"]["status"]])
        if not paired(change["after"], grade):
            blockers[name] = _blocker(change["after"])
        for run in _ROOTS:
            row = change[run]
            assert row["name"] == name
            assert row["program_sha256"] == prediction["program_sha256"]
            assert row["step_sha256"] == task["step_sha256"]
            assert (row["source"], row["licence"]) == (task["source"], task["licence"])
            assert change["paired"][run] == paired(row, grade)
            assert change["useful"][run] == useful(row, grade)
            assert row["versions"] == row["score"]["versions"]
            assert row["versions"]["arris"] == "0.13.0"
            assert row["versions"]["numpy"] == "2.3.4"
            assert row["score"]["reward_version"] == 1

    assert statuses == Counter(evidence["statuses"]["after"])
    assert evidence["unpaired_upstream_rows"] == blockers
    assert len(blockers) == evidence["upstream_scored"] - after["paired"]
    for metric in ("paired", "useful"):
        assert after[metric] == before[metric] + sum(
            change[metric]["after"] - change[metric]["before"]
            for change in evidence["changed"].values()
        )
    # The canonical digests omit score messages. Luna changes only its blocker.
    if arm == _ASTRA_ARM:
        assert before["gym_digest"] != after["gym_digest"]
        assert before["comparison_digest"] != after["comparison_digest"]
    else:
        assert before == after


def test_astra_score_and_deadline_probe() -> None:
    change = _RECORD[_ASTRA_ARM]["changed"][_ASTRA]
    before, after = change["before"], change["after"]
    assert before["program_status"] == before["score"]["status"] == "unsupported_api"
    assert before["score"]["message"] == "cq.Wire"
    assert before["stage"] == "program"
    assert after["program_status"] == after["score"]["status"] == "ok"
    assert after["stage"] == "none"
    assert after["score"]["iou_route"] == "exact"
    assert after["score"]["iou"] == 0
    assert change["paired"] == change["useful"] == {"before": False, "after": True}

    timing = change["timing"]
    assert 0 < timing["program_wall_margin_seconds"] <= _PROGRAM_DEADLINE
    assert 0 < timing["target_wall_margin_seconds"] <= _TARGET_DEADLINE
    assert 0 < timing["scoring_wall_margin_seconds"] <= _SCORE_DEADLINE
    concurrent = timing["concurrent_score_wall_margins_seconds"]
    assert len(concurrent) == _WORKERS
    assert all(0 < margin <= _SCORE_DEADLINE for margin in concurrent)
    assert timing["score_digest"] == Score.model_validate(after["score"]).digest()


def test_luna_first_blocker_moves_to_rotation() -> None:
    change = _RECORD[_LUNA_ARM]["changed"][_LUNA]
    before, after = change["before"], change["after"]
    assert before["program_status"] == before["score"]["status"] == "unsupported_api"
    assert before["score"]["message"] == "cq.Wire"
    assert before["stage"] == "program"
    assert after == {**before, "score": {**before["score"], "message": "Solid.rotate"}}
    assert change["paired"] == change["useful"] == {"before": False, "after": False}


def test_replay_rescores_changed_record_offline(pilot: dict[str, bytes]) -> None:
    arm, name = _ASTRA_ARM, _ASTRA
    inputs, predictions = frozen_inputs(arm, pilot)
    task = inputs[name][0]
    table = rescore(
        [
            RescoreEntry(
                name=name,
                source=task["source"],
                licence=task["licence"],
                dialect=Dialect.CQ,
                program=predictions[name]["program"],
                step=pilot[f"targets/{name}.step"].decode(),
            )
        ],
        workers=_WORKERS,
        score_timeout=_SCORE_DEADLINE,
    )
    (row,) = table.rows
    expected = active_pin_changes(arm).get(name, _RECORD[arm]["changed"][name]["after"])
    assert row.versions == row.score.versions
    assert row.versions.arris == "0.14.0"
    versions = {"arris_gym", "arris"}
    exclude: dict[str, Any] = {"versions": versions, "score": {"versions": versions}}
    assert _row_bytes(row.model_dump(mode="json", exclude=exclude)) == _row_bytes(
        RescoreRow.model_validate(expected).model_dump(mode="json", exclude=exclude)
    )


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
        for name, change in evidence["changed"].items():
            assert _row_bytes(gym_by_id[name]) == _row_bytes(change[run])
        expected = _CONTROL[arm] if run == "before" else evidence
        assert {
            name: _blocker(row)
            for name, row in gym_by_id.items()
            if inputs[name][2]["outcome"] == "scored" and not paired(row, inputs[name][2])
        } == expected["unpaired_upstream_rows"]

    if rows.keys() == _ROOTS.keys():
        before, after = rows["before"], rows["after"]
        assert before.keys() == after.keys()
        assert {name: row["program_sha256"] for name, row in before.items()} == {
            name: row["program_sha256"] for name, row in after.items()
        }
        assert {
            name for name, old in before.items() if _row_bytes(old) != _row_bytes(after[name])
        } == evidence["changed"].keys()
