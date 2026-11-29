"""Compare the two Qwen prompt arms and verify the confirmation gate (ADR-0036)."""

from __future__ import annotations

import gzip
import tempfile
import zlib
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import get_args

from pydantic import JsonValue

from arris_gym._markdown import code_span
from arris_gym.rescore import RescoreTable, Stage
from arris_gym.sandbox import Status
from benchcad._bundle import _IOU_DECIMALS, _json, _load, _Outcome, _PredictionOutcome, _sha
from benchcad._comparison import _count_text, _Generation, _join, _Joined, _pair_json, _pairs
from benchcad._matched import _FAMILIES, _PER_FAMILY
from benchcad._qwen import _StopReason
from benchcad._qwen_capture import _QwenTelemetry
from benchcad._qwen_grading import _grade_qwen, _Parse, _ParseRow, _read_capture, _read_parse
from benchcad._qwen_inputs import _QWEN_ARMS, _prepare_qwen, _qwen_manifest, _QwenArm
from benchcad._replay import _NORMALIZATION, _mean, _report, _term

# ADR-0036 measures a 0.05 gain over the complete probe in upstream units.
_IOU_SCALE = 10**_IOU_DECIMALS
_MIN_GAIN_UNITS = 15_000
_MIN_CANDIDATES = 6
_CONFIRMATION_PER_FAMILY = 90
_REWARD_VERSION = 1


@dataclass(frozen=True)
class _Observation:
    joined: _Joined
    parsed: _ParseRow
    telemetry: _QwenTelemetry

    @property
    def name(self) -> str:
        return self.joined.gym.name

    @property
    def family(self) -> str:
        return self.joined.data.task.family


@dataclass(frozen=True)
class _QwenArmReport:
    name: _QwenArm
    observations: list[_Observation]
    evidence: dict[str, JsonValue]
    rows: list[JsonValue]


def _read_arm(
    arm: _QwenArm, frozen: Path, bundle: Path, staged: Path, replays: Path | None
) -> _QwenArmReport:
    arm_dir = frozen / arm
    manifest_bytes = (bundle / "manifest.json").read_bytes()
    capture = _read_capture(arm_dir, manifest_bytes)
    if capture.summary.arm != arm:
        raise ValueError(f"Qwen capture arm differs from its directory for {arm}")
    _grade_qwen(bundle, arm_dir, staged, frozen=arm_dir)
    pins, inputs = _load(staged)
    parses = _read_parse(staged / "parse.jsonl", capture.predictions)

    table_bytes = (arm_dir / "rescore.json.gz").read_bytes()
    try:
        table = RescoreTable.from_json(gzip.decompress(table_bytes).decode("utf-8"))
    except (EOFError, OSError, zlib.error) as exc:
        raise ValueError(f"Qwen frozen Gym table is unreadable for {arm}") from exc
    if any(row.score.reward_version != _REWARD_VERSION for row in table.rows):
        raise ValueError(f"Qwen Gym reward version differs for {arm}")
    joined = _join(
        arm,
        inputs,
        table,
        {
            name: _Generation(output_tokens=row.generated_tokens)
            for name, row in capture.telemetry.items()
        },
    )
    report = _report(pins, inputs, table)
    report_rows = report["rows"]
    assert isinstance(report_rows, list)

    if replays is not None:
        replay_dir = replays / arm
        replayed = RescoreTable.from_json((replay_dir / "rescore.json").read_text(encoding="utf-8"))
        _join(
            arm,
            inputs,
            replayed,
            {row.gym.name: row.generation for row in joined},
        )
        if replayed.digest != table.digest or _report(pins, inputs, replayed) != report:
            raise ValueError(f"Gym replay differs from the frozen Qwen table for {arm}")
        if (replay_dir / "comparison.json").read_bytes() != (_json(report) + "\n").encode("utf-8"):
            raise ValueError(f"comparison replay differs from the frozen Qwen inputs for {arm}")

    observations = []
    rows: list[JsonValue] = []
    for pair, row in zip(joined, report_rows, strict=True):
        assert isinstance(row, dict)
        name = pair.gym.name
        parsed = parses[name]
        telemetry = capture.telemetry[name]
        observations.append(_Observation(pair, parsed, telemetry))
        rows.append(
            {
                **row,
                "parse": parsed.outcome,
                "telemetry": telemetry.model_dump(mode="json", exclude={"record_id"}),
                "paired": pair.paired,
                "useful_pair": pair.useful,
            }
        )
    return _QwenArmReport(
        arm,
        observations,
        {
            "capture_sha256": capture.summary_sha256,
            "grade_sha256": _sha((arm_dir / "grade.json").read_bytes()),
            "gym_digest": table.digest,
            "rescore_gzip_sha256": _sha(table_bytes),
            "replay_digest": report["digest"],
        },
        rows,
    )


def _repeated(values: list[str | None]) -> dict[str, JsonValue]:
    counts = Counter(value for value in values if value is not None)
    return {
        "records_with_digest": sum(counts.values()),
        "distinct_digests": len(counts),
        "repeated_digests": {
            digest: count for digest, count in sorted(counts.items()) if count > 1
        },
    }


def _counts(observed: Sequence[str], keys: tuple[str, ...]) -> dict[str, JsonValue]:
    counts = Counter(observed)
    return {key: counts[key] for key in keys}


def _aggregate(rows: list[_Observation]) -> dict[str, JsonValue]:
    joined = [row.joined for row in rows]
    tokens = [
        row.telemetry.generated_tokens for row in rows if row.telemetry.generated_tokens is not None
    ]
    stops = [row.telemetry.stop_reason or "unavailable" for row in rows]
    return {
        "records": len(rows),
        "prediction_outcomes": _counts(
            [row.data._prediction_outcome() for row in joined],
            get_args(_PredictionOutcome),
        ),
        "parse_outcomes": _counts([row.parsed.outcome for row in rows], get_args(_Parse)),
        "generated_tokens": {"records": len(tokens), "total": sum(tokens) if tokens else None},
        "stop_reasons": _counts(stops, (*get_args(_StopReason), "unavailable")),
        "upstream_outcomes": _counts(
            [row.data.upstream.outcome for row in joined], get_args(_Outcome)
        ),
        "upstream_scored_zero_iou": sum(
            row.data.upstream.outcome == "scored" and row.data.upstream.iou == 0 for row in joined
        ),
        "upstream_mean_voxel_iou_all": _mean([row.data.upstream.iou for row in joined]),
        "gym_program_statuses": _counts(
            [row.gym.program_status.value for row in joined],
            tuple(status.value for status in Status),
        ),
        "gym_score_statuses": _counts(
            [row.gym.score.status.value for row in joined], tuple(status.value for status in Status)
        ),
        "gym_stages": _counts(
            [row.gym.stage.value for row in joined], tuple(stage.value for stage in Stage)
        ),
        "gym_mean_reward_all": _mean([row.gym.score.reward for row in joined]),
        "paired_scores": _pair_json(_pairs(joined), gaps=False),
        "program_hashes": _repeated(
            [
                row.data.prediction.program_sha256
                for row in joined
                if row.data.prediction is not None
            ]
        ),
        "candidate_digests": _repeated([row.gym.candidate_sha256 for row in joined]),
        "upstream_timeouts": [
            {"record_id": row.gym.name, "stage": row.data.upstream.stage}
            for row in joined
            if row.data.upstream.outcome == "timeout"
        ],
        "gym_timeouts": [
            {"record_id": row.gym.name, "stage": row.gym.stage.value}
            for row in joined
            if row.gym.score.status is Status.TIMEOUT
        ],
    }


def _arm_json(arm: _QwenArmReport) -> dict[str, JsonValue]:
    return {
        "evidence": arm.evidence,
        "overall": _aggregate(arm.observations),
        "families": {
            family: _aggregate([row for row in arm.observations if row.family == family])
            for family in _FAMILIES
        },
        "rows": arm.rows,
    }


def _decision(
    default: _QwenArmReport, compact: _QwenArmReport, comparison_sha256: str
) -> dict[str, JsonValue]:
    gain_units = sum(
        int(Decimal(str(comp.joined.data.upstream.iou)) * _IOU_SCALE)
        - int(Decimal(str(base.joined.data.upstream.iou)) * _IOU_SCALE)
        for base, comp in zip(default.observations, compact.observations, strict=True)
    )
    qualifying = [
        row
        for row in compact.observations
        if row.joined.paired and row.joined.data.upstream.iou > 0
    ]
    covered = sorted({row.family for row in qualifying})
    candidates = sorted(
        {
            row.joined.gym.candidate_sha256
            for row in qualifying
            if row.joined.gym.candidate_sha256 is not None
        }
    )
    gains = gain_units >= _MIN_GAIN_UNITS
    diverse = len(candidates) >= _MIN_CANDIDATES
    all_families = covered == sorted(_FAMILIES)
    return {
        "version": 1,
        "cohort": "probe",
        "comparison_sha256": comparison_sha256,
        "records_per_arm": len(default.observations),
        "upstream_gain_units": gain_units,
        "upstream_units_per_iou": _IOU_SCALE,
        "minimum_gain_units": _MIN_GAIN_UNITS,
        "minimum_distinct_candidate_digests": _MIN_CANDIDATES,
        "qualified_record_ids": [row.name for row in qualifying],
        "qualifying_candidate_digests": candidates,
        "covered_families": covered,
        "gain_met": gains,
        "candidate_diversity_met": diverse,
        "family_coverage_met": all_families,
        "passed": gains and diverse and all_families,
    }


def _markdown(
    report: dict[str, JsonValue], arms: list[_QwenArmReport], decision: dict[str, JsonValue]
) -> str:
    lines = [
        f"# BenchCAD Vision2Code Qwen prompt {report['cohort']}",
        "",
        f"Comparison digest `{report['digest']}`.",
        "",
        _NORMALIZATION,
        "",
        "All-task means include every record. Paired means include scores of zero.",
        "Useful pairs have positive upstream and Gym voxel IoU.",
    ]
    if report["cohort"] == "probe":
        outcome = "passed" if decision["passed"] else "failed"
        candidates = decision["qualifying_candidate_digests"]
        families = decision["covered_families"]
        assert isinstance(candidates, list)
        assert isinstance(families, list)
        lines.extend(
            [
                "",
                f"Confirmation gate **{outcome}**. Compact gained "
                f"{decision['upstream_gain_units']} "
                f"upstream IoU ten-thousandths across {decision['records_per_arm']} tasks "
                f"(minimum {decision['minimum_gain_units']}).",
                f"Positive-upstream paired scores cover {len(candidates)} distinct candidate "
                f"body digests (minimum {decision['minimum_distinct_candidate_digests']}) and "
                f"{len(families)} of {len(_FAMILIES)} families.",
            ]
        )
    for arm in arms:
        lines.extend(_arm_markdown(arm))
    return "\n".join(lines) + "\n"


def _arm_markdown(arm: _QwenArmReport) -> list[str]:
    arm_payload = _arm_json(arm)
    families = arm_payload["families"]
    assert isinstance(families, dict)
    lines = [
        "",
        f"## {arm.name.capitalize()} prompt",
        "",
        f"Gym digest `{arm.evidence['gym_digest']}`.",
    ]
    for scope, metrics in [("Overall", arm_payload["overall"]), *families.items()]:
        assert isinstance(metrics, dict)
        lines.extend(["", f"### {scope}", "", f"{metrics['records']} tasks.", ""])
        lines.append(f"- Upstream scored zero IoU · {metrics['upstream_scored_zero_iou']}")
        for label in ("upstream_mean_voxel_iou_all", "gym_mean_reward_all"):
            metric = metrics[label]
            assert metric is None or isinstance(metric, float)
            lines.append(f"- {label.replace('_', ' ').capitalize()} · {_term(metric)}")
        for label in (
            "prediction_outcomes",
            "parse_outcomes",
            "generated_tokens",
            "stop_reasons",
            "upstream_outcomes",
            "gym_program_statuses",
            "gym_score_statuses",
            "gym_stages",
            "paired_scores",
        ):
            metric = metrics[label]
            assert isinstance(metric, dict)
            values = ", ".join(
                f"{key.replace('_', ' ')} "
                f"{_term(val) if val is None or isinstance(val, float) else val}"
                for key, val in metric.items()
            )
            lines.append(f"- {label.replace('_', ' ').capitalize()} · {values}")
        for label in ("program_hashes", "candidate_digests"):
            entry = metrics[label]
            assert isinstance(entry, dict)
            repeat = _count_text(entry["repeated_digests"])
            lines.append(
                f"- {label.replace('_', ' ').capitalize()} · "
                f"{entry['distinct_digests']} distinct among {entry['records_with_digest']} "
                f"with a digest. Repeated · {repeat}"
            )
        for label in ("upstream_timeouts", "gym_timeouts"):
            events = metrics[label]
            assert isinstance(events, list)
            details = []
            for event in events:
                assert isinstance(event, dict)
                details.append(f"{code_span(str(event['record_id']))} at {event['stage']}")
            lines.append(
                f"- {label.replace('_', ' ').capitalize()} · {', '.join(details) or 'none'}"
            )

    lines.extend(
        [
            "",
            "| Official record ID | Prediction | Parse | Generated tokens | Stop | "
            "Upstream outcome | "
            "Upstream voxel IoU | Gym program status | Gym score status | Gym stage | "
            "Gym original-coordinate IoU | Gym voxel IoU | Gym reward |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
        ]
    )
    for row in arm.observations:
        tokens = row.telemetry.generated_tokens
        pair = row.joined
        grade, gym = pair.data.upstream, pair.gym
        field = gym.score.field
        lines.append(
            f"| {code_span(row.name)} | {pair.data._prediction_outcome()} | {row.parsed.outcome} | "
            f"{tokens if tokens is not None else '—'} | "
            f"{row.telemetry.stop_reason or '—'} | {grade.outcome} | {grade.iou:.4f} | "
            f"{gym.program_status.value} | {gym.score.status.value} | {gym.stage.value} | "
            f"{_term(gym.score.iou)} | {_term(None if field is None else field.voxel_iou_64)} | "
            f"{_term(gym.score.reward)} |"
        )
    return lines


def _comparison(
    frozen: Path, replays: Path | None = None
) -> tuple[dict[str, JsonValue], list[_QwenArmReport]]:
    manifest_bytes = (frozen / "compact" / "manifest.json").read_bytes()
    cohort, manifest = _qwen_manifest(manifest_bytes)
    arms = _QWEN_ARMS if cohort == "probe" else ("compact",)
    if {name for name in _QWEN_ARMS if (frozen / name).exists()} != set(arms):
        raise ValueError("Qwen frozen arms differ from the canonical cohort")
    observed = Counter(task.family for task in manifest.tasks)
    per_family = _PER_FAMILY if cohort == "probe" else _CONFIRMATION_PER_FAMILY
    if observed != dict.fromkeys(_FAMILIES, per_family):
        raise ValueError("Qwen family counts differ from the canonical cohort")
    with tempfile.TemporaryDirectory(prefix="benchcad-qwen-compare-") as directory:
        work = Path(directory)
        bundle = work / "bundle"
        _prepare_qwen(bundle, cohort=cohort)
        reports = [_read_arm(arm, frozen, bundle, work / arm, replays) for arm in arms]
    report: dict[str, JsonValue] = {
        "version": 1,
        "cohort": cohort,
        "normalization": _NORMALIZATION,
        "manifest_sha256": _sha(manifest_bytes),
        "records": sum(len(arm.observations) for arm in reports),
        "arms": {arm.name: _arm_json(arm) for arm in reports},
    }
    report["digest"] = _sha(_json(report).encode("utf-8"))
    return report, reports


def _serialize(report: dict[str, JsonValue]) -> bytes:
    return (_json(report) + "\n").encode("utf-8")


def _compare_qwen(frozen: Path, out: Path, *, replays: Path | None = None) -> None:
    """Verify all frozen arms and write a deterministic report and decision."""
    report, arms = _comparison(frozen, replays)
    data = _serialize(report)
    decision: dict[str, JsonValue] = (
        _decision(arms[0], arms[1], _sha(data))
        if report["cohort"] == "probe"
        else {
            "version": 1,
            "cohort": "confirmation",
            "comparison_sha256": _sha(data),
            "records": len(arms[0].observations),
            "ran": True,
        }
    )
    out.mkdir(parents=True, exist_ok=False)
    (out / "comparison.json").write_bytes(data)
    (out / "comparison.md").write_text(_markdown(report, arms, decision), encoding="utf-8")
    (out / "decision.json").write_bytes(_serialize(decision))
    print(f"{report['records']} records, comparison digest {report['digest']}")


def _verify_probe(path: Path | None) -> None:
    """Require a passing decision that regenerates from its sibling probe evidence."""
    if path is None:
        raise ValueError("Qwen confirmation requires verified passing probe evidence")
    decision_bytes = path.read_bytes()
    comparison_bytes = (path.parent / "comparison.json").read_bytes()
    report, arms = _comparison(path.parent)
    if report["cohort"] != "probe":
        raise ValueError("Qwen confirmation requires the probe comparison")
    if comparison_bytes != _serialize(report):
        raise ValueError("Qwen confirmation comparison differs from the probe evidence")
    decision = _decision(arms[0], arms[1], _sha(comparison_bytes))
    if decision_bytes != _serialize(decision) or not decision["passed"]:
        raise ValueError("Qwen confirmation requires the unchanged passing probe decision")
