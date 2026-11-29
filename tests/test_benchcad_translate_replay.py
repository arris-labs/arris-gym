"""Check the recorded translation replay against the frozen Vision2Code inputs."""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import tarfile
from pathlib import Path
from typing import Any

import pytest

from arris_gym import Sandbox
from arris_gym.rescore import RescoreEntry, RescoreTable, rescore
from arris_gym.sandbox import Dialect
from benchcad._bundle import _json

_FIXTURES = Path(__file__).parent / "fixtures" / "benchcad-vision2code"
_RECORD = json.loads((_FIXTURES / "translate/replay.json").read_bytes())
_BEFORE = {
    "blocker": "Workplane.translate",
    "program_status": "unsupported_api",
    "score_status": "unsupported_api",
    "stage": "program",
    "paired": False,
    "useful": False,
}


def _by_id(lines: bytes) -> dict[str, dict[str, Any]]:
    rows = [json.loads(line) for line in lines.splitlines()]
    by_id = {row["record_id"]: row for row in rows}
    assert len(by_id) == len(rows)
    return by_id


@pytest.fixture(scope="module")
def pilot() -> dict[str, bytes]:
    files = {}
    with tarfile.open(_FIXTURES / "baseline/bundle.tar.gz", "r:gz") as bundle:
        for member in bundle:
            if member.name.startswith("targets/") or member.name in (
                "manifest.json",
                "predictions.jsonl",
                "upstream.jsonl",
            ):
                stream = bundle.extractfile(member)
                assert stream is not None
                files[member.name] = stream.read()
    return files


def _frozen(arm: str) -> tuple[Path, Path]:
    if arm.startswith("qwen-"):
        path = _FIXTURES / "qwen-prompt/probe" / arm.removeprefix("qwen-")
        return path, path / "manifest.json"
    cohort, _ = arm.split("/")
    return _FIXTURES / arm, _FIXTURES / cohort / "manifest.json"


def _inputs_hash(rows: dict[str, list[Any]]) -> str:
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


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
    frozen, manifest = _frozen(arm) if arm != "pilot" else (None, None)
    if frozen is None or arm == "matched/qwen":
        predictions = _by_id(pilot["predictions.jsonl"])
        grades = _by_id(pilot["upstream.jsonl"])
    else:
        predictions = _by_id((frozen / "predictions.jsonl").read_bytes())
        grades = _by_id((frozen / "upstream.jsonl").read_bytes())
    tasks = json.loads(pilot["manifest.json"] if manifest is None else manifest.read_bytes())
    inputs = {}
    for task in tasks["tasks"]:
        record_id = task["record_id"]
        prediction = predictions[record_id]
        grade = grades[record_id]
        target = pilot[f"targets/{record_id}.step"]
        assert hashlib.sha256(target).hexdigest() == task["target_sha256"] == grade["target_sha256"]
        program = prediction["program"]
        program_hash = None if program is None else hashlib.sha256(program.encode()).hexdigest()
        assert program_hash == prediction["program_sha256"] == grade["program_sha256"]
        prediction_fields = {
            key: value
            for key, value in prediction.items()
            if key not in ("prompt", "raw_response", "program")
        }
        grade_fields = {key: value for key, value in grade["grade"].items() if key != "message"}
        inputs[record_id] = [task, prediction_fields, grade_fields]
    assert len(tasks["tasks"]) == len(inputs) == evidence["records"]
    if arm != "matched/qwen":
        assert inputs.keys() == grades.keys() == predictions.keys()
    assert _inputs_hash(inputs) == evidence["inputs_sha256"]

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

    blocked = {record_id: row for record_id, row in changed.items() if row["blocker"] is not None}
    if blocked:
        with Sandbox() as sandbox:
            for record_id, expected in blocked.items():
                result = sandbox.run(predictions[record_id]["program"], dialect="cq")
                assert result.status.value == expected["program_status"]
                assert result.message == expected["blocker"]


def test_translate_replay_pilot_outcomes(pilot: dict[str, bytes]) -> None:
    predictions = _by_id(pilot["predictions.jsonl"])
    grades = _by_id(pilot["upstream.jsonl"])
    tasks = {task["record_id"]: task for task in json.loads(pilot["manifest.json"])["tasks"]}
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
                source=tasks[record_id]["source"],
                licence=tasks[record_id]["licence"],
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
        assert _outcome(row.model_dump(mode="json"), grades[row.name]["grade"]) == changed[row.name]
