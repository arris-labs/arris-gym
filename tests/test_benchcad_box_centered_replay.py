"""Verify the box-centering replay against frozen inputs and optional full artifacts."""

from __future__ import annotations

import json
import math
import os
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

import fixture_cases
from arris_gym import Status, run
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

_RECORD = json.loads((FIXTURES / "box-centered/replay.json").read_bytes())
_TRANSLATE = json.loads((FIXTURES / "translate/replay.json").read_bytes())
_BOX_BLOCKER = "Workplane.box(num, num, num; centered=tuple)"
_VAL = "Workplane.val"
_PLANE = "cq.Plane"


def _changed_row(gym: dict[str, Any], grade: dict[str, Any]) -> dict[str, Any]:
    score = gym["score"]
    return {
        "program_sha256": gym["program_sha256"],
        "upstream_voxel_iou": grade["iou"],
        "stage": gym["stage"],
        "program_status": gym["program_status"],
        "program_refusal": gym["program_refusal"],
        "score": {key: value for key, value in score.items() if key != "versions"},
        "paired": paired(gym, grade),
        "useful": useful(gym, grade),
    }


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
        old_rows = artifact_rows(Path(control) / arm, evidence["before"], inputs)
        assert {
            name for name, row in old_rows.items() if row["score"]["message"] == _BOX_BLOCKER
        } == changed.keys()
        for name in changed:
            row = old_rows[name]
            assert row["stage"] == "program"
            assert row["program_status"] == row["score"]["status"] == "unsupported_api"
            assert row["score"]["reward"] == -1.0
    if replay := os.environ.get("BENCHCAD_BOX_CENTERED_REPLAY"):
        new_rows = artifact_rows(Path(replay) / arm, evidence["after"], inputs)
        assert {name: _changed_row(new_rows[name], inputs[name][2]) for name in changed} == changed
        assert unpaired_blockers(new_rows, inputs) == evidence["unpaired_upstream_blockers"]
    if old_rows is not None and new_rows is not None:
        assert {name for name in inputs if old_rows[name] != new_rows[name]} == changed.keys()


@pytest.mark.parametrize(
    "arm",
    [
        arm
        for arm, evidence in _RECORD.items()
        if any(row["score"]["message"] != _VAL for row in evidence["changed"].values())
    ],
)
def test_box_centering_scores_each_changed_program_offline(
    arm: str, pilot: dict[str, bytes]
) -> None:
    # The current outcomes of the historical val blockers are checked in test_cq_val.
    changed = {
        name: row
        for name, row in _RECORD[arm]["changed"].items()
        if row["score"]["message"] != _VAL
    }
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
    actual = {
        row.name: _changed_row(row.model_dump(mode="json"), inputs[row.name][2])
        for row in table.rows
    }
    assert actual.keys() == changed.keys()
    active = active_pin_changes(arm)
    for name, old in changed.items():
        message = old["score"]["message"]
        if message == _PLANE:
            # Keep the box-centering result from before ADR-0044.
            assert (arm, name) in (
                ("expansion/gpt-6.1-terra", "phone_stand_002633_s20260505"),
                ("expansion/gpt-6.1-terra", "phone_stand_004002_s20260505"),
            )
        elif message == "Workplane.rotate":
            # The frozen row records the box-centering result before ADR-0043.
            assert name == "phone_stand_004478_s20260505"
            _check_rotated_phone_stand(predictions[name]["program"])
        else:
            expected = _changed_row(active[name], inputs[name][2]) if name in active else old
            assert actual[name] == expected
            continue
        row = actual[name]
        assert row["program_sha256"] == old["program_sha256"]
        assert row["program_status"] == row["score"]["status"] == "ok"
        assert row["paired"]
        assert row["useful"]


def _check_rotated_phone_stand(program: str) -> None:
    result = run(program, dialect="cq", timeout=fixture_cases.FIXTURE_DEADLINE)
    assert result.status is Status.OK, result.message
    assert result.measures is not None
    assert (result.measures.solids, result.measures.genus) == (1, 1)

    # Each pair of adjacent vanes overlaps on a square. Each outer flange
    # sits on top of a vane, clear of the other three flanges.
    length, root, width, thickness, height = 1.0, 0.05, 0.52, 0.025, 0.62
    overlap = width / 2 - root
    base_area = 4 * ((length - root) * width - overlap * overlap)
    base_perimeter = 4 * (2 * (length - root + width) - 4 * overlap)
    flange_volume = 4 * thickness * width * height
    volume = base_area * thickness + flange_volume
    surface_area = 2 * base_area + base_perimeter * thickness + 8 * (width + thickness) * height
    centroid_z = flange_volume * (thickness + height) / (2 * volume)
    reach = (length + width / 2) / math.sqrt(2)
    assert fixture_cases.close(result.measures.volume, volume)
    assert fixture_cases.close(result.measures.area, surface_area)
    assert result.measures.centroid == pytest.approx((0, 0, centroid_z))
    for got, want in zip(
        (*result.measures.bounds[0], *result.measures.bounds[1]),
        (-reach, -reach, -thickness / 2, reach, reach, thickness / 2 + height),
        strict=True,
    ):
        assert fixture_cases.close(got, want), (got, want)
