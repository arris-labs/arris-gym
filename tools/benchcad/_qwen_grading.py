"""Validate Qwen captures and bind compile outcomes and upstream grades (ADR-0036)."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import AbstractContextManager
from dataclasses import dataclass
from itertools import cycle
from pathlib import Path
from typing import Literal

from arris_gym.sandbox._target import step_sha256
from benchcad._bundle import (
    _by_id,
    _Frozen,
    _Grade,
    _json,
    _load,
    _Manifest,
    _Prediction,
    _read_rows,
    _Record,
    _sha,
    _Sha256,
    _Task,
)
from benchcad._grading import _Grader
from benchcad._qwen_capture import _QwenCapture, _QwenTelemetry
from benchcad._qwen_inputs import _qwen_manifest

_Compile = Literal["ok", "syntax", "timeout", "crash"]
_Parse = Literal["missing", "blank", _Compile]
_GradeWorker = tuple[_Grader, Callable[[bytes], _Compile]]


class _ParseRow(_Record):
    program_sha256: _Sha256 | None
    outcome: _Parse


class _GradeSummary(_Frozen):
    version: Literal[1]
    capture_sha256: _Sha256
    upstream_sha256: _Sha256
    parse_sha256: _Sha256


@dataclass(frozen=True)
class _Captured:
    manifest: _Manifest
    summary: _QwenCapture
    summary_sha256: str
    predictions: dict[str, _Prediction]
    telemetry: dict[str, _QwenTelemetry]
    prediction_bytes: bytes


def _read_capture(capture: Path, manifest_bytes: bytes) -> _Captured:
    cohort, manifest = _qwen_manifest(manifest_bytes)
    tasks = _by_id(manifest.tasks, "manifest")
    if (capture / "manifest.json").read_bytes() != manifest_bytes:
        raise ValueError("Qwen captured manifest differs from the prepared inputs")
    summary_bytes = (capture / "capture.json").read_bytes()
    summary = _QwenCapture.model_validate_json(summary_bytes)
    if summary.cohort != cohort or not summary.complete or summary.attempted != len(tasks):
        raise ValueError("Qwen capture must be complete for the prepared cohort")
    prediction_bytes = (capture / "predictions.jsonl").read_bytes()
    telemetry_bytes = (capture / "telemetry.jsonl").read_bytes()
    if (summary.predictions_sha256, summary.telemetry_sha256) != (
        _sha(prediction_bytes),
        _sha(telemetry_bytes),
    ):
        raise ValueError("Qwen capture row file hash differs")
    predictions = _by_id(
        [_Prediction.model_validate_json(line) for line in prediction_bytes.splitlines()],
        "prediction",
    )
    telemetry = _by_id(
        [_QwenTelemetry.model_validate_json(line) for line in telemetry_bytes.splitlines()],
        "telemetry",
    )
    if list(predictions) != sorted(tasks) or list(telemetry) != sorted(tasks):
        raise ValueError("Qwen prediction or telemetry IDs differ from the manifest")
    for record_id, row in predictions.items():
        if (
            row.model,
            row.model_revision,
            row.licence,
            _json(row.decoding),
            row.prompt_sha256,
            row.render_sha256,
        ) != (
            summary.model,
            summary.model_revision,
            summary.licence,
            _json(summary.decoding),
            summary.prompt_sha256,
            tasks[record_id].render_sha256,
        ):
            raise ValueError(f"Qwen prediction metadata differs at {record_id}")
    return _Captured(
        manifest, summary, _sha(summary_bytes), predictions, telemetry, prediction_bytes
    )


def _read_targets(bundle: Path, tasks: dict[str, _Task]) -> dict[str, bytes]:
    targets = {}
    for record_id, task in tasks.items():
        data = (bundle / "targets" / f"{record_id}.step").read_bytes()
        if (
            _sha(data) != task.target_sha256
            or step_sha256(data.decode("utf-8")) != task.step_sha256
        ):
            raise ValueError(f"Qwen target file hash differs at {record_id}")
        targets[record_id] = data
    return targets


def _parse_without_program(row: _Prediction) -> Literal["missing", "blank"] | None:
    match row._outcome():
        case "generation_failed" | "extraction_failed" | "missing":
            return "missing"
        case "blank":
            return "blank"
        case "program":
            return None


def _read_parse(path: Path, predictions: dict[str, _Prediction]) -> dict[str, _ParseRow]:
    rows = _by_id(_read_rows(path, _ParseRow), "parse")
    if list(rows) != list(predictions):
        raise ValueError("Qwen parse IDs differ from the selected predictions")
    for record_id, row in rows.items():
        prediction = predictions[record_id]
        expected = _parse_without_program(prediction)
        if row.program_sha256 != prediction.program_sha256 or (
            row.outcome != expected if expected is not None else row.outcome in ("missing", "blank")
        ):
            raise ValueError(f"Qwen parse differs from the prediction at {record_id}")
    return rows


def _grade_rows(
    staging: Path,
    predictions: dict[str, _Prediction],
    targets: dict[str, bytes],
    worker: _GradeWorker,
    workers: int,
) -> None:
    grade, check = worker
    # The isolated upstream processes use the worker thread's first CPU.
    # Honor the caller's CPU mask and give concurrent jobs distinct CPUs when available.
    cpus = cycle(sorted(os.sched_getaffinity(0)))

    def pin_worker() -> None:
        os.sched_setaffinity(0, {next(cpus)})

    def run(row: _Prediction) -> tuple[_Grade, _ParseRow]:
        target = targets[row.record_id]
        program = None if row.program is None else row.program.encode("utf-8")
        outcome: _Parse | None = _parse_without_program(row)
        if outcome is None:
            assert program is not None
            outcome = check(program)
        return (
            _Grade(
                record_id=row.record_id,
                target_sha256=_sha(target),
                program_sha256=row.program_sha256,
                grade=grade(target, program),
            ),
            _ParseRow(record_id=row.record_id, program_sha256=row.program_sha256, outcome=outcome),
        )

    with (
        ThreadPoolExecutor(max_workers=workers, initializer=pin_worker) as pool,
        (staging / "upstream.jsonl").open("x", encoding="utf-8") as grades,
        (staging / "parse.jsonl").open("x", encoding="utf-8") as parses,
    ):
        for upstream, parsed in pool.map(run, predictions.values()):
            grades.write(upstream.model_dump_json() + "\n")
            parses.write(parsed.model_dump_json() + "\n")


def _grade_summary(capture: _Captured, staging: Path) -> _GradeSummary:
    return _GradeSummary(
        version=1,
        capture_sha256=capture.summary_sha256,
        upstream_sha256=_sha((staging / "upstream.jsonl").read_bytes()),
        parse_sha256=_sha((staging / "parse.jsonl").read_bytes()),
    )


def _selected_inputs(capture: _Captured, task: _Task) -> tuple[bytes, bytes]:
    manifest = capture.manifest.model_copy(update={"tasks": (task,)})
    prediction = capture.predictions[task.record_id]
    return (manifest.model_dump_json() + "\n").encode("utf-8"), (
        prediction.model_dump_json() + "\n"
    ).encode("utf-8")


def _grade_qwen(
    bundle: Path,
    capture: Path,
    out: Path,
    *,
    worker: AbstractContextManager[_GradeWorker] | None = None,
    frozen: Path | None = None,
    record_id: str | None = None,
    workers: int = 1,
) -> None:
    """Build a replay bundle from complete inputs, running or restoring isolated grades."""
    if workers < 1:
        raise ValueError("workers must be positive")
    if (worker is None) == (frozen is None):
        raise ValueError("Qwen grading requires either an upstream worker or frozen grades")
    if out.exists():
        raise FileExistsError(out)
    manifest_bytes = (bundle / "manifest.json").read_bytes()
    captured = _read_capture(capture, manifest_bytes)
    tasks = _by_id(captured.manifest.tasks, "manifest")
    targets = _read_targets(bundle, tasks)
    predictions = captured.predictions
    prediction_bytes = captured.prediction_bytes
    if record_id is not None and record_id not in tasks:
        raise ValueError(f"unknown manifest ID {record_id}")
    if record_id is not None and frozen is None:
        targets = {record_id: targets[record_id]}
        predictions = {record_id: predictions[record_id]}

    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as temporary:
        staging = Path(temporary) / "grade"
        (staging / "targets").mkdir(parents=True)
        for name, data in targets.items():
            (staging / "targets" / f"{name}.step").write_bytes(data)
        if record_id is not None and frozen is None:
            manifest_bytes, prediction_bytes = _selected_inputs(captured, tasks[record_id])
        (staging / "manifest.json").write_bytes(manifest_bytes)
        (staging / "predictions.jsonl").write_bytes(prediction_bytes)
        if frozen is not None:
            for name in ("upstream.jsonl", "parse.jsonl"):
                (staging / name).write_bytes((frozen / name).read_bytes())
            expected = _GradeSummary.model_validate_json((frozen / "grade.json").read_bytes())
            if _grade_summary(captured, staging) != expected:
                raise ValueError("Qwen frozen grade hashes differ from their capture or rows")
        else:
            assert worker is not None
            with worker as opened:
                _grade_rows(staging, predictions, targets, opened, workers)
        parses = _read_parse(staging / "parse.jsonl", predictions)
        _load(staging)
        if record_id is not None and frozen is not None:
            manifest_bytes, prediction_bytes = _selected_inputs(captured, tasks[record_id])
            (staging / "manifest.json").write_bytes(manifest_bytes)
            (staging / "predictions.jsonl").write_bytes(prediction_bytes)
            for name in tasks:
                if name != record_id:
                    (staging / "targets" / f"{name}.step").unlink()
            upstream_path = staging / "upstream.jsonl"
            upstream = _by_id(_read_rows(upstream_path, _Grade), "upstream")
            upstream_path.write_text(upstream[record_id].model_dump_json() + "\n", encoding="utf-8")
            (staging / "parse.jsonl").write_text(
                parses[record_id].model_dump_json() + "\n", encoding="utf-8"
            )
        (staging / "grade.json").write_text(
            _grade_summary(captured, staging).model_dump_json() + "\n", encoding="utf-8"
        )
        out.mkdir(exist_ok=False)
        staging.replace(out)
