"""The Qwen grading CLI validates all inputs and binds exact program bytes."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from pathlib import Path
from typing import NoReturn

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from arris_gym.rescore import RescoreTable
from benchcad import vision2code
from benchcad._bundle import UpstreamGrade, _load, _Manifest
from benchcad._qwen import _Generation
from benchcad._qwen_capture import _capture_qwen
from benchcad._qwen_grading import _Compile, _grade_qwen, _GradeWorker
from benchcad._qwen_inputs import _prepare_qwen
from benchcad.vision2code import Upstream

_PROGRAM = "# coding: latin-1\r\n# 😀\r\nresult = '①'\r\n"


@pytest.fixture(scope="module")
def inputs(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    directory = tmp_path_factory.mktemp("qwen-grades")
    bundle, capture = directory / "bundle", directory / "capture"
    _prepare_qwen(bundle, cohort="probe")
    values = iter([_PROGRAM, "", None, *([""] * 27)])

    def generate(*_: object) -> _Generation:
        return _Generation(next(values), None, None)

    _capture_qwen(
        bundle,
        capture,
        arm="default",
        worker=nullcontext((generate, lambda raw: raw.encode("utf-8"))),
    )
    return bundle, capture


def _cli(monkeypatch: pytest.MonkeyPatch, *args: str | Path) -> None:
    monkeypatch.setattr(sys, "argv", ["vision2code", *map(str, args)])
    vision2code._main()


def test_grade_and_replay_cli_select_after_full_validation(
    inputs: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle, capture = inputs
    manifest = _Manifest.model_validate_json((bundle / "manifest.json").read_bytes())
    selected, blank = (task.record_id for task in manifest.tasks[:2])
    seen: list[bytes | None] = []

    def grade(target: bytes, program: bytes | None) -> UpstreamGrade:
        seen.append(program)
        if program is None:
            return UpstreamGrade(outcome="missing", iou=0)
        if not program:
            return UpstreamGrade(outcome="blank", iou=0)
        assert program == _PROGRAM.encode("utf-8")
        assert target == (bundle / "targets" / f"{selected}.step").read_bytes()
        return UpstreamGrade(outcome="export_error", iou=0)

    def check(program: bytes) -> _Compile:
        assert program == _PROGRAM.encode("utf-8")
        return "ok"

    monkeypatch.setattr(
        vision2code, "_open_qwen_grader", lambda checkout: nullcontext((grade, check))
    )
    full, one, rebuilt, diagnostic, replay = [
        tmp_path / name for name in ("full", "one", "rebuilt", "diagnostic", "replay")
    ]
    argv: list[str | Path] = ["grade-qwen", "--bundle", bundle, "--capture", capture, "--out"]
    _cli(monkeypatch, *argv, full, "--upstream", "test-checkout", "--workers", "4")
    assert seen.count(None) == 1
    assert seen.count(b"") == 28
    assert seen.count(_PROGRAM.encode("utf-8")) == 1
    seen.clear()
    _cli(monkeypatch, *argv, one, "--upstream", "test-checkout", "--record-id", selected)
    assert seen == [_PROGRAM.encode("utf-8")]
    _cli(monkeypatch, *argv, rebuilt, "--frozen", full)
    _cli(monkeypatch, *argv, diagnostic, "--frozen", full, "--record-id", selected)
    assert seen == [_PROGRAM.encode("utf-8")]
    for filename in (
        "manifest.json",
        "predictions.jsonl",
        "upstream.jsonl",
        "parse.jsonl",
        "grade.json",
    ):
        assert (rebuilt / filename).read_bytes() == (full / filename).read_bytes()
        assert (diagnostic / filename).read_bytes() == (one / filename).read_bytes()
    assert list(_load(diagnostic)[1]) == [selected]
    assert sorted(p.name for p in (diagnostic / "targets").iterdir()) == [f"{selected}.step"]
    _cli(monkeypatch, "replay", "--bundle", full, "--out", replay, "--record-id", blank)
    assert [
        row.name for row in RescoreTable.from_json((replay / "rescore.json").read_text()).rows
    ] == [blank]
    assert [
        row["task"]["record_id"]
        for row in json.loads((replay / "comparison.json").read_bytes())["rows"]
    ] == [blank]


@pytest.mark.parametrize(
    "name", ["manifest.json", "capture.json", "predictions.jsonl", "telemetry.jsonl", "targets"]
)
def test_grade_validates_unselected_inputs_before_dispatch(
    inputs: tuple[Path, Path], tmp_path: Path, name: str
) -> None:
    bundle, capture = inputs
    capture_copy = tmp_path / "capture"
    shutil.copytree(capture, capture_copy)
    manifest = _Manifest.model_validate_json((bundle / "manifest.json").read_bytes())
    if name == "targets":
        original = bundle
        bundle = tmp_path / "bundle"
        shutil.copytree(original, bundle)
        path = sorted((bundle / "targets").iterdir())[-1]
    else:
        path = capture_copy / name
    if name == "capture.json":
        summary = json.loads(path.read_bytes())
        summary["complete"] = False
        path.write_text(json.dumps(summary), encoding="utf-8")
    else:
        path.write_bytes(path.read_bytes() + b"altered")

    @contextmanager
    def reject() -> Iterator[_GradeWorker]:
        def dispatched(*_: object) -> NoReturn:
            pytest.fail("grading opened a worker before validating the complete capture")

        dispatched()
        yield dispatched, dispatched

    out = tmp_path / "grade"
    with pytest.raises(ValueError, match=r"hash differs|manifest differs|must be complete"):
        _grade_qwen(
            bundle, capture_copy, out, worker=reject(), record_id=manifest.tasks[0].record_id
        )
    assert not out.exists()


@pytest.mark.oracle
@settings(deadline=None, max_examples=35)
@example("# coding: latin-1\r\nπ = '①'\r\n")
@example("raise RuntimeError('compilation must leave this statement unexecuted')")
@example("return 1")
@given(st.text())
def test_isolated_compile_checks_exact_utf8_without_execution(text: str) -> None:
    try:
        compile(text, "program.py", "exec", dont_inherit=True)
    except SyntaxError:
        expected = "syntax"
    else:
        expected = "ok"
    with tempfile.TemporaryDirectory() as sources:
        root = Path(sources)
        (root / "tools").mkdir()
        (root / "tools" / "_taskmods.py").touch()
        assert Upstream(root, 10)._compile(text.encode("utf-8")) == expected
