"""Capture one local Qwen prediction with token telemetry per frozen task (ADR-0036)."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, JsonValue, model_validator

from benchcad._bundle import _by_id, _Frozen, _json, _Record, _sha, _Sha256
from benchcad._generation import _prediction, _prompt_text, _validated_generation_assets
from benchcad._qwen import (
    _DECODING,
    _DEVICE,
    _DTYPE,
    _LICENCE,
    _MODEL,
    _REVISION,
    _RUNTIME,
    _check_telemetry,
    _Generate,
    _Generation,
    _StopReason,
)
from benchcad._qwen_inputs import (
    _MANIFEST_SHA256,
    _PROMPT_SHA256,
    _qwen_manifest,
    _qwen_prompt,
    _QwenArm,
    _QwenCohort,
)

_Worker = tuple[_Generate, Callable[[str], bytes]]


class _QwenTelemetry(_Record):
    generated_tokens: int | None
    stop_reason: _StopReason | None

    @model_validator(mode="after")
    def _check_stop(self) -> Self:
        _check_telemetry(self.generated_tokens, self.stop_reason)
        return self


class _QwenCapture(_Frozen):
    version: Literal[1]
    cohort: _QwenCohort
    arm: _QwenArm
    manifest_sha256: _Sha256
    prompt_sha256: _Sha256
    model: str
    model_revision: str
    licence: str
    runtime: dict[str, str]
    dtype: str
    device: str
    decoding: dict[str, JsonValue]
    predictions_sha256: _Sha256
    telemetry_sha256: _Sha256
    attempted: int = Field(ge=0)
    complete: bool

    @model_validator(mode="after")
    def _check_pins(self) -> Self:
        if (
            self.manifest_sha256 != _MANIFEST_SHA256[self.cohort]
            or self.prompt_sha256 != _PROMPT_SHA256[self.arm]
            or (self.cohort == "confirmation" and self.arm != "compact")
        ):
            raise ValueError("Qwen capture manifest or prompt differs from the frozen inputs")
        if (
            (self.model, self.model_revision, self.licence, self.device, self.dtype)
            != (_MODEL, _REVISION, _LICENCE, _DEVICE, _DTYPE)
            or self.runtime != _RUNTIME
            or _json(self.decoding) != _json(dict(_DECODING))
        ):
            raise ValueError("Qwen capture model or runtime differs from the pilot pins")
        return self


def _capture_qwen(
    bundle: Path,
    out: Path,
    *,
    arm: _QwenArm,
    worker: AbstractContextManager[_Worker],
    decision: Path | None = None,
) -> None:
    """Capture each task once in a new directory and retain rows on worker failure."""
    manifest_bytes = (bundle / "manifest.json").read_bytes()
    cohort, manifest = _qwen_manifest(manifest_bytes)
    if cohort == "confirmation":
        if arm != "compact":
            raise ValueError("Qwen confirmation requires the compact prompt")
        from benchcad._qwen_comparison import _verify_probe

        _verify_probe(decision)
    elif decision is not None:
        raise ValueError("Qwen probe capture does not take a confirmation decision")

    tasks = _by_id(manifest.tasks, "manifest")
    renders, _ = _validated_generation_assets(bundle, tasks)
    system, user = _qwen_prompt(arm)
    prompt = _prompt_text(system, user)

    out.mkdir(parents=True, exist_ok=False)
    (out / "manifest.json").write_bytes(manifest_bytes)
    prediction_path = out / "predictions.jsonl"
    telemetry_path = out / "telemetry.jsonl"
    attempted = 0
    complete = False
    with (
        prediction_path.open("x", encoding="utf-8", newline="\n") as predictions,
        telemetry_path.open("x", encoding="utf-8", newline="\n") as telemetry,
    ):
        try:
            with worker as (generate, extract):
                for record_id in sorted(tasks):
                    error: OSError | RuntimeError | ValueError | None = None
                    try:
                        generation = generate(system, user, renders[record_id])
                    except (OSError, RuntimeError, ValueError) as exc:
                        generation = _Generation(None, None, None)
                        error = exc
                    prediction = _prediction(
                        tasks[record_id], prompt, generation.raw_response, extract
                    )
                    observed = _QwenTelemetry(
                        record_id=record_id,
                        generated_tokens=generation.generated_tokens,
                        stop_reason=generation.stop_reason,
                    )
                    predictions.write(prediction.model_dump_json() + "\n")
                    telemetry.write(observed.model_dump_json() + "\n")
                    predictions.flush()
                    telemetry.flush()
                    attempted += 1
                    if error is not None:
                        raise error
            complete = True
        finally:
            summary = _QwenCapture(
                version=1,
                cohort=cohort,
                arm=arm,
                manifest_sha256=_sha(manifest_bytes),
                prompt_sha256=_sha(prompt.encode("utf-8")),
                model=_MODEL,
                model_revision=_REVISION,
                licence=_LICENCE,
                runtime=dict(_RUNTIME),
                dtype=_DTYPE,
                device=_DEVICE,
                decoding=dict(_DECODING),
                predictions_sha256=_sha(prediction_path.read_bytes()),
                telemetry_sha256=_sha(telemetry_path.read_bytes()),
                attempted=attempted,
                complete=complete,
            )
            (out / "capture.json").write_text(summary.model_dump_json() + "\n", encoding="utf-8")
