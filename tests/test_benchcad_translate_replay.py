"""Check the recorded translation replay against the frozen Vision2Code inputs."""

from __future__ import annotations

import gzip
import hashlib
import json
import os
from pathlib import Path
from typing import Any

import pytest

from arris_gym import Sandbox
from arris_gym.rescore import RescoreEntry, RescoreTable, rescore
from arris_gym.sandbox import Dialect
from benchcad._bundle import _json
from benchcad_replay_cases import FIXTURES, frozen_inputs, frozen_path, inputs_hash
from benchcad_replay_cases import pilot as pilot

_RECORD = json.loads((FIXTURES / "translate/replay.json").read_bytes())
_BEFORE = {
    "blocker": "Workplane.translate",
    "program_status": "unsupported_api",
    "score_status": "unsupported_api",
    "stage": "program",
    "paired": False,
    "useful": False,
}
_LIVE_RECTANGLES = {
    "phone_stand_003541_s20260505",
    "phone_stand_004217_s20260505",
    "phone_stand_004478_s20260505",
    "phone_stand_004697_s20260505",
    "phone_stand_005924_s20260505",
    "phone_stand_009177_s20260505",
    "phone_stand_010322_s20260505",
}


def _outcome(gym: dict[str, Any], grade: dict[str, Any]) -> dict[str, Any]:
    score = gym["score"]
    field = score["field"]
    paired = grade["outcome"] == "scored" and score["iou"] is not None and field is not None
    return {
        "blocker": score["message"] if gym["stage"] != "none" else None,
        "program_status": gym["program_status"],
        "score_status": score["status"],
        "stage": gym["stage"],
        "paired": paired,
        "useful": paired and grade["iou"] > 0 and field["voxel_iou_64"] > 0,
    }


def _raw_rows(payload: bytes) -> tuple[str, dict[str, dict[str, Any]]]:
    table = RescoreTable.from_json(payload.decode())
    return table.digest, {row.name: row.model_dump(mode="json") for row in table.rows}


def _check_replay(
    directory: Path, evidence: dict[str, Any], run: str, inputs: dict[str, list[Any]]
) -> dict[str, dict[str, Any]]:
    comparison = json.loads((directory / "comparison.json").read_bytes())
    comparison_digest = comparison.pop("digest")
    assert hashlib.sha256(_json(comparison).encode()).hexdigest() == comparison_digest
    digest, gym_rows = _raw_rows((directory / "rescore.json").read_bytes())
    aggregates = comparison["aggregates"]
    comparison_rows = comparison["rows"]
    for row in comparison_rows:
        task = row["task"]
        gym = gym_rows[task["record_id"]]
        assert row["gym"]["program_status"] == gym["program_status"]
        assert row["gym"]["stage"] == gym["stage"]
        assert row["gym"]["score"]["status"] == gym["score"]["status"]
    outputs = {
        row["task"]["record_id"]: [row["task"], row["prediction"], row["upstream"]]
        for row in comparison_rows
    }
    assert len(comparison_rows) == len(outputs) == aggregates["records"] == evidence["records"]
    assert outputs == inputs
    assert gym_rows.keys() == inputs.keys()
    outcomes = {
        record_id: _outcome(row, inputs[record_id][2]) for record_id, row in gym_rows.items()
    }
    assert aggregates["upstream_timeouts"] == evidence["upstream_timeouts"]
    assert aggregates["paired_scored"]["records"] == sum(row["paired"] for row in outcomes.values())
    assert evidence[run] == {
        "comparison_digest": comparison_digest,
        "gym_digest": digest,
        "gym_timeouts": aggregates["gym_timeouts"],
        "paired": sum(row["paired"] for row in outcomes.values()),
        "useful": sum(row["useful"] for row in outcomes.values()),
    }
    assert comparison["gym_digest"] == digest
    return outcomes


def test_translate_replay_accounts_for_all_arms() -> None:
    assert len(_RECORD) == 11
    assert sum(arm["records"] for arm in _RECORD.values()) == 720
    assert len(_RECORD["pilot"]["changed"]) == 3
    assert sum(len(arm["changed"]) for arm in _RECORD.values()) == 90


@pytest.mark.parametrize("arm", _RECORD)
def test_translate_replay_retains_frozen_records(arm: str, pilot: dict[str, bytes]) -> None:
    evidence = _RECORD[arm]
    frozen = frozen_path(arm)
    inputs, predictions = frozen_inputs(arm, pilot)
    assert len(inputs) == evidence["records"]
    assert inputs_hash(inputs) == evidence["inputs_sha256"]

    changed = evidence["changed"]
    assert changed.keys() <= inputs.keys()
    for metric in ("paired", "useful"):
        before = evidence["before"][metric]
        assert evidence["after"][metric] == before + sum(row[metric] for row in changed.values())
    assert evidence["after"]["gym_timeouts"] == evidence["before"]["gym_timeouts"] == []
    for new in changed.values():
        if new["blocker"] is None:
            assert new["program_status"] == new["score_status"] == "ok"
            assert new["stage"] == "none"
            assert new["paired"]
        else:
            assert new["program_status"] == new["score_status"] == "unsupported_api"
            assert new["stage"] == "program"
            assert not new["paired"]
            assert not new["useful"]

    if frozen is not None:
        digest, old_rows = _raw_rows(gzip.decompress((frozen / "rescore.json.gz").read_bytes()))
        assert digest == evidence["before"]["gym_digest"]
        assert old_rows.keys() == inputs.keys()
        old = {
            record_id: _outcome(row, inputs[record_id][2]) for record_id, row in old_rows.items()
        }
        assert {record_id for record_id, row in old.items() if row == _BEFORE} == changed.keys()
        for metric in ("paired", "useful"):
            assert evidence["before"][metric] == sum(row[metric] for row in old.values())

    if replay := os.environ.get("BENCHCAD_TRANSLATE_REPLAY"):
        after = _check_replay(Path(replay) / arm, evidence, "after", inputs)
        assert {record_id: after[record_id] for record_id in changed} == changed
    if control := os.environ.get("BENCHCAD_TRANSLATE_BEFORE"):
        before = _check_replay(Path(control) / arm, evidence, "before", inputs)
        assert {record_id for record_id, row in before.items() if row == _BEFORE} == changed.keys()

    # The current outcomes of the historical val blockers are checked in test_cq_val.
    blocked = {
        record_id: row
        for record_id, row in changed.items()
        if row["blocker"] not in (None, "Workplane.val")
    }
    if blocked:
        with Sandbox() as sandbox:
            for record_id, expected in blocked.items():
                result = sandbox.run(predictions[record_id]["program"], dialect="cq")
                status = expected["program_status"]
                message = expected["blocker"]
                if message == "Workplane.translate(list)":
                    # The amendments to ADR-0037 also admit lists and pending rectangles.
                    if (
                        record_id
                        in {
                            "phone_stand_007788_s20260505",
                            "venturi_tube_006562_s20260505",
                        }
                        | _LIVE_RECTANGLES
                    ):
                        status, message = "ok", ""
                    elif record_id == "phone_stand_000985_s20260505":
                        message = "Workplane.round"
                    elif record_id == "venturi_tube_002456_s20260505":
                        message = "Workplane.rotate(call, num)"
                    else:
                        message = "Workplane.translate on a stack without a solid"
                elif record_id == "phone_stand_007980_s20260505":
                    # The frozen row predates the Vector amendment to ADR-0037.
                    assert message == "Workplane.translate(call)"
                    status, message = "ok", ""
                elif record_id == "venturi_tube_009069_s20260505":
                    # The frozen row predates ADR-0039. The live subset scores the venturi.
                    assert message == "cq.Solid"
                    status, message = "ok", ""
                assert result.status.value == status
                assert result.message == message


def test_translate_replay_pilot_outcomes(pilot: dict[str, bytes]) -> None:
    inputs, predictions = frozen_inputs("pilot", pilot)
    changed = _RECORD["pilot"]["changed"]
    paired = sorted(record_id for record_id, row in changed.items() if row["paired"])
    assert paired == [
        "lobed_knob_001614_s20260505",
        "lobed_knob_008661_s20260505",
    ]
    assert changed["lobed_knob_007531_s20260505"]["blocker"] == "Workplane.solid"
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
            for record_id in paired
        ],
        workers=2,
        score_timeout=60,
    )
    for row in table.rows:
        assert _outcome(row.model_dump(mode="json"), inputs[row.name][2]) == changed[row.name]
