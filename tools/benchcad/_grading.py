"""Bind upstream grades to the frozen Vision2Code prediction and target bytes."""

from __future__ import annotations

import shutil
import tempfile
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from benchcad._bundle import (
    UpstreamGrade,
    _by_id,
    _Frozen,
    _Grade,
    _load,
    _Manifest,
    _Prediction,
    _sha,
    _Sha256,
)
from benchcad._responses import _MODELS

_Grader = Callable[[bytes, bytes | None], UpstreamGrade]


class _ArmSummary(_Frozen):
    attempted: int
    records: int
    predictions_sha256: _Sha256
    responses_sha256: _Sha256


class _CaptureSummary(_Frozen):
    manifest_sha256: _Sha256
    prompt_sha256: _Sha256
    reservations_sha256: _Sha256
    budget_usd: str
    prior_reserved_usd: str
    total_reserved_usd: str
    arms: dict[str, _ArmSummary]
    rates_sha256: _Sha256 | None = None
    probes_sha256: dict[str, _Sha256] | None = None
    budget_stop: str | None = None


def _stage_api_arms(
    out: Path,
    bundle: Path,
    frozen: Path,
    *,
    grade: _Grader | None = None,
    workers: int = 1,
    models: tuple[str, ...] = _MODELS,
) -> None:
    """Validate all captured inputs before grading or attaching the frozen grade rows."""
    if workers < 1:
        raise ValueError("workers must be positive")
    manifest_bytes = (bundle / "manifest.json").read_bytes()
    manifest = _Manifest.model_validate_json(manifest_bytes)
    capture = _CaptureSummary.model_validate_json((frozen / "capture.json").read_bytes())
    if manifest_bytes != (frozen / "manifest.json").read_bytes() or capture.manifest_sha256 != _sha(
        manifest_bytes
    ):
        raise ValueError("matched manifest differs from the frozen capture")
    if capture.arms.keys() != set(models):
        raise ValueError("matched capture model IDs differ from the planned API arms")

    tasks = _by_id(manifest.tasks, "manifest")
    targets = {}
    for record_id, task in tasks.items():
        target = (bundle / "targets" / f"{record_id}.step").read_bytes()
        if _sha(target) != task.target_sha256:
            raise ValueError(f"target file hash differs at {record_id}")
        targets[record_id] = target
    predictions: dict[str, tuple[bytes, list[_Prediction]]] = {}
    for model in models:
        summary = capture.arms[model]
        raw = (frozen / model / "predictions.jsonl").read_bytes()
        if _sha(raw) != summary.predictions_sha256:
            raise ValueError(f"frozen prediction file hash differs for {model}")
        rows = [_Prediction.model_validate_json(line) for line in raw.splitlines()]
        if [row.record_id for row in rows] != list(tasks) or len(rows) != summary.records:
            raise ValueError(f"frozen prediction IDs differ from manifest for {model}")
        for row in rows:
            task = tasks[row.record_id]
            if (row.model, row.render_sha256, row.prompt_sha256) != (
                model,
                task.render_sha256,
                capture.prompt_sha256,
            ):
                raise ValueError(f"frozen prediction metadata differs at {model}/{row.record_id}")
        predictions[model] = raw, rows

    def grade_row(row: _Prediction) -> _Grade:
        assert grade is not None
        program = None if row.program is None else row.program.encode("utf-8")
        return _Grade(
            record_id=row.record_id,
            program_sha256=row.program_sha256,
            target_sha256=tasks[row.record_id].target_sha256,
            grade=grade(targets[row.record_id], program),
        )

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for model, (raw, rows) in predictions.items():
            arm = out / model
            (arm / "targets").mkdir(parents=True)
            (arm / "manifest.json").write_bytes(manifest_bytes)
            (arm / "predictions.jsonl").write_bytes(raw)
            for record_id, target in targets.items():
                (arm / "targets" / f"{record_id}.step").write_bytes(target)
            grades = arm / "upstream.jsonl"
            if grade is None:
                shutil.copyfile(frozen / model / grades.name, grades)
            else:
                with grades.open("w", encoding="utf-8") as stream:
                    for graded in pool.map(grade_row, rows):
                        stream.write(graded.model_dump_json() + "\n")
            _load(arm)


def _grade_matched(
    bundle: Path,
    out: Path,
    frozen: Path,
    *,
    grade: _Grader,
    workers: int,
    models: tuple[str, ...] = _MODELS,
    controls: tuple[str, ...] = ("qwen", "bonsai"),
) -> None:
    """Grade the cohort's frozen API captures and retain its controls' historical grades."""
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as temporary:
        staging = Path(temporary) / "graded"
        staging.mkdir()
        manifest_bytes = (bundle / "manifest.json").read_bytes()
        for model in controls:
            arm = staging / model
            shutil.copytree(bundle / model, arm)
            if (arm / "manifest.json").read_bytes() != manifest_bytes:
                raise ValueError(f"local control manifest differs for {model}")
            _load(arm)
        _stage_api_arms(staging, bundle, frozen, grade=grade, workers=workers, models=models)
        out.mkdir(exist_ok=False)
        staging.replace(out)
