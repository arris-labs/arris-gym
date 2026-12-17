#!/usr/bin/env python3
"""Freeze and grade original CAD-Recode predictions from the validation clouds."""

from __future__ import annotations

import argparse
import base64
import fcntl
import math
import os
import platform
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable, Collection, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import AbstractContextManager, ExitStack, contextmanager
from pathlib import Path
from statistics import median
from typing import Literal

from pydantic import Base64Bytes, BaseModel, ConfigDict, Field, JsonValue

import cadrecode_references as references
import oracle_run
from _cadrecode_capture import (
    PredictionMeshCapture,
    ReferenceMesh,
    Sha256,
    Stage,
    parse_prediction_mesh,
    prediction_mesh_spec,
)
from _cadrecode_metrics import _V1_RECIPE_ID, MeshGrade, MeshRecipe, grade_meshes
from _cadrecode_sampling import CADRECODE_CLOUD_RECIPE, CloudSamplingRecipe, CloudTransform
from arris_gym.census import cadrecode
from arris_gym.reward import IouRoute, score
from arris_gym.reward._scoring import DEFAULT_SCORE_TIMEOUT
from arris_gym.sandbox import (
    ArrisRefusal,
    BodyRef,
    ExecResult,
    Measures,
    Sandbox,
    SandboxUnavailable,
    Status,
    Versions,
)
from arris_gym.sandbox._body import TransformJob
from arris_gym.sandbox._run import (
    DEFAULT_MEMORY,
    DEFAULT_TIMEOUT,
    Verdict,
    check_timeout,
    current_versions,
    transform_body,
)
from arris_gym.sandbox._zygote import Zygote

_INFERENCE = Path(__file__).resolve().with_name("cadrecode_inference")
_CONFIG = ConfigDict(frozen=True, extra="forbid")
_CAPTURE_PROGRESS = 25  # report progress after this many additional records
type _Decode = Callable[[bytes], bytes]
type _CaptureStatus = Literal[
    "ok",
    "empty",
    "truncated",
    "invalid_response",
    "decoder_error",
    "input_unavailable",
    "reserved",
    "interrupted",
]


class _Source(BaseModel):
    model_config = _CONFIG

    repository: str
    revision: str


class _Snapshot(_Source):
    files: dict[str, Sha256]


class _Demo(_Source):
    sha256: Sha256


class _Settings(BaseModel):
    model_config = _CONFIG

    checkpoint: _Snapshot
    tokenizer: _Snapshot
    demo: _Demo
    seed: int
    cloud_points: int
    pad_token: str
    start_token: str
    end_token: str
    max_new_tokens: int
    do_sample: Literal[False]
    num_beams: Literal[1]
    attention: str
    decoder_dtype: Literal["bfloat16"]
    point_encoder_dtype: Literal["float32"]
    device: str


class _Pins(BaseModel):
    model_config = _CONFIG

    reference_manifest_sha256: Sha256
    inference_lock_sha256: Sha256
    inference_worker_sha256: Sha256
    settings: _Settings


class _Input(BaseModel):
    model_config = _CONFIG

    stem: references.Stem
    source: str = cadrecode.REPO
    config: str = cadrecode.CONFIG
    revision: str = cadrecode.REVISION
    licence: Literal["CC-BY-NC-4.0"] = cadrecode.LICENCE
    attribution: str = references._ATTRIBUTION
    cloud_sha256: Sha256 | None = None
    transform: CloudTransform | None = None
    cloud_failure: str | None = None


class Prediction(BaseModel):
    """One attributed attempt and its exact response and program bytes or capture failure."""

    model_config = _CONFIG

    input: _Input
    status: _CaptureStatus
    attempts: Literal[0, 1]
    raw: Base64Bytes | None = None
    raw_sha256: Sha256 | None = None
    program: Base64Bytes | None = None
    program_sha256: Sha256 | None = None
    message: str = ""


class PredictionManifest(BaseModel):
    """Capture pins and verified records in canonical stem order, including failures."""

    model_config = _CONFIG

    version: Literal[1] = 1
    corpus_programs: int
    licence: Literal["CC-BY-NC-4.0"] = cadrecode.LICENCE
    licence_url: str = references._LICENCE_URL
    attribution: str = references._ATTRIBUTION
    pins: _Pins
    rows: tuple[Prediction, ...]


class MeshRow(BaseModel):
    """The frozen oracle and mesh outcomes bound to a single CAD-Recode prediction."""

    model_config = _CONFIG

    input: _Input
    capture_status: _CaptureStatus
    raw_sha256: Sha256 | None
    program_sha256: Sha256 | None
    reference_mesh_sha256: Sha256 | None
    oracle: PredictionMeshCapture[references.Artifact] | None


class MeshManifest(BaseModel):
    """Attribution, pins and ordered mesh records, including failed and missing jobs."""

    model_config = _CONFIG

    version: Literal[1] = 1
    corpus_programs: int
    licence: Literal["CC-BY-NC-4.0"] = cadrecode.LICENCE
    licence_url: str = references._LICENCE_URL
    attribution: str = references._ATTRIBUTION
    reference_manifest_sha256: Sha256
    prediction_manifest_sha256: Sha256
    oracle_lock_sha256: Sha256
    oracle_worker_sha256: Sha256
    recipe: MeshRecipe
    rows: tuple[MeshRow, ...]


class _GymOutcome(BaseModel):
    model_config = _CONFIG

    status: Status
    message: str
    body_sha256: Sha256 | None
    measures: Measures | None
    refusal: ArrisRefusal | None
    violations: tuple[str, ...]


class _GymScore(BaseModel):
    model_config = _CONFIG

    status: Status
    message: str
    iou: float | None
    iou_route: IouRoute | None
    reward: float
    reward_version: int


class _GymGrade(BaseModel):
    model_config = _CONFIG

    input: _Input
    program_sha256: Sha256 | None
    versions: Versions
    reference: references._ReferenceCheck
    execution: _GymOutcome | None = None
    alignment: _GymOutcome | None = None
    score: _GymScore | None = None
    timings: dict[str, float] = Field(exclude=True)
    target_message: str | None = Field(exclude=True)


class _ReplayRow(BaseModel):
    model_config = _CONFIG

    capture_status: _CaptureStatus
    capture_attempts: Literal[0, 1]
    capture_message: str
    raw_sha256: Sha256 | None
    oracle: PredictionMeshCapture[references.Artifact] | None
    mesh: MeshGrade
    gym: _GymGrade

    @property
    def input_status(self) -> str:
        return self.gym.reference.capture.cloud.status

    @property
    def gym_iou(self) -> float | None:
        score = self.gym.score
        return score.iou if score is not None and score.status is Status.OK else None


class _ReplaySettings(BaseModel):
    model_config = _CONFIG

    target_timeout: float = DEFAULT_TIMEOUT
    program_timeout: float = DEFAULT_TIMEOUT
    alignment_timeout: float = DEFAULT_TIMEOUT
    score_timeout: float = DEFAULT_SCORE_TIMEOUT
    workers: int = Field(default=1, strict=True, gt=0)


class _DecodeFailure(Exception):
    """A decoder error for a single cloud; the decoder can accept another cloud."""


class _WorkerResponse(BaseModel):
    model_config = _CONFIG

    raw: Base64Bytes | None = None
    error: str | None = None


def _raw_prediction(raw: bytes, identity: _Input, settings: _Settings) -> Prediction:
    def finish(status: _CaptureStatus, program: bytes | None = None) -> Prediction:
        return Prediction(
            input=identity,
            status=status,
            attempts=1,
            raw=base64.b64encode(raw),
            raw_sha256=references._sha(raw),
            program=base64.b64encode(program) if program is not None else None,
            program_sha256=references._sha(program) if program is not None else None,
        )

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return finish("invalid_response")
    if not text.strip():
        return finish("empty")
    prefix = settings.pad_token * settings.cloud_points + settings.start_token
    if not text.startswith(prefix):
        return finish("invalid_response")
    program_text, terminator, trailing = text[len(prefix) :].partition(settings.end_token)
    if not terminator:
        return finish("truncated")
    if trailing:
        return finish("invalid_response")
    if not program_text.strip():
        return finish("empty")
    return finish("ok", program_text.encode("utf-8"))


def _pins(bundle: Path) -> _Pins:
    settings = _Settings.model_validate_json((_INFERENCE / "settings.json").read_bytes())
    cloud = CADRECODE_CLOUD_RECIPE
    if (settings.cloud_points, settings.demo.revision, settings.demo.sha256) != (
        cloud.shape[0],
        cloud.demo_revision,
        cloud.demo_sha256,
    ):
        raise ValueError("the decoder settings differ from the ADR-0051 cloud recipe")
    return _Pins(
        reference_manifest_sha256=references._sha((bundle / "manifest.json").read_bytes()),
        inference_lock_sha256=references._sha((_INFERENCE / "uv.lock").read_bytes()),
        inference_worker_sha256=references._sha((_INFERENCE / "worker.py").read_bytes()),
        settings=settings,
    )


def _inputs(
    bundle: Path, c2: Path, pins: _Pins
) -> tuple[dict[str, _Input], dict[str, bytes], dict[str, references.CaptureRecord]]:
    c2_index = references.read_c2(c2)
    captures = references._read_manifest(bundle, c2_index)
    identities: dict[str, _Input] = {}
    clouds: dict[str, bytes] = {}
    for stem, row in captures.items():
        measures = c2_index[stem].oracle.measures
        assert measures is not None
        payload = references._verify_cloud(bundle, row, measures.solids)
        cloud = row.cloud.payload
        if cloud is None:
            identities[stem] = _Input(stem=stem, cloud_failure=row.cloud.message)
            continue
        assert payload is not None
        identities[stem] = _Input(
            stem=stem, cloud_sha256=cloud.artifact.sha256, transform=cloud.transform
        )
        clouds[stem] = payload
    if pins.reference_manifest_sha256 != references._sha((bundle / "manifest.json").read_bytes()):
        raise ValueError("the reference manifest changed while checking the model clouds")
    return identities, clouds, captures


def _manifest_bytes(manifest: PredictionManifest | MeshManifest) -> bytes:
    return (manifest.model_dump_json() + "\n").encode("utf-8")


def _read_predictions(path: Path, pins: _Pins, inputs: dict[str, _Input]) -> dict[str, Prediction]:
    data = path.read_bytes()
    manifest = PredictionManifest.model_validate_json(data)
    if (
        manifest.pins != pins
        or manifest.corpus_programs != len(inputs)
        or manifest.attribution != references._ATTRIBUTION
        or manifest.licence_url != references._LICENCE_URL
    ):
        raise ValueError("the prediction manifest differs from the reference or inference pins")
    if _manifest_bytes(manifest) != data:
        raise ValueError("the prediction manifest must use canonical bytes")
    rows = references._index(manifest.rows, lambda row: row.input.stem, "prediction manifest")
    if list(rows) != sorted(rows):
        raise ValueError("the prediction manifest must use canonical stem order")
    for stem, row in rows.items():
        if row.input != inputs.get(stem):
            raise ValueError(f"{stem}: prediction identity differs from the frozen input")
        if row.input.cloud_failure is not None:
            expected = Prediction(
                input=row.input,
                status="input_unavailable",
                attempts=0,
                message=row.input.cloud_failure,
            )
        elif row.raw is not None:
            expected = _raw_prediction(row.raw, row.input, pins.settings)
        elif row.status == "decoder_error" and row.message:
            expected = Prediction(
                input=row.input, status=row.status, attempts=1, message=row.message
            )
        elif row.status in ("reserved", "interrupted"):
            expected = Prediction(input=row.input, status=row.status, attempts=1)
        else:
            raise ValueError(f"{stem}: missing prediction response")
        if row != expected:
            raise ValueError(f"{stem}: prediction outcome differs from its stored bytes")
    return rows


def _selected_stems(stems: Sequence[str], inputs: Collection[str]) -> list[str]:
    requested = set(stems)
    if len(stems) != len(requested) or requested.difference(inputs):
        raise ValueError("each --stem must identify a distinct C2 validation stem")
    return sorted(requested or inputs)


@contextmanager
def _locked(out: Path) -> Iterator[None]:
    out.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(descriptor)


def capture(
    bundle: Path,
    c2: Path,
    out: Path,
    *,
    decoder: AbstractContextManager[_Decode],
    stems: Sequence[str] = (),
) -> PredictionManifest:
    """Verify all inputs, then make one attempt per selected stem and resume verified records."""
    bundle = bundle.resolve()
    pins = _pins(bundle)
    inputs, clouds, _ = _inputs(bundle, c2, pins)
    selected = _selected_stems(stems, inputs)
    path = out / "manifest.json"

    with _locked(out), ExitStack() as stack:
        rows = _read_predictions(path, pins, inputs) if path.exists() else {}

        def manifest() -> PredictionManifest:
            return PredictionManifest(
                corpus_programs=len(inputs),
                pins=pins,
                rows=tuple(rows[stem] for stem in sorted(rows)),
            )

        def publish() -> None:
            references._write_atomic(path, _manifest_bytes(manifest()))

        for stem, row in rows.items():
            if row.status == "reserved":
                rows[stem] = Prediction(input=row.input, status="interrupted", attempts=1)
                publish()
        decode = None
        initial_count = len(rows)
        for stem in selected:
            if stem in rows:
                continue
            identity = inputs[stem]
            if identity.cloud_failure is not None:
                rows[stem] = Prediction(
                    input=identity,
                    status="input_unavailable",
                    attempts=0,
                    message=identity.cloud_failure,
                )
            else:
                if decode is None:
                    decode = stack.enter_context(decoder)
                rows[stem] = Prediction(input=identity, status="reserved", attempts=1)
                publish()
                try:
                    raw = decode(clouds[stem])
                except _DecodeFailure as exc:
                    rows[stem] = Prediction(
                        input=identity, status="decoder_error", attempts=1, message=str(exc)
                    )
                else:
                    rows[stem] = _raw_prediction(raw, identity, pins.settings)
            publish()
            if (len(rows) - initial_count) % _CAPTURE_PROGRESS == 0:
                print(f"captured {len(rows)}/{len(inputs)} stems", file=sys.stderr, flush=True)
        return manifest()


def _mesh_row(
    prediction: Prediction,
    reference: references.CaptureRecord,
    oracle: PredictionMeshCapture[references.Artifact] | None,
) -> MeshRow:
    if (oracle is None) != (prediction.program is None):
        raise ValueError(f"{prediction.input.stem}: oracle outcome contradicts prediction capture")
    if oracle is not None and oracle.program_sha256 != prediction.program_sha256:
        raise ValueError(
            f"{prediction.input.stem}: oracle program differs from the frozen prediction"
        )
    if oracle is not None and oracle.versions is not None and reference.versions is not None:
        actual = oracle.versions
        pinned = reference.versions
        if (actual.cadquery, actual.ocp) != (pinned.cadquery, pinned.ocp):
            raise ValueError(
                f"{prediction.input.stem}: prediction mesh oracle versions differ from C2"
            )
    artifact = reference.mesh.payload
    return MeshRow(
        input=prediction.input,
        capture_status=prediction.status,
        raw_sha256=prediction.raw_sha256,
        program_sha256=prediction.program_sha256,
        reference_mesh_sha256=artifact.sha256 if artifact is not None else None,
        oracle=oracle,
    )


def _mesh_manifest(
    pins: _Pins, predictions: dict[str, Prediction], rows: tuple[MeshRow, ...]
) -> MeshManifest:
    prediction_manifest = PredictionManifest(
        corpus_programs=len(predictions),
        pins=pins,
        rows=tuple(predictions[stem] for stem in sorted(predictions)),
    )
    return MeshManifest(
        corpus_programs=len(predictions),
        reference_manifest_sha256=pins.reference_manifest_sha256,
        prediction_manifest_sha256=references._sha(_manifest_bytes(prediction_manifest)),
        oracle_lock_sha256=references._sha((oracle_run.ORACLE / "uv.lock").read_bytes()),
        oracle_worker_sha256=references._sha(oracle_run.WORKER.read_bytes()),
        # The capture pins the original recipe. Offline grading records its own recipe.
        recipe=MeshRecipe(id=_V1_RECIPE_ID),
        rows=rows,
    )


def _verified_predictions(
    bundle: Path, c2: Path, directory: Path
) -> tuple[_Pins, dict[str, _Input], dict[str, references.CaptureRecord], dict[str, Prediction]]:
    pins = _pins(bundle)
    inputs, _, captures = _inputs(bundle, c2, pins)
    predictions = _read_predictions(directory / "manifest.json", pins, inputs)
    references._check_stems(predictions, inputs, "prediction manifest")
    if any(row.status == "reserved" for row in predictions.values()):
        raise ValueError("the prediction manifest contains an unfinished reservation")
    return pins, inputs, captures, predictions


def _capture_prediction_mesh(
    oracle: oracle_run.OracleZygote,
    out: Path,
    stem: str,
    program: bytes,
    *,
    timeout: float,
) -> PredictionMeshCapture[references.Artifact]:
    text = program.decode("utf-8")
    outcome = oracle.run(text, timeout=timeout)
    result = parse_prediction_mesh(outcome, text, timeout=timeout)
    return PredictionMeshCapture[references.Artifact](
        status=result.status,
        message=result.message,
        program_sha256=result.program_sha256,
        versions=result.versions,
        solids=result.solids,
        mesh=references._mesh_artifact(out, stem, result.mesh),
    )


def capture_meshes(
    bundle: Path,
    c2: Path,
    predictions: Path,
    out: Path,
    *,
    stems: Sequence[str] = (),
    timeout: float = oracle_run.DEFAULT_TIMEOUT,
) -> MeshManifest:
    """Verify all prediction identities, then capture each selected program in an oracle worker."""
    if not math.isfinite(timeout) or timeout <= 0.0:
        raise ValueError("the oracle timeout must be finite and positive")
    pins, inputs, captures, programs = _verified_predictions(bundle.resolve(), c2, predictions)
    selected = _selected_stems(stems, inputs)
    rows = []
    with (
        _locked(out),
        Zygote() as zygote,
        oracle_run.OracleZygote(zygote, prediction_mesh_spec()) as oracle,
    ):
        for stem in selected:
            program = programs[stem].program
            frozen = None
            if program is not None:
                frozen = _capture_prediction_mesh(oracle, out, stem, program, timeout=timeout)
            rows.append(_mesh_row(programs[stem], captures[stem], frozen))
            if len(rows) % _CAPTURE_PROGRESS == 0:
                print(
                    f"captured {len(rows)}/{len(selected)} mesh rows", file=sys.stderr, flush=True
                )
        manifest = _mesh_manifest(pins, programs, tuple(rows))
        references._write_atomic(out / "manifest.json", _manifest_bytes(manifest))
    return manifest


def _read_mesh_stage(
    directory: Path, stem: str, stage: Stage[references.Artifact], solids: int | None
) -> Stage[ReferenceMesh]:
    if stage.payload is None:
        return Stage(status=stage.status, message=stage.message)
    payload = references._read_payload(directory, stem, "meshes", "json", stage.payload)
    mesh = ReferenceMesh.model_validate_json(payload)
    if len(mesh.solids) != solids:
        raise ValueError(f"{stem}: mesh material piece count differs from the capture")
    return Stage(status="ok", payload=mesh)


def _read_meshes(
    directory: Path,
    pins: _Pins,
    predictions: dict[str, Prediction],
    captures: dict[str, references.CaptureRecord],
    *,
    expected: Sequence[str],
) -> dict[str, MeshRow]:
    directory = directory.resolve()
    data = (directory / "manifest.json").read_bytes()
    manifest = MeshManifest.model_validate_json(data)
    if manifest != _mesh_manifest(pins, predictions, manifest.rows):
        raise ValueError("the mesh manifest differs from the prediction, oracle or recipe pins")
    if _manifest_bytes(manifest) != data:
        raise ValueError("the mesh manifest must use canonical bytes")
    rows = references._index(manifest.rows, lambda row: row.input.stem, "mesh manifest")
    references._check_stems(rows, expected, "mesh manifest")
    if list(rows) != sorted(rows):
        raise ValueError("the mesh manifest must use canonical stem order")
    for stem, row in rows.items():
        if row != _mesh_row(predictions[stem], captures[stem], row.oracle):
            raise ValueError(f"{stem}: mesh row differs from the frozen prediction or reference")
        if row.oracle is not None:
            _read_mesh_stage(directory, stem, row.oracle.mesh, row.oracle.solids)
    return rows


def grade_mesh_row(
    bundle: Path,
    directory: Path,
    reference: references.CaptureRecord,
    row: MeshRow,
    *,
    cloud_recipe: CloudSamplingRecipe = CADRECODE_CLOUD_RECIPE,
) -> MeshGrade:
    """Compute an offline mesh grade for a verified prediction and complete reference."""
    stem = row.input.stem
    reference_artifact = reference.mesh.payload
    reference_digest = reference_artifact.sha256 if reference_artifact is not None else None
    if reference.stem != stem or reference_digest != row.reference_mesh_sha256:
        raise ValueError(f"{stem}: mesh grade differs from the frozen reference")
    reference_mesh = _read_mesh_stage(bundle.resolve(), stem, reference.mesh, reference.solids)
    if row.oracle is None:
        prediction_mesh = Stage[ReferenceMesh](status="unavailable", message=row.capture_status)
        digest = None
    else:
        prediction_mesh = _read_mesh_stage(
            directory.resolve(), stem, row.oracle.mesh, row.oracle.solids
        )
        artifact = row.oracle.mesh.payload
        digest = artifact.sha256 if artifact is not None else None
    return grade_meshes(
        reference_mesh,
        prediction_mesh,
        reference_sha256=row.reference_mesh_sha256,
        prediction_sha256=digest,
        transform=row.input.transform,
        revision=row.input.revision,
        stem=stem,
        cloud_recipe=cloud_recipe,
    )


def _align_gym_result(
    sandbox: Sandbox,
    body: BodyRef,
    transform: CloudTransform,
    *,
    cloud_recipe: CloudSamplingRecipe,
    timeout: float,
) -> Verdict:
    units = cloud_recipe.prediction_units_per_cloud_unit
    job = TransformJob(
        body=body.data,
        scale=(1.0 / units) / transform.cloud_units_per_mm,
        translation=transform.center_mm,
    )
    return transform_body(sandbox._live_zygote(), job, timeout=timeout, memory=DEFAULT_MEMORY)


def _gym_outcome(result: ExecResult | Verdict, body: BodyRef | None) -> _GymOutcome:
    return _GymOutcome(
        status=result.status,
        message=result.message,
        body_sha256=body.sha256 if body is not None else None,
        measures=result.measures,
        refusal=result.refusal,
        violations=result.violations,
    )


def _grade_gym_row(
    sandbox: Sandbox,
    bundle: Path,
    reference: references.C2Reference,
    capture: references.CaptureRecord,
    prediction: Prediction,
    *,
    target_timeout: float = DEFAULT_TIMEOUT,
    program_timeout: float = DEFAULT_TIMEOUT,
    alignment_timeout: float = DEFAULT_TIMEOUT,
    score_timeout: float = DEFAULT_SCORE_TIMEOUT,
) -> _GymGrade:
    """Verify the CAD-Recode v1 cloud binding and replay the prediction."""
    identity = prediction.input
    cloud = capture.cloud.payload
    expected_cloud = (cloud.artifact.sha256, cloud.transform) if cloud is not None else (None, None)
    if (identity.cloud_sha256, identity.transform) != expected_cloud:
        raise ValueError(f"{identity.stem}: Gym input differs from the frozen cloud")
    return grade_verified_gym_prediction(
        sandbox,
        bundle,
        reference,
        capture,
        prediction,
        cloud_recipe=CADRECODE_CLOUD_RECIPE,
        target_timeout=target_timeout,
        program_timeout=program_timeout,
        alignment_timeout=alignment_timeout,
        score_timeout=score_timeout,
    )


def grade_verified_gym_prediction(
    sandbox: Sandbox,
    bundle: Path,
    reference: references.C2Reference,
    capture: references.CaptureRecord,
    prediction: Prediction,
    *,
    cloud_recipe: CloudSamplingRecipe,
    target_timeout: float = DEFAULT_TIMEOUT,
    program_timeout: float = DEFAULT_TIMEOUT,
    alignment_timeout: float = DEFAULT_TIMEOUT,
    score_timeout: float = DEFAULT_SCORE_TIMEOUT,
) -> _GymGrade:
    """Score a prediction whose caller has verified its frozen cloud and recipe binding.

    The sandbox executes the prediction even when the reference target is rejected.
    """
    identity = prediction.input
    if not identity.stem == reference.stem == capture.stem:
        raise ValueError(f"{identity.stem}: Gym inputs refer to different validation stems")
    step = references._verify_step(bundle.resolve(), capture)
    target = None
    timings = {}
    if step is not None:
        started = time.monotonic()
        target = sandbox.read_target(step, timeout=target_timeout)
        timings["target"] = time.monotonic() - started
    checked = references._check_target(capture, reference, target)
    execution = alignment = None
    grade = None
    if prediction.program is not None:
        started = time.monotonic()
        result = sandbox.run(
            prediction.program.decode("utf-8"), dialect="cq", timeout=program_timeout
        )
        timings["program"] = time.monotonic() - started
        if result.program_sha256 != prediction.program_sha256:
            raise ValueError(f"{identity.stem}: Gym program differs from the frozen prediction")
        execution = _gym_outcome(result, result.body)
        if result.status is Status.OK:
            assert result.body is not None
            assert identity.transform is not None
            started = time.monotonic()
            aligned = _align_gym_result(
                sandbox,
                result.body,
                identity.transform,
                cloud_recipe=cloud_recipe,
                timeout=alignment_timeout,
            )
            timings["alignment"] = time.monotonic() - started
            body = BodyRef.of(aligned.body) if aligned.body is not None else None
            alignment = _gym_outcome(aligned, body)
            if aligned.status is Status.OK and checked.admitted:
                assert target is not None
                assert target.body is not None
                assert body is not None
                assert aligned.measures is not None
                world = result.model_copy(update={"body": body, "measures": aligned.measures})
                started = time.monotonic()
                scored = score(world, target.body, sandbox=sandbox, timeout=score_timeout)
                timings["score"] = time.monotonic() - started
                grade = _GymScore(
                    status=scored.status,
                    message=scored.message,
                    iou=scored.iou,
                    iou_route=scored.iou_route,
                    reward=scored.reward,
                    reward_version=scored.reward_version,
                )
    return _GymGrade(
        input=identity,
        program_sha256=prediction.program_sha256,
        versions=current_versions(),
        reference=checked,
        execution=execution,
        alignment=alignment,
        score=grade,
        timings=timings,
        target_message=target.message if target is not None else None,
    )


def _distribution(values: Sequence[float]) -> dict[str, JsonValue]:
    return {
        "min": min(values) if values else None,
        "median": median(values) if values else None,
        "mean": math.fsum(values) / len(values) if values else None,
        "max": max(values) if values else None,
    }


def _stage_status(outcome: _GymOutcome | _GymScore | references._TargetRead | None) -> str:
    return outcome.status.value if outcome is not None else "unavailable"


def _summarize(rows: Sequence[_ReplayRow]) -> dict[str, JsonValue]:
    stages: dict[str, Counter[str]] = {
        name: Counter()
        for name in (
            "input",
            "capture",
            "target_admission",
            "target_read",
            "dispute",
            "oracle_program",
            "reference_mesh",
            "prediction_mesh",
            "mesh_iou",
            "mesh_chamfer",
            "gym_program",
            "gym_alignment",
            "gym_score",
        )
    }
    overlaps: Counter[tuple[str, ...]] = Counter()
    routes: Counter[str] = Counter()
    timeouts: dict[str, JsonValue] = {}
    mesh_ious: list[float] = []
    gym_ious: list[float] = []
    chamfers: list[float] = []
    signed_gaps: list[float] = []
    rewards: list[float] = []
    disputed_admissions = 0
    disputed_failures: list[JsonValue] = []

    for row in rows:
        gym, oracle = row.gym, row.oracle
        reference = gym.reference
        stem = gym.input.stem
        states = {
            "input": row.input_status,
            "capture": row.capture_status,
            "target_admission": "ok" if reference.admitted else "failed",
            "target_read": _stage_status(reference.target),
            "dispute": reference.dispute.check,
            "oracle_program": oracle.status.value if oracle is not None else "unavailable",
            "reference_mesh": reference.capture.mesh.status,
            "prediction_mesh": oracle.mesh.status if oracle is not None else "unavailable",
            "mesh_iou": row.mesh.iou.status,
            "mesh_chamfer": row.mesh.chamfer.status,
            "gym_program": _stage_status(gym.execution),
            "gym_alignment": _stage_status(gym.alignment),
            "gym_score": _stage_status(gym.score),
        }
        for name, state in states.items():
            stages[name][state] += 1
        failed = tuple(
            name
            for name, state in states.items()
            if name not in ("target_read", "dispute")
            and state != "ok"
            and (name in ("input", "capture", "target_admission") or state != "unavailable")
        )
        overlaps[failed] += 1
        timed_out = [name for name, state in states.items() if state == Status.TIMEOUT.value]
        if timed_out:
            timeouts[stem] = list(timed_out)
        if reference.dispute.check != "not_applicable":
            disputed_admissions += reference.admitted
            if not reference.admitted:
                disputed_failures.append(stem)

        mesh_iou = row.mesh.iou.payload
        gym_iou = row.gym_iou
        if mesh_iou is not None:
            mesh_ious.append(mesh_iou)
        if gym_iou is not None:
            gym_ious.append(gym_iou)
        if mesh_iou is not None and gym_iou is not None:
            signed_gaps.append(gym_iou - mesh_iou)
        if row.mesh.chamfer.payload is not None:
            chamfers.append(row.mesh.chamfer.payload)
        if gym.score is not None:
            rewards.append(gym.score.reward)
            if gym.score.iou_route is not None:
                routes[gym.score.iou_route.value] += 1

    total = len(rows)
    common = len(signed_gaps)
    attempts: dict[str, JsonValue] = {}
    for name in ("oracle_program", "gym_program"):
        counts = stages[name]
        attempted = total - counts["unavailable"]
        invalid = attempted - counts["ok"]
        attempts[name] = {
            "attempts": attempted,
            "invalid": invalid,
            "invalid_rate": invalid / attempted if attempted else None,
        }
    return {
        "records": total,
        "usable_inputs": stages["input"]["ok"],
        "admitted_targets": stages["target_admission"]["ok"],
        "target_failures": stages["target_admission"]["failed"],
        "disputed_admitted_targets": disputed_admissions,
        "disputed_failed_stems": disputed_failures,
        "stage_counts": {name: dict(counts) for name, counts in stages.items()},
        "failure_overlaps": [
            {"stages": list(failed), "records": records}
            for failed, records in sorted(overlaps.items())
        ],
        "program_validity": attempts,
        "timeouts": timeouts,
        "iou": {
            "denominator": total,
            "mesh_successes": len(mesh_ious),
            "gym_successes": len(gym_ious),
            "mesh_only_successes": len(mesh_ious) - common,
            "gym_only_successes": len(gym_ious) - common,
            "neither_successes": total - len(mesh_ious) - len(gym_ious) + common,
            "mesh_zero_filled_mean": math.fsum(mesh_ious) / total,
            "gym_zero_filled_mean": math.fsum(gym_ious) / total,
            "common_successes": common,
            "gym_minus_mesh": _distribution(signed_gaps),
            "absolute_gap": _distribution([abs(gap) for gap in signed_gaps]),
        },
        "mesh_chamfer": {
            "denominator": total,
            "successes": len(chamfers),
            "missing": stages["mesh_chamfer"]["unavailable"],
            "failed": stages["mesh_chamfer"]["failed"],
            "distribution": _distribution(chamfers),
        },
        "gym_rewards": {
            "denominator": total,
            "recorded": len(rewards),
            "missing": total - len(rewards),
            "distribution": _distribution(rewards),
        },
        "gym_iou_routes": dict(routes),
    }


def _canonical_row(row: _ReplayRow) -> bytes:
    # ADR-0011 excludes Gym's own version. Keep process termination text in diagnostics.
    gym = row.gym
    normalized = {}
    for name, outcome in (
        ("execution", gym.execution),
        ("alignment", gym.alignment),
        ("score", gym.score),
    ):
        if outcome is not None and outcome.status is Status.CRASH:
            normalized[name] = outcome.model_copy(update={"message": ""})
    row = row.model_copy(update={"gym": gym.model_copy(update=normalized)})
    body = row.model_dump(
        mode="json",
        exclude={
            "gym": {"versions": {"arris_gym"}, "reference": {"target": {"versions": {"arris_gym"}}}}
        },
    )
    return (
        references._canonical_json(
            {
                **body,
                "input_usable": row.input_status == "ok",
                "target_admitted": gym.reference.admitted,
            }
        )
        + b"\n"
    )


def _replay(
    bundle: Path,
    c2: Path,
    frozen: Path,
    out: Path,
    *,
    stems: Sequence[str],
    settings: _ReplaySettings,
) -> dict[str, JsonValue]:
    """Verify complete frozen inputs and replay selected stems in canonical order."""
    for timeout in (
        settings.target_timeout,
        settings.program_timeout,
        settings.alignment_timeout,
        settings.score_timeout,
    ):
        check_timeout(timeout)
    bundle = bundle.resolve()
    c2_index = references.read_c2(c2)
    pins, inputs, captures, predictions = _verified_predictions(bundle, c2, frozen / "predictions")
    selected = _selected_stems(stems, inputs)
    mesh_directory = frozen / "meshes"
    meshes = _read_meshes(mesh_directory, pins, predictions, captures, expected=sorted(inputs))
    for capture in captures.values():
        references._verify_step(bundle, capture)

    rows = []
    diagnostics: dict[str, JsonValue] = {}
    with (
        _locked(out),
        Sandbox() as sandbox,
        ThreadPoolExecutor(max_workers=settings.workers) as pool,
    ):

        def replay_stem(stem: str) -> tuple[_ReplayRow, dict[str, JsonValue]]:
            prediction = predictions[stem]
            started = time.monotonic()
            mesh = grade_mesh_row(bundle, mesh_directory, captures[stem], meshes[stem])
            mesh_seconds = time.monotonic() - started
            gym = _grade_gym_row(
                sandbox,
                bundle,
                c2_index[stem],
                captures[stem],
                prediction,
                target_timeout=settings.target_timeout,
                program_timeout=settings.program_timeout,
                alignment_timeout=settings.alignment_timeout,
                score_timeout=settings.score_timeout,
            )
            row = _ReplayRow(
                capture_status=prediction.status,
                capture_attempts=prediction.attempts,
                capture_message=prediction.message,
                raw_sha256=prediction.raw_sha256,
                oracle=meshes[stem].oracle,
                mesh=mesh,
                gym=gym,
            )
            return row, {
                "seconds": time.monotonic() - started,
                "stage_seconds": {"mesh_grade": mesh_seconds, **gym.timings},
                "target_message": gym.target_message,
                "program_message": gym.execution.message if gym.execution else None,
                "alignment_message": gym.alignment.message if gym.alignment else None,
                "score_message": gym.score.message if gym.score else None,
            }

        for stem, (row, profile) in zip(selected, pool.map(replay_stem, selected), strict=True):
            rows.append(row)
            diagnostics[stem] = profile
            if len(rows) % _CAPTURE_PROGRESS == 0:
                print(f"replayed {len(rows)}/{len(selected)} stems", file=sys.stderr, flush=True)

        manifest = _mesh_manifest(pins, predictions, tuple(meshes[stem] for stem in sorted(meshes)))
        row_bytes = b"".join(map(_canonical_row, rows))
        provenance = {
            "source": cadrecode.REPO,
            "config": cadrecode.CONFIG,
            "revision": cadrecode.REVISION,
            "licence": cadrecode.LICENCE,
            "licence_url": references._LICENCE_URL,
            "attribution": references._ATTRIBUTION,
        }
        summary: dict[str, JsonValue] = {
            **provenance,
            **_summarize(rows),
            "version": 1,
            "corpus_programs": len(inputs),
            "reference_manifest_sha256": pins.reference_manifest_sha256,
            "prediction_manifest_sha256": manifest.prediction_manifest_sha256,
            "mesh_manifest_sha256": references._sha(_manifest_bytes(manifest)),
            "mesh_recipe": MeshRecipe().model_dump(mode="json"),
            "versions": current_versions().model_dump(mode="json", exclude={"arris_gym"}),
            "rows_sha256": references._sha(row_bytes),
        }
        summary["digest"] = references._sha(references._canonical_json(summary))
        references._write_atomic(out / "rows.jsonl", row_bytes)
        references._write_atomic(out / "summary.json", references._canonical_json(summary) + b"\n")
        references._write_atomic(
            out / "diagnostics.json",
            references._canonical_json(
                {
                    **provenance,
                    **settings.model_dump(mode="json"),
                    "machine": platform.machine(),
                    "versions": current_versions().model_dump(mode="json"),
                    "jobs": diagnostics,
                }
            )
            + b"\n",
        )
    return summary


@contextmanager
def _local_decoder(assets: Path) -> Iterator[_Decode]:
    python = _INFERENCE / ".venv" / "bin" / "python"
    if not python.is_file():
        raise ValueError("sync the locked CUDA environment in tools/cadrecode_inference first")
    command = [
        "uv",
        "run",
        "--locked",
        "--offline",
        "--project",
        str(_INFERENCE),
        "--python",
        str(python),
        "python",
        str(_INFERENCE / "worker.py"),
        "--assets",
        str(assets),
    ]
    environment = os.environ.copy()
    environment.pop("VIRTUAL_ENV", None)
    with subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=environment
    ) as process:
        assert process.stdin is not None
        assert process.stdout is not None
        stdin, stdout = process.stdin, process.stdout
        try:
            if stdout.readline() != b"ready\n":
                raise ValueError("the local CAD-Recode decoder failed to start")

            def decode(cloud: bytes) -> bytes:
                stdin.write(base64.b64encode(cloud) + b"\n")
                stdin.flush()
                response = _WorkerResponse.model_validate_json(stdout.readline())
                if response.raw is not None and response.error is None:
                    return response.raw
                if response.raw is None and response.error:
                    raise _DecodeFailure(response.error)
                raise ValueError("the local CAD-Recode decoder delivered an invalid response")

            yield decode
        finally:
            try:
                stdin.close()
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def main(argv: Sequence[str] | None = None) -> int:
    """Run the selected CAD-Recode command against the local frozen validation inputs."""
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    command = actions.add_parser("capture", help="freeze local model predictions")
    command.add_argument("--assets", type=Path, default=Path(".scratch/cadrecode-model-assets"))
    mesh = actions.add_parser("mesh", help="freeze oracle meshes of the captured predictions")
    mesh.add_argument("--predictions", type=Path, required=True)
    mesh.add_argument("--timeout", type=float, default=oracle_run.DEFAULT_TIMEOUT)
    replay = actions.add_parser("replay", help="verify and grade the frozen predictions offline")
    replay.add_argument("--frozen", type=Path, required=True)
    defaults = _ReplaySettings()
    for stage in ("target", "program", "alignment", "score"):
        replay.add_argument(
            f"--{stage}-timeout", type=float, default=getattr(defaults, f"{stage}_timeout")
        )
    replay.add_argument("--workers", type=int, default=defaults.workers)
    for action in (command, mesh, replay):
        action.add_argument("--bundle", type=Path, required=True)
        action.add_argument("--c2", type=Path, required=True)
        action.add_argument("--out", type=Path, required=True)
        action.add_argument("--stem", action="append", default=[])
    args = parser.parse_args(argv)
    try:
        if args.action == "replay":
            summary = _replay(
                args.bundle,
                args.c2,
                args.frozen,
                args.out,
                stems=args.stem,
                settings=_ReplaySettings(
                    target_timeout=args.target_timeout,
                    program_timeout=args.program_timeout,
                    alignment_timeout=args.alignment_timeout,
                    score_timeout=args.score_timeout,
                    workers=args.workers,
                ),
            )
            print(
                f"{summary['records']}/{summary['corpus_programs']} replayed rows, "
                f"{summary['digest']}"
            )
            return 0
        if args.action == "mesh":
            meshes = capture_meshes(
                args.bundle,
                args.c2,
                args.predictions,
                args.out,
                stems=args.stem,
                timeout=args.timeout,
            )
            complete = sum(
                row.oracle is not None and row.oracle.mesh.status == "ok" for row in meshes.rows
            )
            print(
                f"{len(meshes.rows)}/{meshes.corpus_programs} mesh records, "
                f"{complete} complete meshes"
            )
            return 0
        manifest = capture(
            args.bundle, args.c2, args.out, stems=args.stem, decoder=_local_decoder(args.assets)
        )
    except (EOFError, OSError, ValueError, oracle_run.ZygoteUnavailable, SandboxUnavailable) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(
        f"{len(manifest.rows)}/{manifest.corpus_programs} terminal records, "
        f"{sum(row.status == 'ok' for row in manifest.rows)} extracted programs"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
