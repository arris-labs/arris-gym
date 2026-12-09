"""Verify the frozen 11-arm Vision2Code replay for standalone solid rotation."""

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

_RECORD = json.loads((FIXTURES / "solid-rotate/replay.json").read_bytes())
_CONTROL = json.loads((FIXTURES / "cq-wire/replay.json").read_bytes())
_ROOTS = {
    "before": "BENCHCAD_SOLID_ROTATE_BEFORE",
    "after": "BENCHCAD_SOLID_ROTATE_REPLAY",
}
_LUNA_ARM = "matched/gpt-6-luna"
_LUNA = "phone_stand_007788_s20260505"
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


def _row_json(row: dict[str, Any]) -> str:
    return json.dumps(row, sort_keys=True)


def test_replay_accounts_for_every_arm_record() -> None:
    assert _RECORD.keys() == _CONTROL.keys()
    assert len(_RECORD) == 11
    assert sum(arm["records"] for arm in _RECORD.values()) == 720
    assert sum(arm["upstream_scored"] for arm in _RECORD.values()) == 310
    assert {(arm, name) for arm, evidence in _RECORD.items() for name in evidence["changed"]} == {
        (_LUNA_ARM, _LUNA)
    }
    for run, paired_count, ok_count, unsupported_count in (
        ("before", 296, 297, 79),
        ("after", 297, 298, 78),
    ):
        assert sum(arm[run]["paired"] for arm in _RECORD.values()) == paired_count
        assert sum(arm[run]["useful"] for arm in _RECORD.values()) == 276
        statuses: Counter[str] = Counter()
        for arm in _RECORD.values():
            assert arm[run]["gym_timeouts"] == []
            statuses.update(arm["statuses"][run])
        assert statuses == {
            "syntax": 329,
            "ok": ok_count,
            "unsupported_api": unsupported_count,
            "arris_refusal": 10,
            "runtime": 5,
        }
        assert statuses.total() == 720

    blockers = [row for arm in _RECORD.values() for row in arm["unpaired_upstream_rows"].values()]
    assert Counter(row["status"] for row in blockers) == {"unsupported_api": 3, "arris_refusal": 10}
    assert all(row["stage"] == "program" for row in blockers)
    assert Counter(row["message"] for row in blockers if row["status"] == "unsupported_api") == {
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
    assert len(evidence["unpaired_upstream_rows"]) == evidence["upstream_scored"] - after["paired"]

    if arm == _LUNA_ARM:
        blockers = dict(control["unpaired_upstream_rows"])
        change = evidence["changed"][_LUNA]
        old, new = change["before"], change["after"]
        assert _row_json(old) == _row_json(control["changed"][_LUNA]["after"])
        assert blockers.pop(_LUNA) == _blocker(old)
        assert evidence["unpaired_upstream_rows"] == blockers
        statuses = Counter(evidence["statuses"]["before"])
        statuses[old["score"]["status"]] -= 1
        statuses[new["score"]["status"]] += 1
        assert statuses == Counter(evidence["statuses"]["after"])
        assert after["paired"] == before["paired"] + 1
        assert after["useful"] == before["useful"]
        assert before["gym_digest"] != after["gym_digest"]
        assert before["comparison_digest"] != after["comparison_digest"]
    else:
        assert before == after
        assert evidence["statuses"]["before"] == evidence["statuses"]["after"]
        assert evidence["unpaired_upstream_rows"] == control["unpaired_upstream_rows"]


def test_luna_pair_matches_the_diagnostic_score_and_timing_probe(pilot: dict[str, bytes]) -> None:
    change = _RECORD[_LUNA_ARM]["changed"][_LUNA]
    before, after = change["before"], change["after"]
    inputs, _ = frozen_inputs(_LUNA_ARM, pilot)
    task, prediction, grade = inputs[_LUNA]
    assert change["upstream_outcome"] == grade["outcome"] == "scored"
    assert change["upstream_voxel_iou"] == grade["iou"] == 0
    assert before["program_status"] == before["score"]["status"] == "unsupported_api"
    assert before["score"]["message"] == "Solid.rotate"
    assert before["stage"] == "program"
    assert after["program_status"] == after["score"]["status"] == "ok"
    assert after["stage"] == "none"
    assert after["score"]["iou_route"] == "exact"
    assert after["score"]["field"]["voxel_iou_64"] == 0
    for run in _ROOTS:
        row = change[run]
        assert row["name"] == _LUNA
        assert row["program_sha256"] == prediction["program_sha256"]
        assert row["step_sha256"] == task["step_sha256"]
        assert (row["source"], row["licence"]) == (task["source"], task["licence"])
        assert row["versions"] == row["score"]["versions"]
        assert row["versions"]["arris"] == "0.13.0"
        assert row["versions"]["numpy"] == "2.3.4"
        assert row["score"]["reward_version"] == 1
        assert change["paired"][run] == paired(row, grade)
        assert change["useful"][run] == useful(row, grade)
    assert change["paired"] == {"before": False, "after": True}
    assert change["useful"] == {"before": False, "after": False}

    diagnostic_path = FIXTURES.parent / "solid-rotate/luna.json"
    diagnostic = json.loads(diagnostic_path.read_bytes())["workplane_substitution"]
    assert after["candidate_sha256"] == diagnostic["body_sha256"]
    assert _row_json(after["score"]) == _row_json(diagnostic["score"])

    timing = change["timing"]
    assert 0 < timing["program_wall_margin_seconds"] <= _PROGRAM_DEADLINE
    assert 0 < timing["target_wall_margin_seconds"] <= _TARGET_DEADLINE
    assert 0 < timing["scoring_wall_margin_seconds"] <= _SCORE_DEADLINE
    concurrent = timing["concurrent_score_wall_margins_seconds"]
    assert len(concurrent) == _WORKERS
    assert all(0 < margin <= _SCORE_DEADLINE for margin in concurrent)
    assert timing["score_digest"] == Score.model_validate(after["score"]).digest()


def test_replay_rescores_luna_offline(pilot: dict[str, bytes]) -> None:
    inputs, predictions = frozen_inputs(_LUNA_ARM, pilot)
    task, _, _ = inputs[_LUNA]
    table = rescore(
        [
            RescoreEntry(
                name=_LUNA,
                source=task["source"],
                licence=task["licence"],
                dialect=Dialect.CQ,
                program=predictions[_LUNA]["program"],
                step=pilot[f"targets/{_LUNA}.step"].decode(),
            )
        ],
        workers=_WORKERS,
        score_timeout=_SCORE_DEADLINE,
    )
    (row,) = table.rows
    archived = _RECORD[_LUNA_ARM]["changed"][_LUNA]["after"]
    expected = RescoreRow.model_validate(active_pin_changes(_LUNA_ARM).get(_LUNA, archived))
    assert row.versions == row.score.versions
    assert row.versions.arris == "0.14.0"
    versions = {"arris_gym", "arris"}
    exclude: dict[str, Any] = {"versions": versions, "score": {"versions": versions}}
    assert _row_json(row.model_dump(mode="json", exclude=exclude)) == _row_json(
        expected.model_dump(mode="json", exclude=exclude)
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
            assert _row_json(gym_by_id[name]) == _row_json(change[run])
        expected = _CONTROL[arm] if run == "before" else evidence
        assert {
            name: _blocker(row)
            for name, row in gym_by_id.items()
            if inputs[name][2]["outcome"] == "scored" and not paired(row, inputs[name][2])
        } == expected["unpaired_upstream_rows"]

    if rows.keys() == _ROOTS.keys():
        before, after = rows["before"], rows["after"]
        assert before.keys() == after.keys()
        assert {
            name for name, old in before.items() if _row_json(old) != _row_json(after[name])
        } == evidence["changed"].keys()
