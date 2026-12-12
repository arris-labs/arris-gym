"""Aggregate matched Vision2Code arms from frozen grades and Gym tables."""

from __future__ import annotations

import gzip
import tempfile
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import cast

from pydantic import JsonValue, TypeAdapter

from arris_gym.rescore import RescoreRow, RescoreTable
from arris_gym.sandbox import Dialect
from benchcad._budget import _EXPANSION_MODELS, _EXPANSION_TASKS_PER_ARM, _Rates, _RateSnapshot
from benchcad._bundle import UpstreamGrade, _Frozen, _Input, _json, _load, _sha
from benchcad._capture import _CaptureRow
from benchcad._grading import _CaptureSummary
from benchcad._matched import (
    _EXPANSION,
    _FAMILIES,
    _MATCHED,
    _PER_FAMILY,
    _Cohort,
    _prepare_matched,
)
from benchcad._replay import _mean, _report, _term
from benchcad._responses import _MODELS, _RESERVE_RATES, _SERVICE_TIER, _Telemetry, _Tokens, _Usage

_ARMS = ("qwen", "bonsai", *_MODELS)
_EXPANSION_PER_FAMILY = _EXPANSION_TASKS_PER_ARM // len(_FAMILIES)
# USD per million short-context Standard tokens on the capture date (ADR-0033).
# The cached rates differ by model. Write and output rates also set the reserve.
_INPUT_RATES = {
    "gpt-6-luna": (Decimal("0.10"), Decimal("0.01")),
    "gpt-6.1-terra": (Decimal("1.00"), Decimal("0.05")),
    "gpt-6.2-sol": (Decimal("2.00"), Decimal("0.10")),
    "gpt-6.2-astra": (Decimal("8.00"), Decimal("0.40")),
}


class _LocalUsage(_Telemetry):
    prompt_tokens: _Tokens | None = None
    completion_tokens: _Tokens | None = None


class _LocalGeneration(_Telemetry):
    finish: str | None = None
    usage: _LocalUsage | None = None


class _Generation(_Frozen):
    outcome: str | None = None
    failure: str | None = None
    incomplete_reason: str | None = None
    input_tokens: _Tokens | None = None
    cached_tokens: _Tokens | None = None
    cache_write_tokens: _Tokens | None = None
    output_tokens: _Tokens | None = None
    reasoning_tokens: _Tokens | None = None
    estimated_cost_usd: Decimal | None = None


def _api_generation(row: _CaptureRow, model: str, rates: _Rates | None = None) -> _Generation:
    attempt = row.attempt
    if attempt is None:
        return _Generation(outcome=row.skipped)
    response = attempt.response
    if response is None:
        return _Generation(failure=attempt.failure)
    usage = response.usage or _Usage()
    inputs, outputs = usage.input_tokens, usage.output_tokens
    details = usage.input_tokens_details
    cached = None if details is None else details.cached_tokens
    written = None if details is None else details.cache_write_tokens
    reasoning = (
        None
        if usage.output_tokens_details is None
        else usage.output_tokens_details.reasoning_tokens
    )
    cost = None
    if (
        inputs is not None
        and outputs is not None
        and cached is not None
        and written is not None
        and reasoning is not None
        and usage.total_tokens is not None
    ):
        if (
            cached + written > inputs
            or reasoning > outputs
            or usage.total_tokens != inputs + outputs
        ):
            raise ValueError(f"inconsistent token telemetry at {model}/{row.record_id}")
        if (response.model, response.service_tier) == (model, _SERVICE_TIER):
            if rates is None:
                normal_rate, cached_rate = _INPUT_RATES[model]
                write_rate, output_rate = _RESERVE_RATES[model]
            else:
                normal_rate, cached_rate = rates.input, rates.cached_input
                write_rate, output_rate = rates.cache_write, rates.output
            cost = (
                (inputs - cached - written) * normal_rate
                + cached * cached_rate
                + written * write_rate
                + outputs * output_rate
            ) / 1_000_000
    return _Generation(
        outcome=response.status,
        failure=attempt.failure,
        incomplete_reason=None
        if response.incomplete_details is None
        else response.incomplete_details.reason,
        input_tokens=inputs,
        cached_tokens=cached,
        cache_write_tokens=written,
        output_tokens=outputs,
        reasoning_tokens=reasoning,
        estimated_cost_usd=cost,
    )


def _generations(
    arm: str,
    inputs: dict[str, _Input],
    frozen: Path,
    capture: _CaptureSummary,
    rates: _Rates | None,
) -> dict[str, _Generation]:
    if arm == "qwen":
        return dict.fromkeys(inputs, _Generation())
    if arm == "bonsai":
        # The frozen local server reports character counts rather than reasoning tokens.
        config = TypeAdapter(dict[str, _LocalGeneration])
        rows = config.validate_json((frozen / arm / "generation.json").read_bytes())
        if rows.keys() != inputs.keys():
            raise ValueError("Bonsai generation IDs differ from manifest")
        return {
            record_id: _Generation(
                outcome=local.finish,
                input_tokens=None if local.usage is None else local.usage.prompt_tokens,
                output_tokens=None if local.usage is None else local.usage.completion_tokens,
            )
            for record_id, local in rows.items()
        }

    summary = capture.arms[arm]
    archive = (frozen / arm / "responses.jsonl.gz").read_bytes()
    if _sha(archive) != summary.responses_sha256:
        raise ValueError(f"frozen response archive hash differs for {arm}")
    responses = [
        _CaptureRow.model_validate_json(line) for line in gzip.decompress(archive).splitlines()
    ]
    if [row.record_id for row in responses] != list(inputs) or len(responses) != summary.records:
        raise ValueError(f"frozen response IDs differ from manifest for {arm}")
    if sum(row.attempt is not None for row in responses) != summary.attempted:
        raise ValueError(f"frozen attempt count differs for {arm}")
    result = {}
    for row in responses:
        data = inputs[row.record_id]
        task = data.task
        attempt = row.attempt
        response = None if attempt is None else attempt.response
        prediction = data.prediction
        if (
            (row.target_sha256, row.source, row.licence)
            != (task.target_sha256, task.source, task.licence)
            or (
                attempt is not None
                and (attempt.request.model, attempt.request.render_sha256)
                != (arm, task.render_sha256)
            )
            or (
                prediction is not None
                and prediction.raw_response != (None if response is None else response._text)
            )
        ):
            raise ValueError(
                f"frozen response differs from prediction or task at {arm}/{row.record_id}"
            )
        result[row.record_id] = _api_generation(row, arm, rates)
    return result


@dataclass(frozen=True)
class _Joined:
    data: _Input
    gym: RescoreRow
    generation: _Generation

    @property
    def paired(self) -> bool:
        return (
            self.data.upstream.outcome == "scored"
            and self.gym.score.iou is not None
            and self.gym.score.field is not None
        )

    @property
    def useful(self) -> bool:
        field = self.gym.score.field
        return (
            self.paired
            and self.data.upstream.iou > 0
            and field is not None
            and field.voxel_iou_64 > 0
        )


@dataclass(frozen=True)
class _PairScores:
    records: int
    useful: int
    upstream_iou: float | None
    gym_voxel_iou: float | None
    gym_original_iou: float | None
    gym_reward: float | None
    mean_signed_gap: float | None
    mean_absolute_gap: float | None


def _pairs(rows: list[_Joined]) -> _PairScores:
    return _grade_pairs([(row.data.upstream, row.gym) for row in rows])


def _grade_pairs(rows: Sequence[tuple[UpstreamGrade, RescoreRow]]) -> _PairScores:
    upstream_ious = []
    gym_ious = []
    field_ious = []
    gaps = []
    rewards = []
    useful = 0
    for upstream, gym in rows:
        score = gym.score
        if upstream.outcome != "scored" or score.iou is None or score.field is None:
            continue
        upstream_ious.append(upstream.iou)
        gym_ious.append(score.iou)
        field_ious.append(score.field.voxel_iou_64)
        gaps.append(score.field.voxel_iou_64 - upstream.iou)
        rewards.append(score.reward)
        useful += upstream.iou > 0 and score.field.voxel_iou_64 > 0
    return _PairScores(
        records=len(upstream_ious),
        useful=useful,
        upstream_iou=_mean(upstream_ious),
        gym_voxel_iou=_mean(field_ious),
        gym_original_iou=_mean(gym_ious),
        gym_reward=_mean(rewards),
        mean_signed_gap=_mean(gaps),
        mean_absolute_gap=_mean([abs(gap) for gap in gaps]),
    )


def _covered[T: (int, Decimal)](values: Sequence[T | None]) -> tuple[int, list[T]]:
    present = [value for value in values if value is not None]
    return len(present), present


@dataclass(frozen=True)
class _Total:
    records: int
    tokens: int | None


def _tokens(values: Sequence[int | None]) -> _Total:
    count, present = _covered(values)
    return _Total(count, sum(present) if count else None)


@dataclass(frozen=True)
class _UsageSummary:
    inputs: _Total
    outputs: _Total
    reasoning: _Total
    cost_records: int
    cost_usd: Decimal | None
    cost_per_pair_usd: Decimal | None
    cost_per_useful_pair_usd: Decimal | None


def _cost_per(cost: Decimal | None, count: int) -> Decimal | None:
    return None if cost is None or count == 0 else cost / count


def _usage(rows: list[_Joined], pairs: _PairScores) -> _UsageSummary:
    usage = [row.generation for row in rows]
    count, present = _covered([item.estimated_cost_usd for item in usage])
    cost = sum(present, Decimal(0)) if count == len(rows) and count else None
    return _UsageSummary(
        inputs=_tokens([item.input_tokens for item in usage]),
        outputs=_tokens([item.output_tokens for item in usage]),
        reasoning=_tokens([item.reasoning_tokens for item in usage]),
        cost_records=count,
        cost_usd=cost,
        cost_per_pair_usd=_cost_per(cost, pairs.records),
        cost_per_useful_pair_usd=_cost_per(cost, pairs.useful),
    )


def _join(
    arm: str, inputs: dict[str, _Input], table: RescoreTable, generation: dict[str, _Generation]
) -> list[_Joined]:
    if [row.name for row in table.rows] != list(inputs) or generation.keys() != inputs.keys():
        raise ValueError(f"matched Gym or generation IDs differ from inputs for {arm}")
    joined = []
    for row in table.rows:
        data = inputs[row.name]
        task = data.task
        if (
            row.program_sha256 != _sha(data._program().encode("utf-8"))
            or row.step_sha256 != task.step_sha256
            or (row.source, row.licence, row.dialect) != (task.source, task.licence, Dialect.CQ)
        ):
            raise ValueError(f"matched Gym input differs at {arm}/{row.name}")
        joined.append(_Joined(data, row, generation[row.name]))
    return joined


def _comparison_json(records: list[_Joined], report: dict[str, JsonValue]) -> list[JsonValue]:
    rows = report["rows"]
    assert isinstance(rows, list)
    joined: list[JsonValue] = []
    for row, record in zip(rows, records, strict=True):
        assert isinstance(row, dict)
        joined.append(
            {
                **row,
                "generation": record.generation.model_dump(mode="json"),
                "paired": record.paired,
                "useful_pair": record.useful,
            }
        )
    return joined


@dataclass(frozen=True)
class _Arm:
    name: str
    records: list[_Joined]
    report: dict[str, JsonValue]
    pairs: _PairScores
    families: dict[str, _PairScores]
    usage: _UsageSummary

    @property
    def aggregates(self) -> dict[str, JsonValue]:
        aggregates = self.report["aggregates"]
        assert isinstance(aggregates, dict)
        return aggregates


def _read_arm(
    arm: str,
    bundle: Path,
    frozen: Path,
    capture: _CaptureSummary,
    replays: Path | None,
    *,
    per_family: int = _PER_FAMILY,
    rates: _Rates | None = None,
) -> _Arm:
    pins, inputs = _load(bundle / arm)
    if Counter(data.task.family for data in inputs.values()) != dict.fromkeys(
        _FAMILIES, per_family
    ):
        raise ValueError(f"matched family counts differ from the selection for {arm}")
    table = RescoreTable.from_json(
        gzip.decompress((frozen / arm / "rescore.json.gz").read_bytes()).decode("utf-8")
    )
    if replays is not None:
        replayed = RescoreTable.from_json(
            (replays / arm / "rescore.json").read_text(encoding="utf-8")
        )
        if replayed.digest != table.digest:
            raise ValueError(f"Gym replay digest differs from the frozen table for {arm}")
        table = replayed
    rows = _join(arm, inputs, table, _generations(arm, inputs, frozen, capture, rates))
    report = _report(pins, inputs, table)
    if replays is not None and _json(report) + "\n" != (
        replays / arm / "comparison.json"
    ).read_text(encoding="utf-8"):
        raise ValueError(f"comparison replay differs from matched inputs for {arm}")
    pairs = _pairs(rows)
    return _Arm(
        arm,
        rows,
        report,
        pairs,
        {
            family: _pairs([row for row in rows if row.data.task.family == family])
            for family in _FAMILIES
        },
        _usage(rows, pairs),
    )


def _cheapest(arms: list[_Arm], *, all_families: bool = False) -> _Arm | None:
    eligible = [
        (cost, arm.name, arm)
        for arm in arms
        if (cost := arm.usage.cost_per_useful_pair_usd) is not None
        and (not all_families or all(family.useful for family in arm.families.values()))
    ]
    return min(eligible)[2] if eligible else None


def _amount(value: Decimal | None) -> str:
    return "—" if value is None else f"${value:.6f}"


def _count_text(counts: JsonValue) -> str:
    assert isinstance(counts, dict)
    return ", ".join(f"`{name}` {count}" for name, count in counts.items() if count) or "—"


def _token_text(total: _Total, tasks: int) -> str:
    value = "—" if total.tokens is None else f"{total.tokens:,}"
    return f"{value} ({total.records}/{tasks})"


def _markdown(arms: list[_Arm]) -> str:
    lines = [
        "# BenchCAD Vision2Code model comparison",
        "",
        "Six one-shot configurations each saw the same 30 official record IDs, with 10 tasks",
        "per family. The tasks are the ten smallest SHA-256 digests of official record IDs",
        "within each family in the frozen pilot. Each configuration used the pinned default",
        "BenchCAD prompt and one canonical four-view PNG. Both graders received the same",
        "extracted program and frozen STEP for each task.",
        "[Matched fixtures and attribution]"
        "(../../tests/fixtures/benchcad-vision2code/matched/README.md)",
        "",
        "The API arms used Standard processing, high image detail, low reasoning effort and",
        "a 4,096-token output cap that includes reasoning. They used the provider's decoding",
        "defaults. All 120 API calls completed with the requested model IDs and yielded",
        "extracted programs. The Qwen control ran Qwen3-VL-4B-Instruct in BF16 with greedy",
        "decoding. The Bonsai control ran Ternary-Bonsai-2.5-27B-GGUF (PTQ1_0 weights, Q8_0",
        "projector, server alias `bonsai-2-27b`) with temperature 0, seed 42 and thinking",
        "disabled. Each local configuration capped output at 2,048 tokens.",
        "[Capture protocol](../adr/0033-capture-matched-vision2code-"
        "predictions-with-stateless-api-calls.md)",
        "",
        "## All 30 tasks per configuration",
        "",
        "Upstream mean voxel IoU includes zero for each failure. The Gym mean reward",
        "includes the reward assigned to every outcome. Outcome counts omit zero-count",
        "labels. The machine-readable comparison includes every label and each row.",
        "",
        "| Configuration | Upstream outcomes | Upstream scored zeros | Upstream mean voxel IoU | "
        "Gym program statuses | Gym score statuses | Gym mean reward |",
        "|---|---|---:|---:|---|---|---:|",
    ]
    for arm in arms:
        ag = arm.aggregates
        lines.append(
            f"| `{arm.name}` | {_count_text(ag['upstream_outcomes'])} | "
            f"{ag['upstream_scored_zero_iou']} | {ag['upstream_mean_voxel_iou_all']:.6f} | "
            f"{_count_text(ag['gym_program_statuses'])} | "
            f"{_count_text(ag['gym_score_statuses'])} | "
            f"{ag['gym_mean_reward_all']:.6f} |"
        )
    lines.extend(
        [
            "",
            "An upstream `scored` outcome records a metric return, including zero. In an",
            "isolated diagnostic replay of Luna's `lobed_knob_001098_s20260505`, BenchCAD",
            "caught a `MemoryError` while voxelizing the candidate and returned zero. It",
            "returned 1.0000 on the frozen target against itself at the same memory limit.",
            "The recorded grades alone give no cause for other scored zeros.",
            "[Grading evidence](../../tests/fixtures/benchcad-vision2code/matched/README.md"
            "#grading-evidence)",
            "",
            "## Paired geometry",
            "",
            "A pair requires an upstream `scored` outcome and a Gym score with geometry",
            "IoU and field metrics. Paired means include scored zeros and use the pair count",
            "in the same row. A useful pair has positive normalized voxel IoU from both",
            "graders. Useful pairs indicate measurable overlap after normalization.",
            "",
            "Both voxel metrics center and scale each body independently. BenchCAD",
            "voxelizes tessellated meshes at pitch 1/64 with padding on a 68³ grid.",
            "Gym's `voxel_iou_64` measures occupancy on a 64³ grid using the B-Rep.",
            "Gym's geometry IoU and reward use the",
            "original-coordinate geometry. In Terra's `lobed_knob_006797_s20260505`,",
            "a candidate about 1 unit wide and a target about 100 units wide have",
            "upstream voxel IoU 0.9833 and Gym `voxel_iou_64` 0.967308, with zero",
            "original-coordinate IoU.",
            "[Grading evidence](../../tests/fixtures/benchcad-vision2code/matched/README.md"
            "#grading-evidence)",
            "",
            "| Configuration | Pairs / 30 | Useful / 30 | Upstream normalized voxel IoU | "
            "Gym normalized voxel IoU | Gym original-coordinate IoU | Gym reward |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for arm in arms:
        p = arm.pairs
        original = "—" if p.gym_original_iou is None else f"{p.gym_original_iou:.6g}"
        lines.append(
            f"| `{arm.name}` | {p.records} | {p.useful} | {_term(p.upstream_iou)} | "
            f"{_term(p.gym_voxel_iou)} | {original} | {_term(p.gym_reward)} |"
        )
    lines.extend(
        [
            "",
            "Each family cell gives pairs and useful pairs, each out of 10 tasks.",
            "",
            "| Configuration | `lobed_knob` pairs / useful | `phone_stand` pairs / useful | "
            "`venturi_tube` pairs / useful |",
            "|---|---:|---:|---:|",
        ]
    )
    for arm in arms:
        cells = " | ".join(f"{p.records} / {p.useful}" for p in arm.families.values())
        lines.append(f"| `{arm.name}` | {cells} |")
    lines.extend(
        [
            "",
            "<details>",
            "<summary>Paired score rows</summary>",
            "",
            "| Configuration | Official record ID | Upstream voxel IoU | Gym normalized voxel IoU |"
            " Gym original-coordinate IoU | Gym reward |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    for arm in arms:
        for row in arm.records:
            if not row.paired:
                continue
            score = row.gym.score
            assert score.field is not None
            assert score.iou is not None
            lines.append(
                f"| `{arm.name}` | `{row.gym.name}` | {row.data.upstream.iou:.4f} | "
                f"{score.field.voxel_iou_64:.6f} | {score.iou:.6g} | {score.reward:.6f} |"
            )
    lines.extend(
        [
            "",
            "</details>",
            "",
            "## Usage and cost",
            "",
            "Token totals show telemetry records out of 30 tasks in parentheses. Output",
            "tokens include reported reasoning tokens. Bonsai reports prompt and completion",
            "tokens and reasoning characters. The local arms have no recorded dollar cost.",
            "",
            "Dollar figures are estimates from recorded input, cache and output token",
            "counts at the capture-date Standard rates. Probe calls and replay are outside",
            "these estimates. A cost per pair divides the estimated cost of the whole arm",
            "by its corresponding pair count and requires complete cost telemetry and a",
            "positive denominator. Invoice amounts are unavailable.",
            "[Capture rates](../adr/0033-capture-matched-vision2code-"
            "predictions-with-stateless-api-calls.md#budget-and-consequences)",
            "",
            "| Configuration | Input tokens | Output tokens | Reasoning tokens | "
            "Estimated cost (records) | Cost / pair | Cost / useful pair |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for arm in arms:
        u = arm.usage
        tasks = len(arm.records)
        lines.append(
            f"| `{arm.name}` | {_token_text(u.inputs, tasks)} | "
            f"{_token_text(u.outputs, tasks)} | {_token_text(u.reasoning, tasks)} | "
            f"{_amount(u.cost_usd)} ({u.cost_records}/{tasks}) | {_amount(u.cost_per_pair_usd)} | "
            f"{_amount(u.cost_per_useful_pair_usd)} |"
        )
    api_cost = [arm.usage.cost_usd for arm in arms if arm.name in _MODELS]
    if all(cost is not None for cost in api_cost):
        total = sum((cost for cost in api_cost if cost is not None), Decimal(0))
        lines.extend(
            ["", f"The 120 official API calls cost an estimated {_amount(total)} in total."]
        )
    cheapest = _cheapest(arms)
    if cheapest is not None:
        lines.extend(
            [
                "",
                f"`{cheapest.name}` has the lowest known estimated cost per useful pair",
                f"at {_amount(cheapest.usage.cost_per_useful_pair_usd)}.",
            ]
        )
    broadest = _cheapest(arms, all_families=True)
    if broadest is not None:
        lines.append(
            "Among configurations with useful pairs in all three families, "
            f"`{broadest.name}` "
            f"has the lowest known estimate at {_amount(broadest.usage.cost_per_useful_pair_usd)}"
            " per useful pair."
        )
    lines.extend(
        [
            "",
            "## Offline reproduction",
            "",
            "The comparison command writes all 180 joined rows with sources, licences,",
            "target and prediction hashes, grader outcomes, paired scores and telemetry.",
            "Replaying the six bundles uses frozen upstream grades and runs the captured",
            "programs through Gym with four workers and a per-score deadline of 60 s.",
            "[Commands](../../tools/benchcad/README.md#matched-model-comparison) · "
            "[Two-architecture run evidence](../../tests/fixtures/benchcad-vision2code/"
            "matched/README.md#replay-verification)",
            "",
            "| Configuration | Comparison digest | Gym digest |",
            "|---|---|---|",
        ]
    )
    for arm in arms:
        lines.append(f"| `{arm.name}` | `{arm.report['digest']}` | `{arm.report['gym_digest']}` |")
    return "\n".join(lines) + "\n"


def _pair_json(scores: _PairScores, *, gaps: bool) -> JsonValue:
    return cast(
        JsonValue,
        TypeAdapter(_PairScores).dump_python(
            scores,
            mode="json",
            exclude=None if gaps else {"mean_signed_gap", "mean_absolute_gap"},
        ),
    )


def _arm_json(arm: _Arm, *, gaps: bool) -> dict[str, JsonValue]:
    return {
        "arm": arm.name,
        "digest": arm.report["digest"],
        "gym_digest": arm.report["gym_digest"],
        "aggregates": arm.aggregates,
        "paired_scored": _pair_json(arm.pairs, gaps=gaps),
        "families": {
            family: _pair_json(scores, gaps=gaps) for family, scores in arm.families.items()
        },
        "usage": TypeAdapter(_UsageSummary).dump_python(arm.usage, mode="json"),
        "rows": _comparison_json(arm.records, arm.report),
    }


def _expansion_markdown(
    arms: list[_Arm], original: dict[str, _Arm], snapshot: _RateSnapshot
) -> str:
    lines = [
        "# BenchCAD Vision2Code expansion",
        "",
        "Terra and Astra each received the same 90 held-out tasks, 30 per pilot family.",
        "The selection takes ranks 11 through 40 in each family's SHA-256 order over record IDs.",
        "Both models received the pinned default prompt and canonical four-view PNG.",
        "Both graders received the same extracted program and frozen STEP for each task.",
        "[Selection and capture](../adr/0035-expand-the-matched-benchcad-vision2code-comparison.md)"
        " · [Frozen evidence](../../tests/fixtures/benchcad-vision2code/expansion/README.md)",
        "",
        "## All 90 tasks per model",
        "",
        "Upstream mean voxel IoU includes zero for each failure. Gym mean reward includes",
        "the reward assigned to every outcome. A scored zero can also come from an",
        "exception caught by BenchCAD.",
        "[Grading evidence](../../tests/fixtures/benchcad-vision2code/expansion/README.md"
        "#grading-evidence)",
        "",
        "| Model | Predictions | Upstream outcomes | Upstream scored zeros | "
        "Upstream mean voxel IoU | Gym program statuses | Gym score statuses | Gym mean reward |",
        "|---|---|---|---:|---:|---|---|---:|",
    ]
    for arm in arms:
        ag = arm.aggregates
        lines.append(
            f"| `{arm.name}` | {_count_text(ag['prediction_outcomes'])} | "
            f"{_count_text(ag['upstream_outcomes'])} | {ag['upstream_scored_zero_iou']} | "
            f"{ag['upstream_mean_voxel_iou_all']:.6f} | "
            f"{_count_text(ag['gym_program_statuses'])} | "
            f"{_count_text(ag['gym_score_statuses'])} | "
            f"{ag['gym_mean_reward_all']:.6f} |"
        )
    lines.extend(
        [
            "",
            "## Paired geometry",
            "",
            "Pairs require an upstream `scored` outcome and Gym geometry IoU and field metrics.",
            "Useful pairs have positive normalized voxel IoU from both graders. The paired",
            "means include scored zeros. The signed gap is Gym `voxel_iou_64` minus upstream",
            "voxel IoU. The absolute gap takes the magnitude of each difference before averaging.",
            "Both graders normalize each shape independently for voxel IoU. Gym's geometry",
            "IoU and reward use the original coordinates.",
            "",
            "| Model | Pairs | Useful pairs | Upstream voxel IoU | Gym voxel IoU | "
            "Gym original-coordinate IoU | Gym reward | Mean signed gap | Mean absolute gap |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for arm in arms:
        p = arm.pairs
        lines.append(
            f"| `{arm.name}` | {p.records}/90 | {p.useful}/90 | {_term(p.upstream_iou)} | "
            f"{_term(p.gym_voxel_iou)} | {_term(p.gym_original_iou)} | {_term(p.gym_reward)} | "
            f"{_term(p.mean_signed_gap)} | {_term(p.mean_absolute_gap)} |"
        )
    lines.extend(
        [
            "",
            "The first comparison used 30 tasks per model, ten per family.",
            "[First matched comparison](benchcad-vision2code-model-comparison.md)",
            "",
            "| Model | Family | Expansion pairs / useful | Original pairs / useful | "
            "Expansion mean signed / absolute gap | Original mean signed / absolute gap |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    for arm in arms:
        earlier = original[arm.name]
        for name, p in (("All", arm.pairs), *arm.families.items()):
            all_families = name == "All"
            base = earlier.pairs if all_families else earlier.families[name]
            tasks = len(arm.records) if all_families else _EXPANSION_PER_FAMILY
            earlier_tasks = len(earlier.records) if all_families else _PER_FAMILY
            family = name if all_families else f"`{name}`"
            lines.append(
                f"| `{arm.name}` | {family} | {p.records} / {p.useful} of {tasks} | "
                f"{base.records} / {base.useful} of {earlier_tasks} | "
                f"{_term(p.mean_signed_gap)} / {_term(p.mean_absolute_gap)} | "
                f"{_term(base.mean_signed_gap)} / {_term(base.mean_absolute_gap)} |"
            )
    lines.extend(
        [
            "",
            "## Usage and cost",
            "",
            "Parentheses show the number of tasks reporting each measure. Output tokens",
            f"include reasoning tokens. Cost uses the frozen {snapshot.as_of.isoformat()}",
            "Standard rates and excludes probes. The per-pair estimates divide the whole",
            "arm's cost by its pair count and require cost telemetry for all 90 tasks.",
            "[Frozen rates](../../tests/fixtures/benchcad-vision2code/expansion/rates.json)",
            "",
            "| Model | Input tokens | Output tokens | Reasoning tokens | "
            "Estimated cost (records) | Cost / pair | Cost / useful pair |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for arm in arms:
        u = arm.usage
        tasks = len(arm.records)
        lines.append(
            f"| `{arm.name}` | {_token_text(u.inputs, tasks)} | "
            f"{_token_text(u.outputs, tasks)} | {_token_text(u.reasoning, tasks)} | "
            f"{_amount(u.cost_usd)} ({u.cost_records}/{tasks}) | "
            f"{_amount(u.cost_per_pair_usd)} | {_amount(u.cost_per_useful_pair_usd)} |"
        )
    lines.extend(
        [
            "",
            "## Offline reproduction",
            "",
            "The comparison writes all 180 joined rows. A Gym replay uses four workers",
            "and a per-score deadline of 60 s, with the frozen upstream grades.",
            "[Replay commands](../../tools/benchcad/README.md#expanded-model-comparison)",
            "",
            "| Model | Comparison digest | Gym digest |",
            "|---|---|---|",
        ]
    )
    for arm in arms:
        lines.append(f"| `{arm.name}` | `{arm.report['digest']}` | `{arm.report['gym_digest']}` |")
    return "\n".join(lines) + "\n"


def _compare_matched(
    out: Path,
    *,
    replays: Path | None = None,
    frozen: Path | None = None,
    cohort: _Cohort = "matched",
) -> None:
    """Write the cohort comparison, optionally checking its reconstructed replays."""
    expansion = cohort == "expansion"
    if frozen is None:
        frozen = _EXPANSION if expansion else _MATCHED
    capture = _CaptureSummary.model_validate_json((frozen / "capture.json").read_bytes())
    snapshot = None
    if expansion:
        rates = (frozen / "rates.json").read_bytes()
        if _sha(rates) != capture.rates_sha256:
            raise ValueError("frozen rate snapshot hash differs from the expansion capture")
        snapshot = _RateSnapshot.model_validate_json(rates)
    original: dict[str, _Arm] = {}
    with tempfile.TemporaryDirectory() as temporary:
        bundle = Path(temporary) / cohort
        _prepare_matched(bundle, frozen=frozen, cohort=cohort, include_api_arms=True)
        if snapshot is None:
            arms = [_read_arm(arm, bundle, frozen, capture, replays) for arm in _ARMS]
        else:
            arms = [
                _read_arm(
                    arm,
                    bundle,
                    frozen,
                    capture,
                    replays,
                    per_family=_EXPANSION_PER_FAMILY,
                    rates=snapshot.models[arm],
                )
                for arm in _EXPANSION_MODELS
            ]
            earlier = Path(temporary) / "matched"
            _prepare_matched(earlier, include_api_arms=True)
            earlier_capture = _CaptureSummary.model_validate_json(
                (_MATCHED / "capture.json").read_bytes()
            )
            original = {
                arm: _read_arm(arm, earlier, _MATCHED, earlier_capture, None)
                for arm in _EXPANSION_MODELS
            }
    report: dict[str, JsonValue] = {
        "version": 1,
        "records": sum(len(arm.records) for arm in arms),
        "pins": arms[0].report["pins"],
        "arms": [_arm_json(arm, gaps=expansion) for arm in arms],
    }
    if snapshot is None:
        markdown = _markdown(arms)
    else:
        report["cohort"] = "expansion"
        report["rate_snapshot"] = {
            "as_of": snapshot.as_of.isoformat(),
            "sha256": capture.rates_sha256,
        }
        report["original_comparison"] = {
            name: {
                "records": len(arm.records),
                "paired_scored": _pair_json(arm.pairs, gaps=True),
                "families": {
                    family: _pair_json(scores, gaps=True) for family, scores in arm.families.items()
                },
            }
            for name, arm in original.items()
        }
        markdown = _expansion_markdown(arms, original, snapshot)
    report["digest"] = _sha(_json(report).encode("utf-8"))
    out.mkdir(parents=True, exist_ok=False)
    (out / "comparison.json").write_text(_json(report) + "\n", encoding="utf-8")
    (out / "comparison.md").write_text(markdown, encoding="utf-8")
