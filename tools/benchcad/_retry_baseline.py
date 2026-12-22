"""Fresh offline baseline and eligibility for the Vision2Code retry arms (ADR-0057)."""

from __future__ import annotations

import json
import tempfile
from collections import Counter
from pathlib import Path

from pydantic import JsonValue

from arris_gym.rescore import RescoreRow, RescoreTable, Stage, rescore
from arris_gym.sandbox import Status
from benchcad._budget import _EXPANSION_MODELS
from benchcad._bundle import _Frozen, _Input, _json, _load, _Pins, _Sha256
from benchcad._capture import _LICENCE as _PREDICTION_LICENCE
from benchcad._comparison import _grade_pairs
from benchcad._grading import _stage_api_arms
from benchcad._matched import _EXPANSION, _FIXTURES, _MATCHED, _PILOT, _Cohort, _stage_matched
from benchcad._replay import _entry, _report
from benchcad._responses import _MODELS

_RETRIES = _FIXTURES / "retries"
_PIN_REPLAY_GYM_VERSIONS = {"0.14.0": "0.3.1.dev0", "0.15.0": "0.6.0.dev0"}
_WORKERS = 4
_SCORE_TIMEOUT = 60.0
_ARMS: dict[_Cohort, tuple[Path, tuple[str, ...]]] = {
    "matched": (_MATCHED, _MODELS),
    "expansion": (_EXPANSION, _EXPANSION_MODELS),
}
_SOURCE = "BenchCAD/BenchCAD"
_LICENCE = "CC-BY-4.0"


class _ProgramDiagnostic(_Frozen):
    status: Status
    message: str
    refusal_kind: str | None
    entities: tuple[str, ...]


class _Eligible(_Frozen):
    cohort: _Cohort
    original_model: str
    record_id: str
    source: str
    licence: str
    program_sha256: _Sha256
    prompt_sha256: _Sha256
    render_sha256: _Sha256
    target_sha256: _Sha256
    diagnostic: _ProgramDiagnostic


def _eligible(data: _Input, row: RescoreRow, cohort: _Cohort, model: str) -> _Eligible | None:
    if data._prediction_outcome() != "program" or row.stage is not Stage.PROGRAM:
        return None
    prediction = data.prediction
    assert prediction is not None
    assert prediction.program_sha256 is not None
    if row.program_sha256 != prediction.program_sha256:
        raise ValueError(f"program identity differs for {cohort}/{model}/{row.name}")
    refusal = row.program_refusal
    return _Eligible(
        cohort=cohort,
        original_model=model,
        record_id=row.name,
        source=data.task.source,
        licence=data.task.licence,
        program_sha256=prediction.program_sha256,
        prompt_sha256=prediction.prompt_sha256,
        render_sha256=data.task.render_sha256,
        target_sha256=data.task.target_sha256,
        diagnostic=_ProgramDiagnostic(
            status=row.program_status,
            message=row.score.message,
            refusal_kind=None if refusal is None else refusal.kind,
            entities=() if refusal is None else refusal.entities,
        ),
    )


def _check_inputs(inputs: dict[str, _Input]) -> None:
    for name, data in inputs.items():
        prediction = data.prediction
        if (
            (data.task.source, data.task.licence) != (_SOURCE, _LICENCE)
            or prediction is None
            or prediction.licence != _PREDICTION_LICENCE
        ):
            raise ValueError(f"original prediction or attribution differs at {name}")


def _check_replay(arm: str, pins: _Pins, inputs: dict[str, _Input], table: RescoreTable) -> None:
    arris_versions = {row.versions.arris for row in table.rows}
    if len(arris_versions) != 1 or any(row.score.versions != row.versions for row in table.rows):
        raise ValueError(f"fresh replay has inconsistent software versions for {arm}")
    (arris_pin,) = arris_versions
    gym_version = _PIN_REPLAY_GYM_VERSIONS.get(arris_pin)
    if gym_version is None:
        raise ValueError(f"no frozen Vision2Code replay for arris {arris_pin}")
    expected = json.loads((_FIXTURES / f"arris-{arris_pin}/replay.json").read_bytes())[arm]
    # The historical comparison hashes the Gym package label in each row.
    # Check that payload under its original label, retaining all other versions.
    historical = RescoreTable.of(
        [
            row.model_copy(
                update={
                    "versions": row.versions.model_copy(update={"arris_gym": gym_version}),
                    "score": row.score.model_copy(
                        update={
                            "versions": row.score.versions.model_copy(
                                update={"arris_gym": gym_version}
                            )
                        }
                    ),
                }
            )
            for row in table.rows
        ]
    )
    report = _report(pins, inputs, historical)
    pairs = _grade_pairs([(inputs[row.name].upstream, row) for row in table.rows])
    summary = {
        "comparison_digest": report["digest"],
        "gym_digest": table.digest,
        "gym_timeouts": [timeout.model_dump(mode="json") for timeout in table.timed_out],
        "mean_reward_all": table.mean_reward,
        "paired": pairs.records,
        "useful": pairs.useful,
    }
    if (
        table.programs != expected["records"]
        or Counter(row.program_status.value for row in table.rows) != expected["statuses"]["after"]
        or summary != expected["after"]
    ):
        raise ValueError(
            f"fresh replay differs from arris {arris_pin} evidence for {arm}: {summary}"
        )


def _stage_originals(staging: Path) -> dict[tuple[_Cohort, str], tuple[_Pins, dict[str, _Input]]]:
    loaded = {}
    for cohort, (frozen, models) in _ARMS.items():
        bundle = staging / cohort
        _stage_matched(bundle, _PILOT, frozen, cohort, controls=False)
        _stage_api_arms(bundle, bundle, frozen, models=models)
        for model in models:
            pins, inputs = _load(bundle / model)
            _check_inputs(inputs)
            loaded[cohort, model] = pins, inputs
    (staging / "eligibility.json").write_bytes((_RETRIES / "eligibility.json").read_bytes())
    return loaded


def _prepare_retries(out: Path) -> None:
    """Materialize the verified API inputs, replay them and retain the eligible rows."""
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise FileExistsError(out)
    with tempfile.TemporaryDirectory(dir=out.parent) as temporary:
        staging = Path(temporary) / "base"
        loaded = _stage_originals(staging)

        eligible: list[JsonValue] = []
        for (cohort, model), (pins, inputs) in loaded.items():
            table = rescore(
                [_entry(data) for data in inputs.values()],
                workers=_WORKERS,
                score_timeout=_SCORE_TIMEOUT,
            )
            arm = staging / cohort / model
            (arm / "rescore.json").write_text(table.to_json() + "\n", encoding="utf-8")
            _check_replay(f"{cohort}/{model}", pins, inputs, table)
            for row in table.rows:
                if item := _eligible(inputs[row.name], row, cohort, model):
                    eligible.append(item.model_dump(mode="json"))
            print(f"{cohort}/{model}: {table.programs} verified original rows", flush=True)

        data = _json({"eligible": eligible}) + "\n"
        frozen_eligibility = _RETRIES / "eligibility.json"
        if data != frozen_eligibility.read_text(encoding="utf-8"):
            raise ValueError("fresh worker diagnostics differ from frozen eligibility")
        out.mkdir(exist_ok=False)
        staging.replace(out)
        print(f"{len(eligible)} eligible originals")
