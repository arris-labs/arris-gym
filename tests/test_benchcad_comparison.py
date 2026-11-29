"""The matched comparison checks every input and counts every grade and generation."""

from __future__ import annotations

import gzip
import json
import subprocess
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

import pytest

from arris_gym.rescore import RescoreTable
from benchcad._bundle import UpstreamGrade, _load, _sha
from benchcad._capture import _CaptureRow
from benchcad._comparison import _api_generation, _Generation, _join, _pairs, _usage
from benchcad._matched import _MATCHED, _prepare_matched
from benchcad._replay import _report

_ROOT = Path(__file__).resolve().parents[1]


def test_matched_command_regenerates_the_report(tmp_path: Path) -> None:
    out = tmp_path / "comparison"
    subprocess.run(
        [sys.executable, "tools/benchcad/vision2code.py", "compare-matched", "--out", str(out)],
        cwd=_ROOT,
        check=True,
        capture_output=True,
    )
    report = json.loads((out / "comparison.json").read_bytes())
    assert report["records"] == 180
    assert report["digest"] == "2df4c2839c70ead6e5d634b4059534a7cda0ea74cb7675d21886ca0af619ec96"
    expected = [
        ("qwen", 0, 0, 0),
        ("bonsai", 10, 0, 0),
        ("gpt-6-luna", 29, 9, 3),
        ("gpt-6.1-terra", 30, 14, 13),
        ("gpt-6.2-sol", 30, 4, 4),
        ("gpt-6.2-astra", 30, 12, 11),
    ]
    tasks = json.loads((_MATCHED / "manifest.json").read_bytes())["tasks"]
    for arm, (name, scored, paired, useful) in zip(report["arms"], expected, strict=True):
        rows = arm["rows"]
        assert arm["arm"] == name
        assert [row["task"] for row in rows] == tasks
        assert Counter(row["task"]["family"] for row in rows) == {
            "lobed_knob": 10,
            "phone_stand": 10,
            "venturi_tube": 10,
        }
        assert arm["aggregates"]["upstream_outcomes"]["scored"] == scored
        assert arm["paired_scored"]["records"] == paired == sum(row["paired"] for row in rows)
        assert arm["paired_scored"]["useful"] == useful == sum(row["useful_pair"] for row in rows)
        assert sum(arm["aggregates"]["gym_score_statuses"].values()) == 30
        for row in rows:
            assert row["gym"]["name"] == row["task"]["record_id"]
            assert row["gym"]["step_sha256"] == row["task"]["step_sha256"]
            if row["prediction_outcome"] == "program":
                assert row["gym"]["program_sha256"] == row["prediction"]["program_sha256"]
    api_cost = sum(Decimal(arm["usage"]["cost_usd"]) for arm in report["arms"][2:])
    assert api_cost == Decimal("0.9658830")
    assert (out / "comparison.md").read_bytes() == (
        _ROOT / "docs/reports/benchcad-vision2code-model-comparison.md"
    ).read_bytes()


def test_matched_command_rejects_a_valid_gym_table_from_a_different_arm(tmp_path: Path) -> None:
    replays = tmp_path / "replays"
    qwen = replays / "qwen"
    qwen.mkdir(parents=True)
    bonsai = gzip.decompress((_MATCHED / "bonsai/rescore.json.gz").read_bytes())
    (qwen / "rescore.json").write_bytes(bonsai)
    out = tmp_path / "comparison"
    result = subprocess.run(
        [
            sys.executable,
            "tools/benchcad/vision2code.py",
            "compare-matched",
            "--replays",
            str(replays),
            "--out",
            str(out),
        ],
        cwd=_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    assert "Gym replay digest differs from the frozen table for qwen" in result.stderr
    assert not out.exists()


def test_matched_counts_missing_and_partial_output_and_requires_complete_usage(
    tmp_path: Path,
) -> None:
    bundle = tmp_path / "bundle"
    _prepare_matched(bundle, include_api_arms=True)
    model = "gpt-6.1-terra"
    pins, captured = _load(bundle / model)
    table = RescoreTable.from_json(
        gzip.decompress((_MATCHED / model / "rescore.json.gz").read_bytes()).decode()
    )
    valid = next(
        row
        for row in table.rows
        if row.score.field is not None and captured[row.name].upstream.iou > 0
    )
    task = captured[valid.name].task
    prediction = captured[valid.name].prediction
    assert prediction is not None
    partial = _CaptureRow.model_validate(
        {
            "record_id": task.record_id,
            "source": task.source,
            "licence": task.licence,
            "target_sha256": task.target_sha256,
            "attempt": {
                "request": {
                    "model": model,
                    "request_sha256": "0" * 64,
                    "render_sha256": task.render_sha256,
                },
                "response": {
                    "model": model,
                    "service_tier": "default",
                    "status": "incomplete",
                    "incomplete_details": {"reason": "max_output_tokens"},
                    "usage": {
                        "input_tokens": 10,
                        "output_tokens": 20,
                        "total_tokens": 30,
                        "input_tokens_details": {"cached_tokens": 2, "cache_write_tokens": 4},
                        "output_tokens_details": {"reasoning_tokens": 12},
                    },
                    "output": (
                        {
                            "type": "message",
                            "role": "assistant",
                            "content": ({"type": "output_text", "text": prediction.raw_response},),
                        },
                    ),
                },
            },
        }
    )
    generation = _api_generation(partial, model)
    assert generation.outcome == "incomplete"
    assert generation.incomplete_reason == "max_output_tokens"
    assert generation.reasoning_tokens == 12
    assert generation.estimated_cost_usd == Decimal("0.0001091")

    attempt = partial.attempt
    assert attempt is not None
    response = attempt.response
    assert response is not None
    telemetry = response.usage
    assert telemetry is not None
    unknown_cache = telemetry.model_copy(update={"input_tokens_details": None})
    incomplete = response.model_copy(update={"usage": unknown_cache})
    incomplete_attempt = attempt.model_copy(update={"response": incomplete})
    incomplete_telemetry = _api_generation(
        partial.model_copy(update={"attempt": incomplete_attempt}), model
    )
    assert incomplete_telemetry.input_tokens == 10
    assert incomplete_telemetry.estimated_cost_usd is None

    other = next(row for row in table.rows if row.score.field is None)
    missing = captured[other.name].model_copy(
        update={"prediction": None, "upstream": UpstreamGrade(outcome="missing", iou=0)}
    )
    empty_program = other.model_copy(update={"program_sha256": _sha(b"")})
    inputs = dict(sorted({valid.name: captured[valid.name], other.name: missing}.items()))
    scores = RescoreTable.of([valid, empty_program])
    usage = {valid.name: generation, other.name: _Generation()}
    rows = _join(model, inputs, scores, usage)
    pairs = _pairs(rows)
    assert len(rows) == 2
    assert pairs.records == pairs.useful == 1
    aggregates = _report(pins, inputs, scores)["aggregates"]
    assert isinstance(aggregates, dict)
    assert aggregates["records"] == 2
    assert aggregates["upstream_mean_voxel_iou_all"] == captured[valid.name].upstream.iou / 2
    outcomes = aggregates["prediction_outcomes"]
    assert isinstance(outcomes, dict)
    assert outcomes["missing"] == 1
    summary = _usage(rows, pairs)
    assert summary.inputs.tokens == 10
    assert summary.inputs.records == summary.cost_records == 1
    assert summary.cost_usd is None
    assert summary.cost_per_pair_usd is None
    assert summary.cost_per_useful_pair_usd is None

    with pytest.raises(ValueError, match="matched Gym input differs"):
        _join(model, inputs, RescoreTable.of([valid, other]), usage)

    scored_zero = captured[valid.name].model_copy(
        update={"upstream": UpstreamGrade(outcome="scored", iou=0)}
    )
    rows = _join(
        model, {valid.name: scored_zero}, RescoreTable.of([valid]), {valid.name: generation}
    )
    pairs = _pairs(rows)
    assert pairs.records == 1
    assert pairs.useful == 0
    assert pairs.upstream_iou == 0
    assert _usage(rows, pairs).cost_per_pair_usd == generation.estimated_cost_usd
    assert _usage(rows, pairs).cost_per_useful_pair_usd is None

    assert valid.score.field is not None
    gym_zero = valid.model_copy(
        update={
            "score": valid.score.model_copy(
                update={"field": valid.score.field.model_copy(update={"voxel_iou_64": 0.0})}
            )
        }
    )
    rows = _join(
        model,
        {valid.name: captured[valid.name]},
        RescoreTable.of([gym_zero]),
        {valid.name: generation},
    )
    pairs = _pairs(rows)
    assert pairs.records == 1
    assert pairs.useful == 0
    assert pairs.gym_voxel_iou == 0

    rows = _join(
        model, {other.name: missing}, RescoreTable.of([empty_program]), {other.name: generation}
    )
    pairs = _pairs(rows)
    assert pairs.records == 0
    assert pairs.gym_voxel_iou is None
    assert _usage(rows, pairs).cost_usd == generation.estimated_cost_usd
    assert _usage(rows, pairs).cost_per_pair_usd is None
