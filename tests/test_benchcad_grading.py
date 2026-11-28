"""Grade the exact captured bytes and validate every frozen arm before replay."""

from __future__ import annotations

import gzip
import shutil
from collections import Counter
from pathlib import Path

import pytest

from arris_gym.rescore import RescoreTable
from benchcad._bundle import (
    UpstreamGrade,
    _Grade,
    _load,
    _Manifest,
    _Prediction,
    _read_rows,
    _sha,
    _text_sha,
)
from benchcad._grading import _grade_matched
from benchcad._matched import _MATCHED, _prepare_matched
from benchcad._responses import _MODELS


@pytest.fixture(scope="module")
def matched(tmp_path_factory: pytest.TempPathFactory) -> Path:
    bundle = tmp_path_factory.mktemp("benchcad-grading") / "matched"
    _prepare_matched(bundle)
    return bundle


def test_matched_grades_bind_to_the_bytes_supplied_to_the_grader(
    matched: Path, tmp_path: Path
) -> None:
    tasks = _Manifest.model_validate_json((matched / "manifest.json").read_bytes()).tasks
    targets = {
        task.record_id: (matched / "targets" / f"{task.record_id}.step").read_bytes()
        for task in tasks
    }
    seen: list[tuple[bytes, bytes | None]] = []
    expected: list[tuple[bytes, bytes | None]] = []

    def grade(target: bytes, program: bytes | None) -> UpstreamGrade:
        seen.append((target, program))
        return UpstreamGrade(outcome="timeout", iou=0, stage="scoring", message="deadline")

    out = tmp_path / "graded"
    _grade_matched(matched, out, _MATCHED, grade=grade, workers=4)
    assert {path.name for path in out.iterdir()} == {*_MODELS, "qwen", "bonsai"}
    for model in _MODELS:
        rows = _read_rows(_MATCHED / model / "predictions.jsonl", _Prediction)
        expected.extend(
            (targets[row.record_id], None if row.program is None else row.program.encode("utf-8"))
            for row in rows
        )
        _, loaded = _load(out / model)
        grades = _read_rows(out / model / "upstream.jsonl", _Grade)
        assert [row.record_id for row in grades] == [task.record_id for task in tasks]
        for row, grade_row in zip(rows, grades, strict=True):
            assert grade_row.program_sha256 == row.program_sha256
            assert grade_row.target_sha256 == _sha(targets[row.record_id])
            assert loaded[row.record_id].upstream == grade_row.grade
            assert (grade_row.grade.outcome, grade_row.grade.stage, grade_row.grade.message) == (
                "timeout",
                "scoring",
                "deadline",
            )
    assert Counter(seen) == Counter(expected)

    # Reassemble after moving just the completed upstream JSONL into the frozen inputs.
    frozen = tmp_path / "frozen"
    shutil.copytree(_MATCHED, frozen)
    for model in _MODELS:
        shutil.copyfile(out / model / "upstream.jsonl", frozen / model / "upstream.jsonl")
    offline = tmp_path / "offline"
    _prepare_matched(offline, frozen=frozen, include_api_arms=True)
    assert {arm: _load(offline / arm) for arm in (*_MODELS, "qwen", "bonsai")} == {
        arm: _load(out / arm) for arm in (*_MODELS, "qwen", "bonsai")
    }

    grades_path = frozen / _MODELS[-1] / "upstream.jsonl"
    first, tail = grades_path.read_bytes().split(b"\n", 1)
    grade_row = _Grade.model_validate_json(first)
    first = grade_row.model_copy(update={"program_sha256": "0" * 64}).model_dump_json().encode()
    grades_path.write_bytes(first + b"\n" + tail)
    rejected = tmp_path / "rejected"
    with pytest.raises(ValueError, match="upstream program hash differs"):
        _prepare_matched(rejected, frozen=frozen, include_api_arms=True)
    assert not rejected.exists()


@pytest.mark.parametrize("changed", ["target", "prediction"])
def test_matched_rejects_changed_bytes_before_calling_grader(
    matched: Path, tmp_path: Path, changed: str
) -> None:
    bundle, frozen = tmp_path / "bundle", tmp_path / "frozen"
    shutil.copytree(matched, bundle)
    shutil.copytree(_MATCHED, frozen)
    if changed == "target":
        path = max((bundle / "targets").glob("*.step"))
        error = "target file hash differs"
    else:
        path = frozen / _MODELS[-1] / "predictions.jsonl"
        error = "frozen prediction file hash differs"
    path.write_bytes(path.read_bytes() + b" ")

    def grade(target: bytes, program: bytes | None) -> UpstreamGrade:
        pytest.fail("a grade started before checking every capture and target")

    out = tmp_path / "graded"
    with pytest.raises(ValueError, match=error):
        _grade_matched(bundle, out, frozen, grade=grade, workers=4)
    assert not out.exists()


def test_frozen_typed_score_rows_bind_to_every_replay_input(tmp_path: Path) -> None:
    bundle = tmp_path / "offline"
    _prepare_matched(bundle, include_api_arms=True)
    for model in (*_MODELS, "qwen", "bonsai"):
        _, inputs = _load(bundle / model)
        with gzip.open(_MATCHED / model / "rescore.json.gz", "rt", encoding="utf-8") as stream:
            archived = RescoreTable.from_json(stream.read())
        assert [row.name for row in archived.rows] == list(inputs)
        for row in archived.rows:
            data = inputs[row.name]
            assert row.program_sha256 == _text_sha(data._program())
            assert row.step_sha256 == data.task.step_sha256
            assert (row.source, row.licence) == (data.task.source, data.task.licence)
