"""Read and check the frozen Vision2Code inputs shared by replay fixtures."""

from __future__ import annotations

import hashlib
import json
import tarfile
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from arris_gym.rescore import RescoreTable
from benchcad._bundle import _json

FIXTURES = Path(__file__).parent / "fixtures" / "benchcad-vision2code"


def _by_id(lines: bytes) -> dict[str, dict[str, Any]]:
    rows = [json.loads(line) for line in lines.splitlines()]
    by_id = {row["record_id"]: row for row in rows}
    assert len(by_id) == len(rows)
    return by_id


@pytest.fixture(scope="module")
def pilot() -> dict[str, bytes]:
    """Read the targets and input manifests from the frozen pilot archive."""
    files = {}
    with tarfile.open(FIXTURES / "baseline/bundle.tar.gz", "r:gz") as bundle:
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
        path = FIXTURES / "qwen-prompt/probe" / arm.removeprefix("qwen-")
        return path, path / "manifest.json"
    cohort, _ = arm.split("/")
    return FIXTURES / arm, FIXTURES / cohort / "manifest.json"


def inputs_hash(rows: dict[str, list[Any]]) -> str:
    """Hash the canonical task, prediction and grade records by official ID."""
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def frozen_inputs(
    arm: str, pilot: dict[str, bytes]
) -> tuple[dict[str, list[Any]], dict[str, dict[str, Any]]]:
    """Read the canonical input rows and the full predictions for an arm."""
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
    assert len(tasks["tasks"]) == len(inputs)
    if arm != "matched/qwen":
        assert inputs.keys() == grades.keys() == predictions.keys()
    return inputs, predictions


def frozen_path(arm: str) -> Path | None:
    """Find the per-arm frozen records, apart from the pilot archive."""
    return None if arm == "pilot" else _frozen(arm)[0]


def paired(gym: dict[str, Any], grade: dict[str, Any]) -> bool:
    """Require the upstream and Gym geometry scores for one record."""
    score = gym["score"]
    return grade["outcome"] == "scored" and score["iou"] is not None and score["field"] is not None


def useful(gym: dict[str, Any], grade: dict[str, Any]) -> bool:
    """Require positive voxel IoU from both graders on a paired record."""
    return paired(gym, grade) and grade["iou"] > 0 and gym["score"]["field"]["voxel_iou_64"] > 0


def artifact_rows(
    directory: Path, expected: dict[str, Any], inputs: dict[str, list[Any]]
) -> dict[str, dict[str, Any]]:
    """Verify one arm of supplied replay files and return its Gym rows by ID."""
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
    paired_count = sum(paired(gym, inputs[name][2]) for name, gym in rows.items())
    useful_count = sum(useful(gym, inputs[name][2]) for name, gym in rows.items())
    timeout_rows = [timeout.model_dump(mode="json") for timeout in table.timed_out]
    aggregates = comparison["aggregates"]
    assert aggregates["paired_scored"]["records"] == paired_count
    assert aggregates["gym_timeouts"] == timeout_rows
    assert aggregates["gym_mean_reward_all"] == table.mean_reward
    assert expected == {
        "comparison_digest": digest,
        "gym_digest": table.digest,
        "gym_timeouts": timeout_rows,
        "mean_reward_all": table.mean_reward,
        "paired": paired_count,
        "useful": useful_count,
    }
    return rows


def unpaired_blockers(
    rows: dict[str, dict[str, Any]], inputs: dict[str, list[Any]]
) -> Counter[str]:
    """Count score messages for upstream-scored records without a pair."""
    return Counter(
        gym["score"]["message"]
        for record_id, gym in rows.items()
        if inputs[record_id][2]["outcome"] == "scored" and not paired(gym, inputs[record_id][2])
    )


def active_pin_changes(arm: str) -> dict[str, dict[str, Any]]:
    """Read the re-scored rows with payload changes at the active kernel pin."""
    changes = {}
    for pin in ("0.14.0", "0.15.0"):
        record = json.loads((FIXTURES / f"arris-{pin}/replay.json").read_bytes())
        changes.update({name: change["after"] for name, change in record[arm]["changed"].items()})
    return changes
