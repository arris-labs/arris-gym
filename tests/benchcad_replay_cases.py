"""Read and check the frozen Vision2Code inputs shared by replay fixtures."""

from __future__ import annotations

import hashlib
import json
import tarfile
from pathlib import Path
from typing import Any

import pytest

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
