"""Grade and replay Vision2Code retry histories with frozen targets (ADR-0057)."""

from __future__ import annotations

import tempfile
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import cast

from pydantic import JsonValue

from arris_gym.rescore import RescoreRow, Stage, rescore
from arris_gym.sandbox import Status
from benchcad._bundle import UpstreamGrade, _Input, _json, _Pins, _sha, _text_sha
from benchcad._capture import _LICENCE as _PREDICTION_LICENCE
from benchcad._comparison import _count_text, _grade_pairs, _pair_json
from benchcad._grading import _Grader
from benchcad._matched import _Cohort
from benchcad._replay import _entry, _mean, _term
from benchcad._retry_baseline import _SCORE_TIMEOUT, _WORKERS, _check_replay, _stage_originals
from benchcad._retry_capture import _load_originals
from benchcad._retry_dispatch import _Call, _overage
from benchcad._retry_history import (
    _GRADE_MANIFEST,
    _GRADES,
    _grade_retry,
    _GradeManifest,
    _History,
    _read_history,
    _Retry,
    _RetryGrade,
)
from benchcad._retry_requests import _ATTEMPTS

_TaskKey = tuple[_Cohort, str, str]
_Arms = dict[tuple[_Cohort, str], tuple[_Pins, dict[str, _Input]]]


def _key(call: _Call) -> _TaskKey:
    assert call.cohort != "probe"
    assert call.record_id is not None
    return call.cohort, call.model, call.record_id


def _input(arms: _Arms, call: _Call) -> _Input:
    cohort, model, record_id = _key(call)
    return arms[cohort, model][1][record_id]


def _grade_retries(
    capture: Path, out: Path, *, extract: Callable[[str], bytes], grade: _Grader
) -> None:
    """Independently verify extracted bytes and bind new upstream grades to the capture."""
    if out.exists():
        raise FileExistsError(out)
    with tempfile.TemporaryDirectory() as temporary:
        base = Path(temporary)
        arms = _stage_originals(base)
        history = _read_history(capture, _load_originals(base))
        rows = [
            _grade_retry(retry, _input(arms, retry.call).target, extract, grade)
            for retry in history.retries
            if retry.delivery is not None
        ]
        grades = "".join(row.model_dump_json() + "\n" for row in rows).encode("utf-8")
        manifest = _GradeManifest(
            pins=next(iter(arms.values()))[0],
            capture_sha256=history.hashes,
            upstream_sha256=_sha(grades),
        )
    out.mkdir(parents=True)
    (out / _GRADES).write_bytes(grades)
    (out / _GRADE_MANIFEST).write_text(manifest.model_dump_json() + "\n", encoding="utf-8")


def _load_grades(
    capture: Path, history: _History, arms: _Arms
) -> tuple[dict[_Call, UpstreamGrade], str]:
    grades = (capture / _GRADES).read_bytes()
    manifest_bytes = (capture / _GRADE_MANIFEST).read_bytes()
    manifest = _GradeManifest.model_validate_json(manifest_bytes)
    if (
        manifest.capture_sha256 != history.hashes
        or manifest.upstream_sha256 != _sha(grades)
        or manifest.pins != next(iter(arms.values()))[0]
    ):
        raise ValueError("the upstream grade manifest differs from the frozen capture")
    deliveries = [retry for retry in history.retries if retry.delivery is not None]
    rows = [_RetryGrade.model_validate_json(line) for line in grades.splitlines()]
    result = {}
    for retry, row in zip(deliveries, rows, strict=True):
        if (
            row.call != retry.call
            or row.target_sha256 != _input(arms, retry.call).task.target_sha256
            or row.raw_response_sha256 != _text_sha(retry.raw)
            or row.extracted_program_sha256 != _text_sha(retry.program)
        ):
            raise ValueError("the upstream grade does not identify the delivered retry program")
        program = retry.program
        outcome = row.grade.outcome
        if (outcome == "missing") != (program is None) or (outcome == "blank") != (
            program is not None and not program.strip()
        ):
            raise ValueError("the upstream grade disagrees with the extracted program outcome")
        result[retry.call] = row.grade
    return result, _sha(manifest_bytes)


@dataclass(frozen=True)
class _AttemptRow:
    number: int
    program: str | None
    upstream: UpstreamGrade
    gym: RescoreRow
    failure: str | None = None

    def _json_row(self, key: _TaskKey, data: _Input) -> dict[str, JsonValue]:
        gym = self.gym.model_dump(mode="json")
        # A warden diagnostic can contain durations or host details.
        if self.gym.score.status in (Status.TIMEOUT, Status.CRASH):
            gym["score"].pop("message")
        return {
            "cohort": key[0],
            "original_model": key[1],
            "record_id": key[2],
            "attempt": self.number,
            "family": data.task.family,
            "source": data.task.source,
            "licence": data.task.licence,
            "prediction_licence": _PREDICTION_LICENCE,
            "target_sha256": data.task.target_sha256,
            "prediction_sha256": _text_sha(self.program),
            "prediction_outcome": self.failure or "program",
            "upstream": self.upstream.model_dump(mode="json"),
            "gym": gym,
        }


@dataclass(frozen=True)
class _Trajectory:
    key: _TaskKey
    data: _Input
    attempts: tuple[_AttemptRow, ...]

    def at_budget(self, budget: int) -> _AttemptRow:
        return self.attempts[min(budget, len(self.attempts) - 1)]


def _check_gym_retry(retry: _Retry, gym: RescoreRow) -> None:
    program = retry.program
    if gym.program_sha256 != _text_sha(program if program and program.strip() else ""):
        raise ValueError("the Gym replay program differs from the captured program")
    diagnostic = None if retry.observation is None else retry.observation.diagnostic
    if diagnostic is None:
        return
    refusal = gym.program_refusal
    if (
        gym.program_status != diagnostic.status
        or (None if refusal is None else refusal.kind) != diagnostic.refusal_kind
        or (() if refusal is None else refusal.entities) != diagnostic.entities
        or (gym.stage is Stage.PROGRAM and gym.score.message != diagnostic.message)
    ):
        raise ValueError(f"fresh Gym program diagnostics differ at {retry.call}")


def _score(arms: _Arms, history: _History, grades: dict[_Call, UpstreamGrade]) -> list[_Trajectory]:
    original_rows: dict[_TaskKey, list[_AttemptRow]] = {}
    for (cohort, model), (pins, inputs) in arms.items():
        table = rescore(
            [_entry(data) for data in inputs.values()],
            workers=_WORKERS,
            score_timeout=_SCORE_TIMEOUT,
        )
        _check_replay(f"{cohort}/{model}", pins, inputs, table)
        for gym in table.rows:
            data = inputs[gym.name]
            outcome = data._prediction_outcome()
            original_rows[cohort, model, gym.name] = [
                _AttemptRow(
                    1,
                    None if data.prediction is None else data.prediction.program,
                    data.upstream,
                    gym,
                    None if outcome == "program" else outcome,
                )
            ]

    def entry(retry: _Retry) -> str:
        return retry.call.model_dump_json()

    delivered = [retry for retry in history.retries if retry.delivery is not None]
    if delivered:
        table = rescore(
            [
                _entry(_input(arms, retry.call)).model_copy(
                    update={
                        "name": entry(retry),
                        "program": retry.program if retry.program and retry.program.strip() else "",
                    }
                )
                for retry in delivered
            ],
            workers=_WORKERS,
            score_timeout=_SCORE_TIMEOUT,
        )
        by_name = {gym.name: gym for gym in table.rows}
        for retry in delivered:
            call = retry.call
            gym = by_name[entry(retry)].model_copy(update={"name": call.record_id})
            _check_gym_retry(retry, gym)
            observation = retry.observation
            failure: str | None = (
                "delivery_unobserved" if observation is None else observation.failure
            )
            original_rows[_key(call)].append(
                _AttemptRow(call.attempt, retry.program, grades[call], gym, failure)
            )

    return [
        _Trajectory(key, arms[key[0], key[1]][1][key[2]], tuple(rows))
        for key, rows in original_rows.items()
    ]


def _metrics(rows: Sequence[_AttemptRow]) -> dict[str, JsonValue]:
    return {
        "tasks": len(rows),
        "prediction_outcomes": dict(Counter(row.failure or "program" for row in rows)),
        "upstream_outcomes": dict(Counter(row.upstream.outcome for row in rows)),
        "upstream_mean_voxel_iou_all": _mean([row.upstream.iou for row in rows]),
        "upstream_scored_zero_iou": sum(
            row.upstream.outcome == "scored" and row.upstream.iou == 0 for row in rows
        ),
        "gym_program_statuses": dict(Counter(row.gym.program_status.value for row in rows)),
        "gym_score_statuses": dict(Counter(row.gym.score.status.value for row in rows)),
        "gym_stages": dict(Counter(row.gym.stage.value for row in rows)),
        "gym_mean_reward_all": _mean([row.gym.score.reward for row in rows]),
        "paired": _pair_json(_grade_pairs([(row.upstream, row.gym) for row in rows]), gaps=True),
    }


def _changes(current: JsonValue, baseline: JsonValue) -> JsonValue:
    if isinstance(current, dict) and isinstance(baseline, dict):
        return {
            key: _changes(current.get(key, 0), baseline.get(key, 0))
            for key in sorted(current.keys() | baseline.keys())
        }
    if isinstance(current, (int, float)) and isinstance(baseline, (int, float)):
        return current - baseline
    return None


def _compare(
    trajectories: Sequence[_Trajectory], history: _History, grade_sha: str
) -> tuple[dict[str, JsonValue], str]:
    groups: dict[tuple[str, ...], list[_Trajectory]] = {(): []}
    for path in trajectories:
        arm = path.key[:2]
        family = (path.data.task.family,)
        for group in ((), arm, family, (*arm, *family)):
            groups.setdefault(group, []).append(path)

    tables: list[JsonValue] = []
    markdown = [
        "# BenchCAD Vision2Code retries",
        "",
        "Every budget retains all original tasks. A stopped task carries its last outcome forward.",
        "Upstream all-task voxel IoU assigns zero to failures. A scored zero can form a pair.",
        "",
        "| Group | Retry budget | Tasks | Upstream outcomes | Scored zeros | Mean upstream IoU "
        "| Gym program statuses | Gym score statuses | Mean Gym reward |",
        "|---|---:|---:|---|---:|---:|---|---|---:|",
    ]
    paired_md = [
        "",
        "| Group | Retry budget | Paired / tasks | Useful / tasks | Paired upstream IoU "
        "| Paired Gym voxel IoU | Paired Gym original-coordinate IoU | Paired Gym reward "
        "| Change in upstream all-task IoU | Change in Gym all-task reward |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for group_key, paths in sorted(groups.items()):
        baseline = _metrics([path.at_budget(0) for path in paths])
        label = " / ".join(group_key) or "All"
        for budget in range(len(_ATTEMPTS) + 1):
            selected = [path.at_budget(budget) for path in paths]
            metrics = _metrics(selected)
            changes = cast(dict[str, JsonValue], _changes(metrics, baseline))
            tables.append(
                {
                    "group": list(group_key),
                    "budget": budget,
                    "metrics": metrics,
                    "change_from_zero": changes,
                    "rows": [
                        {"key": list(path.key), "attempt": row.number}
                        for path, row in zip(paths, selected, strict=True)
                    ],
                }
            )
            pairs = _grade_pairs([(row.upstream, row.gym) for row in selected])
            markdown.append(
                f"| {label} | {budget} | {len(paths)} | "
                f"{_count_text(metrics['upstream_outcomes'])} | "
                f"{metrics['upstream_scored_zero_iou']} | "
                f"{metrics['upstream_mean_voxel_iou_all']:.6f} | "
                f"{_count_text(metrics['gym_program_statuses'])} | "
                f"{_count_text(metrics['gym_score_statuses'])} | "
                f"{metrics['gym_mean_reward_all']:.6f} |"
            )
            paired_md.append(
                f"| {label} | {budget} | {pairs.records}/{len(paths)} | "
                f"{pairs.useful}/{len(paths)} | "
                f"{_term(pairs.upstream_iou)} | {_term(pairs.gym_voxel_iou)} | "
                f"{_term(pairs.gym_original_iou)} | {_term(pairs.gym_reward)} | "
                f"{changes['upstream_mean_voxel_iou_all']:+.6f} | "
                f"{changes['gym_mean_reward_all']:+.6f} |"
            )

    dispatch: list[JsonValue] = [
        {
            "call": row.call.model_dump(mode="json"),
            "reserved_usd": str(row.reserved_usd),
            "delivered": row.delivery is not None,
            "overage": _overage(row.delivery) if row.delivery is not None else False,
            "observed": row.observation is not None,
            "observed_usd": None if row.observed_usd is None else str(row.observed_usd),
        }
        for row in (*history.probes, *history.retries)
    ]
    timeout_rows: list[JsonValue] = [
        {
            "key": list(path.key),
            "attempt": row.number,
            "gym_stage": row.gym.stage.value if row.gym.score.status is Status.TIMEOUT else None,
            "upstream_stage": row.upstream.stage if row.upstream.outcome == "timeout" else None,
        }
        for path in trajectories
        for row in path.attempts
        if row.gym.score.status is Status.TIMEOUT or row.upstream.outcome == "timeout"
    ]
    markdown.extend(paired_md)
    markdown.extend(
        [
            "",
            "## Retry trajectories",
            "",
            "| Cohort / model / official ID | Attempt | Gym program | Upstream outcome | "
            "Upstream IoU | Change from original |",
            "|---|---:|---|---|---:|---:|",
        ]
    )
    history_keys = {_key(retry.call) for retry in history.retries}
    for path in trajectories:
        if path.key not in history_keys and path.attempts[0].gym.stage is not Stage.PROGRAM:
            continue
        for row in path.attempts:
            change = row.upstream.iou - path.attempts[0].upstream.iou
            markdown.append(
                f"| {' / '.join(path.key)} | {row.number} | {row.gym.program_status.value} | "
                f"{row.upstream.outcome} | {row.upstream.iou:.4f} | {change:+.4f} |"
            )
    markdown.extend(["", f"Attempts with a recorded grader timeout: {len(timeout_rows)}."])
    reservations = (*history.probes, *history.retries)
    reserved = sum((row.reserved_usd for row in reservations), Decimal(0))
    observed = [row.observed_usd for row in reservations if row.observed_usd is not None]
    observed_total = sum(observed, Decimal(0))
    markdown.extend(
        [
            "",
            f"Dispatch reserved ${reserved} across {len(reservations)} entries, including "
            f"{len(history.probes)} probes. Recorded bounded usage totals ${observed_total} "
            f"across {len(observed)} entries.",
        ]
    )
    report: dict[str, JsonValue] = {
        "version": 1,
        "originals": len(trajectories),
        "retries": sum(len(path.attempts) - 1 for path in trajectories),
        "dispatch": dispatch,
        "reserved_usd": str(reserved),
        "observed_usd": str(observed_total),
        "observed_usage_records": len(observed),
        "grade_manifest_sha256": grade_sha,
        "timeouts": timeout_rows,
        "tables": tables,
    }
    return report, "\n".join(markdown) + "\n"


def _replay_retries(capture: Path, out: Path) -> None:
    """Replay the original and retry programs, retaining all four budget denominators."""
    if out.exists():
        raise FileExistsError(out)
    with tempfile.TemporaryDirectory() as temporary:
        base = Path(temporary)
        arms = _stage_originals(base)
        history = _read_history(capture, _load_originals(base))
        grades, grade_sha = _load_grades(capture, history, arms)
        trajectories = _score(arms, history, grades)
    report, markdown = _compare(trajectories, history, grade_sha)
    attempts = "".join(
        _json(row._json_row(path.key, path.data)) + "\n"
        for path in trajectories
        for row in path.attempts
    )
    report["attempts_sha256"] = _sha(attempts.encode("utf-8"))
    report["digest"] = _sha(_json(report).encode("utf-8"))
    out.mkdir(parents=True)
    (out / "attempts.jsonl").write_text(attempts, encoding="utf-8")
    (out / "comparison.json").write_text(_json(report) + "\n", encoding="utf-8")
    (out / "comparison.md").write_text(markdown, encoding="utf-8")
