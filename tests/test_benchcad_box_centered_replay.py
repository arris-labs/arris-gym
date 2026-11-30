"""Verify the box-centering replay against frozen inputs and optional full artifacts."""

from __future__ import annotations

import hashlib
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from arris_gym.rescore import RescoreEntry, RescoreTable, rescore
from arris_gym.sandbox import Dialect
from benchcad._bundle import _json
from benchcad_replay_cases import FIXTURES, frozen_inputs, inputs_hash
from benchcad_replay_cases import pilot as pilot

_RECORD = json.loads((FIXTURES / "box-centered/replay.json").read_bytes())
_TRANSLATE = json.loads((FIXTURES / "translate/replay.json").read_bytes())
_BOX_BLOCKER = "Workplane.box(num, num, num; centered=tuple)"


def _paired(gym: dict[str, Any], grade: dict[str, Any]) -> bool:
    score = gym["score"]
    return grade["outcome"] == "scored" and score["iou"] is not None and score["field"] is not None


def _useful(gym: dict[str, Any], grade: dict[str, Any]) -> bool:
    return _paired(gym, grade) and grade["iou"] > 0 and gym["score"]["field"]["voxel_iou_64"] > 0


def _changed_row(gym: dict[str, Any], grade: dict[str, Any]) -> dict[str, Any]:
    score = gym["score"]
    return {
        "program_sha256": gym["program_sha256"],
        "upstream_voxel_iou": grade["iou"],
        "stage": gym["stage"],
        "program_status": gym["program_status"],
        "program_refusal": gym["program_refusal"],
        "score": {key: value for key, value in score.items() if key != "versions"},
        "paired": _paired(gym, grade),
        "useful": _useful(gym, grade),
    }


def _artifact_rows(
    directory: Path, expected: dict[str, Any], inputs: dict[str, list[Any]]
) -> dict[str, dict[str, Any]]:
    comparison = json.loads((directory / "comparison.json").read_bytes())
    digest = comparison.pop("digest")
    assert hashlib.sha256(_json(comparison).encode()).hexdigest() == digest
    table = RescoreTable.from_json((directory / "rescore.json").read_text())
    assert table.digest == comparison["gym_digest"]
    rows = {row.name: row.model_dump(mode="json") for row in table.rows}
    assert rows.keys() == inputs.keys()
    assert len(comparison["rows"]) == table.programs == len(inputs)
    comparison_inputs = {}
    for row in comparison["rows"]:
        record_id = row["task"]["record_id"]
        task, prediction, grade = row["task"], row["prediction"], row["upstream"]
        comparison_inputs[record_id] = [task, prediction, grade]
        gym = rows[record_id]
        # Missing predictions are executed as empty programs by the replay tool.
        program_hash = prediction["program_sha256"] if prediction else None
        assert gym["program_sha256"] == (program_hash or hashlib.sha256(b"").hexdigest())
        assert gym["step_sha256"] == task["step_sha256"]
        score = {key: value for key, value in gym["score"].items() if key != "message"}
        refusal = gym["program_refusal"]
        if refusal is not None:
            refusal = {key: value for key, value in refusal.items() if key != "message"}
        assert row["gym"] == {**gym, "score": score, "program_refusal": refusal}
    assert comparison_inputs == inputs
    paired = sum(_paired(gym, inputs[name][2]) for name, gym in rows.items())
    useful = sum(_useful(gym, inputs[name][2]) for name, gym in rows.items())
    timeout_rows = [timeout.model_dump(mode="json") for timeout in table.timed_out]
    aggregates = comparison["aggregates"]
    assert aggregates["paired_scored"]["records"] == paired
    assert aggregates["gym_timeouts"] == timeout_rows
    assert aggregates["gym_mean_reward_all"] == table.mean_reward
    assert expected == {
        "comparison_digest": digest,
        "gym_digest": table.digest,
        "gym_timeouts": timeout_rows,
        "mean_reward_all": table.mean_reward,
        "paired": paired,
        "useful": useful,
    }
    return rows


def _unpaired_blockers(
    rows: dict[str, dict[str, Any]], inputs: dict[str, list[Any]]
) -> Counter[str]:
    return Counter(
        gym["score"]["message"]
        for record_id, gym in rows.items()
        if inputs[record_id][2]["outcome"] == "scored" and not _paired(gym, inputs[record_id][2])
    )


def test_box_centering_accounts_for_every_arm_record() -> None:
    assert _RECORD.keys() == _TRANSLATE.keys()
    assert len(_RECORD) == 11
    assert sum(arm["records"] for arm in _RECORD.values()) == 720
    assert sum(arm["upstream_scored"] for arm in _RECORD.values()) == 310
    assert sum(len(arm["changed"]) for arm in _RECORD.values()) == 32
    assert len({record_id for arm in _RECORD.values() for record_id in arm["changed"]}) == 22
    assert [sum(arm[run]["paired"] for arm in _RECORD.values()) for run in ("before", "after")] == [
        196,
        221,
    ]
    assert [sum(arm[run]["useful"] for arm in _RECORD.values()) for run in ("before", "after")] == [
        180,
        205,
    ]
    changed = Counter(
        row["program_status"] for arm in _RECORD.values() for row in arm["changed"].values()
    )
    assert changed == {"ok": 25, "unsupported_api": 5, "arris_refusal": 2}


@pytest.mark.parametrize("arm", _RECORD)
def test_box_centering_replays_the_frozen_inputs(arm: str, pilot: dict[str, bytes]) -> None:
    evidence = _RECORD[arm]
    inputs, predictions = frozen_inputs(arm, pilot)
    assert len(inputs) == evidence["records"] == _TRANSLATE[arm]["records"]
    assert inputs_hash(inputs) == evidence["inputs_sha256"] == _TRANSLATE[arm]["inputs_sha256"]
    assert evidence["upstream_scored"] == sum(
        row[2]["outcome"] == "scored" for row in inputs.values()
    )
    assert sum(evidence["unpaired_upstream_blockers"].values()) == (
        evidence["upstream_scored"] - evidence["after"]["paired"]
    )
    assert evidence["after"]["gym_timeouts"] == evidence["before"]["gym_timeouts"] == []
    before = dict(evidence["before"])
    del before["mean_reward_all"]
    assert before == _TRANSLATE[arm]["after"]
    changed = evidence["changed"]
    assert changed.keys() <= inputs.keys()
    for metric in ("paired", "useful"):
        assert evidence["after"][metric] == before[metric] + sum(
            row[metric] for row in changed.values()
        )
    for name, row in changed.items():
        assert row["program_sha256"] == predictions[name]["program_sha256"]
        assert inputs[name][2]["outcome"] == "scored"
        assert row["upstream_voxel_iou"] == inputs[name][2]["iou"]

    old_rows = new_rows = None
    if control := os.environ.get("BENCHCAD_BOX_CENTERED_BEFORE"):
        old_rows = _artifact_rows(Path(control) / arm, evidence["before"], inputs)
        assert {
            name for name, row in old_rows.items() if row["score"]["message"] == _BOX_BLOCKER
        } == changed.keys()
        for name in changed:
            row = old_rows[name]
            assert row["stage"] == "program"
            assert row["program_status"] == row["score"]["status"] == "unsupported_api"
            assert row["score"]["reward"] == -1.0
    if replay := os.environ.get("BENCHCAD_BOX_CENTERED_REPLAY"):
        new_rows = _artifact_rows(Path(replay) / arm, evidence["after"], inputs)
        assert {name: _changed_row(new_rows[name], inputs[name][2]) for name in changed} == changed
        assert _unpaired_blockers(new_rows, inputs) == evidence["unpaired_upstream_blockers"]
    if old_rows is not None and new_rows is not None:
        assert {name for name in inputs if old_rows[name] != new_rows[name]} == changed.keys()


@pytest.mark.parametrize("arm", [arm for arm, evidence in _RECORD.items() if evidence["changed"]])
def test_box_centering_scores_each_changed_program_offline(
    arm: str, pilot: dict[str, bytes]
) -> None:
    changed = _RECORD[arm]["changed"]
    inputs, predictions = frozen_inputs(arm, pilot)
    table = rescore(
        [
            RescoreEntry(
                name=record_id,
                source=inputs[record_id][0]["source"],
                licence=inputs[record_id][0]["licence"],
                dialect=Dialect.CQ,
                program=predictions[record_id]["program"],
                step=pilot[f"targets/{record_id}.step"].decode(),
            )
            for record_id in changed
        ],
        workers=4,
        score_timeout=60,
    )
    assert {
        row.name: _changed_row(row.model_dump(mode="json"), inputs[row.name][2])
        for row in table.rows
    } == changed
