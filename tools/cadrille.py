#!/usr/bin/env python3
"""Freeze and replay Cadrille predictions for the pinned validation clouds."""

from __future__ import annotations

import argparse
import base64
import gzip
import json
import os
import platform
import signal
import subprocess
import sys
import time
from collections.abc import Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Base64Bytes, BaseModel, ConfigDict, Field, JsonValue

import cadrecode_model as model
import cadrecode_references as references
import oracle_run
from _cadrecode_capture import PredictionMeshCapture, Sha256, prediction_mesh_spec
from _cadrecode_metrics import _CADRILLE_RECIPE_ID, MeshRecipe
from _cadrecode_sampling import CadrilleCloudRecipe, cloud_seed, sample_cloud
from _cadrille_report import PINNED_REPLAY, write_report
from arris_gym.census import cadrecode
from arris_gym.sandbox import Sandbox, SandboxUnavailable
from arris_gym.sandbox._run import check_timeout, current_versions
from arris_gym.sandbox._zygote import Zygote

_INFERENCE = Path(__file__).resolve().with_name("cadrille_inference")
_DECODER_FILES = ("settings.json", "worker.py", "uv.lock")
_CONFIG = ConfigDict(frozen=True, extra="forbid")
_ATTRIBUTION = (
    "Cadrille by Maksim Kolodiazhnyi et al. https://arxiv.org/abs/2505.22914. "
    + references._ATTRIBUTION
)
_PROGRESS_INTERVAL = 25  # report progress after this many additional records
type _Checkpoint = Literal["cadrille", "cadrille-rl"]
_CHECKPOINTS: tuple[_Checkpoint, ...] = ("cadrille", "cadrille-rl")
type _Key = tuple[_Checkpoint, str]
type _CaptureStatus = Literal[
    "ok",
    "truncated",
    "empty",
    "invalid_response",
    "decoder_error",
    "input_unavailable",
    "reserved",
    "interrupted",
]


class _Cloud(BaseModel):
    model_config = _CONFIG

    stem: references.Stem
    licence: Literal["CC-BY-NC-4.0"] = cadrecode.LICENCE
    attribution: str = references._ATTRIBUTION
    reference_mesh_sha256: Sha256 | None = None
    sample: references.CapturedCloud | None = None
    message: str = ""


class _CloudManifest(BaseModel):
    model_config = _CONFIG

    version: Literal[1] = 1
    corpus_programs: int
    source: str = cadrecode.REPO
    config: str = cadrecode.CONFIG
    revision: str = cadrecode.REVISION
    licence: Literal["CC-BY-NC-4.0"] = cadrecode.LICENCE
    licence_url: str = references._LICENCE_URL
    attribution: str = references._ATTRIBUTION
    reference_manifest_sha256: Sha256
    recipe: CadrilleCloudRecipe
    rows: tuple[_Cloud, ...]


@dataclass(frozen=True)
class _Inputs:
    manifest: _CloudManifest
    clouds: dict[str, _Cloud]
    payloads: dict[str, bytes]
    captures: dict[str, references.CaptureRecord]
    c2: dict[str, references.C2Reference]


class _Source(BaseModel):
    repository: str
    revision: str


class _PredictionPins(BaseModel):
    model_config = _CONFIG

    version: Literal[1] = 1
    corpus_programs: int
    licence: Literal["CC-BY-NC-4.0"] = cadrecode.LICENCE
    licence_url: str = references._LICENCE_URL
    attribution: str = _ATTRIBUTION
    cloud_manifest_sha256: Sha256
    decoder_sha256: dict[str, Sha256]
    checkpoints: dict[_Checkpoint, _Source]
    processor: _Source
    max_new_tokens: Annotated[int, Field(strict=True, gt=0)]


class _Prediction(BaseModel):
    model_config = _CONFIG

    checkpoint: _Checkpoint
    stem: references.Stem
    licence: Literal["CC-BY-NC-4.0"] = cadrecode.LICENCE
    attribution: str = _ATTRIBUTION
    cloud_sha256: Sha256 | None
    status: _CaptureStatus
    attempts: Literal[0, 1]
    reply: Base64Bytes | None = None
    raw: Base64Bytes | None = None
    raw_sha256: Sha256 | None = None
    token_count: int | None = None
    finish_reason: Literal["stop", "length"] | None = None
    program: Base64Bytes | None = None
    program_sha256: Sha256 | None = None
    message: str = ""


class _MeshRow(BaseModel):
    model_config = _CONFIG

    checkpoint: _Checkpoint
    prediction_sha256: Sha256
    mesh: model.MeshRow


class _MeshManifest(BaseModel):
    model_config = _CONFIG

    version: Literal[1] = 1
    corpus_programs: int
    licence: Literal["CC-BY-NC-4.0"] = cadrecode.LICENCE
    licence_url: str = references._LICENCE_URL
    attribution: str = _ATTRIBUTION
    reference_manifest_sha256: Sha256
    prediction_manifest_sha256: Sha256
    oracle_lock_sha256: Sha256
    oracle_worker_sha256: Sha256
    oracle_timeout: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    recipe: MeshRecipe
    rows: tuple[_MeshRow, ...] = ()


class _ReplayRow(model._ReplayRow):
    checkpoint: _Checkpoint
    licence: Literal["CC-BY-NC-4.0"] = cadrecode.LICENCE
    attribution: str = _ATTRIBUTION
    cloud: _Cloud
    prediction_sha256: Sha256

    @property
    def input_status(self) -> str:
        return "ok" if self.cloud.sample is not None else "unavailable"


class _ReplaySettings(model._ReplaySettings):
    target_timeout: float = 10.0  # ADR-0052 and ADR-0055 reference deadline
    program_timeout: float = 10.0  # ADR-0059 native replay calibration


class _Decoded(BaseModel):
    model_config = _CONFIG

    raw: str
    token_count: Annotated[int, Field(strict=True, gt=0)]
    finish_reason: Literal["stop", "length"]


class _DecoderError(BaseModel):
    model_config = _CONFIG

    error: Annotated[str, Field(min_length=1)]


def _canonical(model: BaseModel) -> bytes:
    return (model.model_dump_json() + "\n").encode()


def _reference_inputs(bundle: Path, c2: Path) -> _Inputs:
    bundle = bundle.resolve()
    manifest = bundle / "manifest.json"
    reference_sha = references._sha(manifest.read_bytes())
    index = references.read_c2(c2)
    captures = references._read_manifest(bundle, index)
    recipe = CadrilleCloudRecipe()
    clouds: dict[str, _Cloud] = {}
    payloads: dict[str, bytes] = {}
    for stem, row in sorted(captures.items()):
        measures = index[stem].oracle.measures
        assert measures is not None
        references._verify_step(bundle, row)
        mesh = references._read_reference_mesh(bundle, row, measures.solids)
        if mesh is None:
            clouds[stem] = _Cloud(stem=stem, message=row.mesh.message)
            continue
        references._verify_sample(bundle, row, mesh)
        assert row.mesh.payload is not None
        mesh_sha = row.mesh.payload.sha256
        seed = cloud_seed(stem, recipe=recipe)
        try:
            transform, payload = sample_cloud(mesh, seed, recipe=recipe)
        except ValueError as exc:
            clouds[stem] = _Cloud(stem=stem, reference_mesh_sha256=mesh_sha, message=str(exc))
            continue
        digest = references._sha(payload)
        clouds[stem] = _Cloud(
            stem=stem,
            reference_mesh_sha256=mesh_sha,
            sample=references.CapturedCloud(
                artifact=references.Artifact(path=f"points/{stem}-{digest}.f32.gz", sha256=digest),
                seed=seed,
                transform=transform,
            ),
        )
        payloads[stem] = payload
    if references._sha(manifest.read_bytes()) != reference_sha:
        raise ValueError("the reference manifest changed while checking the validation clouds")
    return _Inputs(
        _CloudManifest(
            corpus_programs=len(clouds),
            reference_manifest_sha256=reference_sha,
            recipe=recipe,
            rows=tuple(clouds.values()),
        ),
        clouds,
        payloads,
        captures,
        index,
    )


def _cloud_manifest(out: Path, inputs: _Inputs, *, create: bool = False) -> None:
    path = out / "manifest.json"
    expected = _canonical(inputs.manifest)
    frozen = path.exists() or not create
    if frozen and path.read_bytes() != expected:
        raise ValueError(
            "the cloud manifest differs from the verified reference and sampling recipe"
        )
    for stem, row in inputs.clouds.items():
        if row.sample is None:
            continue
        artifact = row.sample.artifact
        payload = inputs.payloads[stem]
        if frozen or (out / artifact.path).exists():
            stored = references._read_payload(out.resolve(), stem, "points", "f32", artifact)
            if stored != payload:
                raise ValueError(f"{stem}: frozen cloud differs from the seeded sample")
        else:
            references._write_atomic(
                out / artifact.path, gzip.compress(payload, mtime=0), sync=True
            )
    if not frozen:
        references._write_atomic(path, expected, sync=True)


def _prediction_pins(inputs: _Inputs) -> _PredictionPins:
    files = {name: (_INFERENCE / name).read_bytes() for name in _DECODER_FILES}
    settings = json.loads(files["settings.json"], object_pairs_hook=references._unique_keys)
    if settings["cloud_points"] != inputs.manifest.recipe.shape[0]:
        raise ValueError("the decoder expects a different cloud shape")
    sources = settings["sources"]
    return _PredictionPins(
        corpus_programs=inputs.manifest.corpus_programs,
        cloud_manifest_sha256=references._sha(_canonical(inputs.manifest)),
        decoder_sha256={name: references._sha(content) for name, content in files.items()},
        checkpoints={name: _Source.model_validate(sources[name]) for name in _CHECKPOINTS},
        processor=_Source.model_validate(sources["processor"]),
        max_new_tokens=settings["max_new_tokens"],
    )


def _prediction(
    checkpoint: _Checkpoint, cloud: _Cloud, status: _CaptureStatus, message: str = ""
) -> _Prediction:
    return _Prediction(
        checkpoint=checkpoint,
        stem=cloud.stem,
        cloud_sha256=cloud.sample.artifact.sha256 if cloud.sample else None,
        status=status,
        attempts=0 if status == "input_unavailable" else 1,
        message=message,
    )


def _decode_reply(
    checkpoint: _Checkpoint, cloud: _Cloud, line: bytes, max_tokens: int
) -> _Prediction:
    base = _prediction(checkpoint, cloud, "invalid_response")
    evidence: dict[str, object] = {"reply": line}
    try:
        if not line.endswith(b"\n"):
            raise ValueError("incomplete decoder reply")
        reply = json.loads(line.decode("utf-8"), object_pairs_hook=references._unique_keys)
        if isinstance(reply, dict) and "error" in reply:
            error = _DecoderError.model_validate(reply)
            error.error.encode("utf-8")
            return base.model_copy(
                update={**evidence, "status": "decoder_error", "message": error.error}
            )
        decoded = _Decoded.model_validate(reply)
        raw = base64.b64decode(decoded.raw, validate=True)
        evidence.update(raw=raw, raw_sha256=references._sha(raw))
        if decoded.token_count > max_tokens or (
            decoded.finish_reason == "length" and decoded.token_count != max_tokens
        ):
            raise ValueError("decoder token count disagrees with its finish reason")
        text = raw.decode("utf-8")
    except (ValueError, RecursionError):
        return base.model_copy(update=evidence)
    fields = {
        **evidence,
        "token_count": decoded.token_count,
        "finish_reason": decoded.finish_reason,
    }
    if decoded.finish_reason == "length":
        return base.model_copy(update={**fields, "status": "truncated"})
    if not text.strip():
        return base.model_copy(update={**fields, "status": "empty"})
    return base.model_copy(
        update={**fields, "status": "ok", "program": raw, "program_sha256": references._sha(raw)}
    )


def _read_predictions(
    out: Path, pins: _PredictionPins, inputs: _Inputs, *, complete: bool
) -> dict[_Key, _Prediction]:
    if (out / "manifest.json").read_bytes() != _canonical(pins):
        raise ValueError("the prediction manifest differs from the frozen clouds or decoder pins")
    rows: dict[_Key, _Prediction] = {}
    for checkpoint in _CHECKPOINTS:
        for path in sorted((out / checkpoint).glob("*.json")):
            data = path.read_bytes()
            row = _Prediction.model_validate_json(data)
            cloud = inputs.clouds.get(path.stem)
            if cloud is None:
                raise ValueError(f"{checkpoint}/{path.stem}: unknown prediction stem")
            if cloud.sample is None:
                expected = _prediction(checkpoint, cloud, "input_unavailable", cloud.message)
            elif row.reply is not None:
                expected = _decode_reply(checkpoint, cloud, row.reply, pins.max_new_tokens)
            elif row.status in ("reserved", "interrupted"):
                expected = _prediction(checkpoint, cloud, row.status)
            elif row.status == "decoder_error" and row.message == _DecoderEnded.MESSAGE:
                expected = _prediction(checkpoint, cloud, "decoder_error", _DecoderEnded.MESSAGE)
            else:
                raise ValueError(f"{checkpoint}/{path.stem}: missing decoder evidence")
            if _canonical(expected) != data:
                raise ValueError(f"{checkpoint}/{path.stem}: prediction differs from its evidence")
            rows[checkpoint, path.stem] = row
    if complete and (
        len(rows) != len(_CHECKPOINTS) * len(inputs.clouds)
        or any(row.status == "reserved" for row in rows.values())
    ):
        raise ValueError("prediction evidence is incomplete")
    return rows


class _DecoderEnded(Exception):
    MESSAGE = "the decoder ended without a reply"


class _Interrupted(Exception):
    def __init__(self, signum: int) -> None:
        self.signum = signum


class _Interrupts:
    def __init__(self) -> None:
        self.pending: int | None = None
        self.defer = False

    def receive(self, signum: int, _frame: object) -> None:
        if self.pending is None:
            self.pending = signum
            if not self.defer:
                self.check()

    def check(self) -> None:
        if self.pending is not None:
            raise _Interrupted(self.pending)


@contextmanager
def _process(
    assets: Path, arguments: Sequence[str], interrupts: _Interrupts
) -> Iterator[subprocess.Popen[bytes]]:
    command = [
        "uv",
        "run",
        "--locked",
        "--offline",
        "--project",
        str(_INFERENCE),
        "python",
        str(_INFERENCE / "worker.py"),
        "--assets",
        str(assets),
        *arguments,
    ]
    environment = os.environ.copy()
    environment.pop("VIRTUAL_ENV", None)
    # Defer the interrupt until the process group can be closed from finally.
    interrupts.defer = True
    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            env=environment,
            start_new_session=True,
        )
        try:
            interrupts.defer = False
            interrupts.check()
            yield process
        finally:
            interrupts.defer = True
            if process.returncode is None:
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            assert process.stdin is not None
            assert process.stdout is not None
            process.stdout.close()
            with suppress(BrokenPipeError):
                process.stdin.close()
    finally:
        interrupts.defer = False
    interrupts.check()


def _check_decoder_pins(pins: _PredictionPins) -> None:
    for name, expected in pins.decoder_sha256.items():
        if references._sha((_INFERENCE / name).read_bytes()) != expected:
            raise ValueError(f"the decoder file {name} changed during capture")


def _dispatch(process: subprocess.Popen[bytes], cloud: bytes) -> bytes:
    assert process.stdin is not None
    assert process.stdout is not None
    try:
        process.stdin.write(base64.b64encode(cloud) + b"\n")
        process.stdin.flush()
    except BrokenPipeError as exc:
        raise _DecoderEnded from exc
    line = process.stdout.readline()
    if not line:
        raise _DecoderEnded
    return line


def _save_prediction(out: Path, row: _Prediction) -> None:
    references._write_atomic(out / row.checkpoint / f"{row.stem}.json", _canonical(row), sync=True)


def _capture_checkpoint(
    out: Path,
    checkpoint: _Checkpoint,
    stems: Sequence[str],
    inputs: _Inputs,
    pins: _PredictionPins,
    assets: Path,
    interrupts: _Interrupts,
) -> None:
    remaining = iter(enumerate(stems, start=1))
    for first in remaining:
        _check_decoder_pins(pins)
        with _process(assets, ("--checkpoint", checkpoint), interrupts) as process:
            assert process.stdout is not None
            if process.stdout.readline() != b"ready\n":
                raise ValueError(f"the local {checkpoint} decoder failed to start")
            _check_decoder_pins(pins)
            item: tuple[int, str] | None = first
            while item is not None:
                count, stem = item
                cloud = inputs.clouds[stem]
                _save_prediction(out, _prediction(checkpoint, cloud, "reserved"))
                try:
                    line = _dispatch(process, inputs.payloads[stem])
                except _DecoderEnded:
                    row = _prediction(checkpoint, cloud, "decoder_error", _DecoderEnded.MESSAGE)
                    _save_prediction(out, row)
                    break
                row = _decode_reply(checkpoint, cloud, line, pins.max_new_tokens)
                _save_prediction(out, row)
                if not line.endswith(b"\n"):  # EOF after part of a reply
                    break
                if count % _PROGRESS_INTERVAL == 0:
                    print(
                        f"{checkpoint}: captured {count}/{len(stems)} new stems",
                        file=sys.stderr,
                        flush=True,
                    )
                item = next(remaining, None)


def _capture(
    bundle: Path,
    c2: Path,
    frozen: Path,
    assets: Path,
    stems: Sequence[str],
    interrupts: _Interrupts,
) -> dict[_Key, _Prediction]:
    inputs = _reference_inputs(bundle, c2)
    pins = _prediction_pins(inputs)
    clouds, out = frozen / "clouds", frozen / "predictions"
    with model._locked(frozen):
        manifest = out / "manifest.json"
        if manifest.exists():
            _cloud_manifest(clouds, inputs)
            rows = _read_predictions(out, pins, inputs, complete=False)
            selected = model._selected_stems(stems, inputs.clouds)
        else:
            if any(next((out / name).glob("*.json"), None) for name in _CHECKPOINTS):
                raise ValueError("prediction records are missing their manifest")
            selected = model._selected_stems(stems, inputs.clouds)
            # Sync directory entries before any reservation can refer to them.
            for directory in (clouds / "points", *(out / name for name in _CHECKPOINTS)):
                directory.mkdir(parents=True, exist_ok=True)
            for directory in (clouds, out, frozen, frozen.parent):
                references._sync_directory(directory)
            _cloud_manifest(clouds, inputs, create=True)
            references._write_atomic(manifest, _canonical(pins), sync=True)
            rows = {}
        for (checkpoint, stem), row in rows.items():
            if row.status == "reserved":
                terminal = _prediction(checkpoint, inputs.clouds[stem], "interrupted")
                _save_prediction(out, terminal)
        pending = {
            checkpoint: [
                stem
                for stem in selected
                if (checkpoint, stem) not in rows and stem in inputs.payloads
            ]
            for checkpoint in _CHECKPOINTS
        }
        if any(pending.values()):
            with _process(assets, ("--verify",), interrupts) as process:
                assert process.stdout is not None
                if process.stdout.read() or process.wait():
                    raise ValueError("local Cadrille assets failed verification")
            _check_decoder_pins(pins)
        for checkpoint in _CHECKPOINTS:
            for stem in selected:
                if (checkpoint, stem) not in rows and stem not in inputs.payloads:
                    cloud = inputs.clouds[stem]
                    row = _prediction(checkpoint, cloud, "input_unavailable", cloud.message)
                    _save_prediction(out, row)
            _capture_checkpoint(
                out, checkpoint, pending[checkpoint], inputs, pins, assets, interrupts
            )
        return _read_predictions(out, pins, inputs, complete=not stems)


def _verified_predictions(
    bundle: Path, c2: Path, frozen: Path, *, complete: bool
) -> tuple[_Inputs, _PredictionPins, dict[_Key, _Prediction]]:
    inputs = _reference_inputs(bundle, c2)
    pins = _prediction_pins(inputs)
    _cloud_manifest(frozen / "clouds", inputs)
    rows = _read_predictions(frozen / "predictions", pins, inputs, complete=complete)
    return inputs, pins, rows


def _model_prediction(prediction: _Prediction, cloud: _Cloud) -> model.Prediction:
    return model.Prediction(
        input=model._Input(
            stem=prediction.stem,
            attribution=_ATTRIBUTION,
            cloud_sha256=prediction.cloud_sha256,
            transform=cloud.sample.transform if cloud.sample else None,
            cloud_failure=cloud.message or None,
        ),
        status=prediction.status,
        attempts=prediction.attempts,
        raw=base64.b64encode(prediction.raw) if prediction.raw is not None else None,
        raw_sha256=prediction.raw_sha256,
        program=base64.b64encode(prediction.program) if prediction.program is not None else None,
        program_sha256=prediction.program_sha256,
        message=prediction.message,
    )


def _mesh_row(
    inputs: _Inputs,
    prediction: _Prediction,
    oracle: PredictionMeshCapture[references.Artifact] | None,
) -> _MeshRow:
    stem = prediction.stem
    return _MeshRow(
        checkpoint=prediction.checkpoint,
        prediction_sha256=references._sha(_canonical(prediction)),
        mesh=model._mesh_row(
            _model_prediction(prediction, inputs.clouds[stem]), inputs.captures[stem], oracle
        ),
    )


def _mesh_manifest(
    pins: _PredictionPins, inputs: _Inputs, timeout: float, rows: tuple[_MeshRow, ...] = ()
) -> _MeshManifest:
    return _MeshManifest(
        corpus_programs=pins.corpus_programs,
        reference_manifest_sha256=inputs.manifest.reference_manifest_sha256,
        prediction_manifest_sha256=references._sha(_canonical(pins)),
        oracle_lock_sha256=references._sha((oracle_run.ORACLE / "uv.lock").read_bytes()),
        oracle_worker_sha256=references._sha(oracle_run.WORKER.read_bytes()),
        oracle_timeout=timeout,
        recipe=MeshRecipe(id=_CADRILLE_RECIPE_ID),
        rows=rows,
    )


def _read_meshes(
    directory: Path,
    inputs: _Inputs,
    pins: _PredictionPins,
    predictions: dict[_Key, _Prediction],
    *,
    complete: bool,
) -> tuple[_MeshManifest, dict[_Key, _MeshRow]]:
    data = (directory / "manifest.json").read_bytes()
    manifest = _MeshManifest.model_validate_json(data)
    if data != _canonical(_mesh_manifest(pins, inputs, manifest.oracle_timeout, manifest.rows)):
        raise ValueError("the mesh manifest differs from the reference, prediction or oracle pins")
    rows: dict[_Key, _MeshRow] = {}
    for row in manifest.rows:
        stem = row.mesh.input.stem
        key = row.checkpoint, stem
        prediction = predictions.get(key)
        if key in rows:
            raise ValueError(f"{row.checkpoint}/{stem}: duplicate mesh record")
        if prediction is None or prediction.status == "reserved":
            raise ValueError(f"{row.checkpoint}/{stem}: missing terminal prediction evidence")
        if row != _mesh_row(inputs, prediction, row.mesh.oracle):
            raise ValueError(f"{row.checkpoint}/{stem}: mesh record differs from its prediction")
        oracle = row.mesh.oracle
        if oracle is not None:
            model._read_mesh_stage(
                (directory / row.checkpoint).resolve(), stem, oracle.mesh, oracle.solids
            )
        rows[key] = row
    if list(rows) != sorted(rows):
        raise ValueError("the mesh manifest must use canonical checkpoint and stem order")
    if complete and len(rows) != len(_CHECKPOINTS) * len(inputs.clouds):
        raise ValueError("mesh evidence is incomplete")
    return manifest, rows


def _capture_meshes(
    bundle: Path,
    c2: Path,
    frozen: Path,
    stems: Sequence[str],
    timeout: float,
    interrupts: _Interrupts,
) -> _MeshManifest:
    check_timeout(timeout)
    directory = frozen / "meshes"
    with model._locked(frozen):
        inputs, pins, predictions = _verified_predictions(bundle, c2, frozen, complete=not stems)
        selected_stems = model._selected_stems(stems, inputs.clouds)
        selected = [(checkpoint, stem) for checkpoint in _CHECKPOINTS for stem in selected_stems]
        for key in selected:
            if key not in predictions or predictions[key].status == "reserved":
                raise ValueError(f"{key[0]}/{key[1]}: missing terminal prediction evidence")
        path = directory / "manifest.json"
        manifest = _mesh_manifest(pins, inputs, timeout)
        rows: dict[_Key, _MeshRow] = {}
        if path.exists():
            saved, rows = _read_meshes(directory, inputs, pins, predictions, complete=False)
            if saved.oracle_timeout != timeout:
                raise ValueError("the oracle timeout differs from the existing mesh manifest")
        pending = [key for key in selected if key not in rows]
        # A warden owns the in-flight job's deadline. Let the job finish before
        # closing its oracle channel and returning the interrupt status.
        interrupts.defer = True
        try:
            with ExitStack() as stack:
                oracle = None
                if any(predictions[key].program is not None for key in pending):
                    interrupts.check()
                    spec = prediction_mesh_spec()
                    zygote = stack.enter_context(Zygote())
                    oracle = stack.enter_context(oracle_run.OracleZygote(zygote, spec))
                for count, key in enumerate(pending, start=1):
                    interrupts.check()
                    checkpoint, stem = key
                    prediction = predictions[key]
                    result = None
                    if prediction.program is not None:
                        assert oracle is not None
                        result = model._capture_prediction_mesh(
                            oracle,
                            directory / checkpoint,
                            stem,
                            prediction.program,
                            timeout=timeout,
                        )
                    rows[key] = _mesh_row(inputs, prediction, result)
                    if count % _PROGRESS_INTERVAL == 0:
                        print(
                            f"captured {count}/{len(pending)} new mesh records",
                            file=sys.stderr,
                            flush=True,
                        )
            interrupts.check()
            ordered = tuple(rows[key] for key in sorted(rows))
            result_manifest = manifest.model_copy(update={"rows": ordered})
            if result_manifest != _mesh_manifest(pins, inputs, timeout, ordered):
                raise ValueError("the oracle pins changed during mesh capture")
            if pending or not path.exists():
                references._write_atomic(path, _canonical(result_manifest), sync=True)
        finally:
            interrupts.defer = False
        interrupts.check()
        return result_manifest


def _summarize(rows: Sequence[_ReplayRow], stems: Sequence[str]) -> dict[str, JsonValue]:
    by_checkpoint: dict[_Checkpoint, list[_ReplayRow]] = {
        checkpoint: [] for checkpoint in _CHECKPOINTS
    }
    joint: dict[_Checkpoint, dict[str, bool]] = {checkpoint: {} for checkpoint in _CHECKPOINTS}
    for row in rows:
        by_checkpoint[row.checkpoint].append(row)
        joint[row.checkpoint][row.cloud.stem] = (
            row.mesh.iou.payload is not None and row.gym_iou is not None
        )
    transitions: dict[tuple[bool, bool], list[JsonValue]] = {
        (True, True): [],
        (False, True): [],
        (True, False): [],
        (False, False): [],
    }
    for stem in stems:
        transitions[joint["cadrille"][stem], joint["cadrille-rl"][stem]].append(stem)
    return {
        "records": len(rows),
        "checkpoints": {
            checkpoint: model._summarize(by_checkpoint[checkpoint]) for checkpoint in _CHECKPOINTS
        },
        "paired_iou": {
            "denominator": len(stems),
            "retained": len(transitions[True, True]),
            "retained_stems": transitions[True, True],
            "gained": len(transitions[False, True]),
            "gained_stems": transitions[False, True],
            "lost": len(transitions[True, False]),
            "lost_stems": transitions[True, False],
            "neither": len(transitions[False, False]),
        },
    }


def _replay(
    bundle: Path,
    c2: Path,
    frozen: Path,
    out: Path,
    stems: Sequence[str],
    settings: _ReplaySettings,
) -> dict[str, JsonValue]:
    started = time.monotonic()
    for timeout in (
        settings.target_timeout,
        settings.program_timeout,
        settings.alignment_timeout,
        settings.score_timeout,
    ):
        check_timeout(timeout)
    bundle = bundle.resolve()
    inputs, pins, predictions = _verified_predictions(bundle, c2, frozen, complete=True)
    directory = frozen / "meshes"
    manifest, meshes = _read_meshes(directory, inputs, pins, predictions, complete=True)
    selected = model._selected_stems(stems, inputs.clouds)
    keys = [(checkpoint, stem) for checkpoint in _CHECKPOINTS for stem in selected]

    rows = []
    diagnostics: dict[_Checkpoint, dict[str, JsonValue]] = {
        checkpoint: {} for checkpoint in _CHECKPOINTS
    }
    with model._locked(out), Sandbox() as sandbox:

        def replay_one(key: _Key) -> tuple[_ReplayRow, dict[str, JsonValue]]:
            checkpoint, stem = key
            prediction = predictions[key]
            cloud = inputs.clouds[stem]
            capture = inputs.captures[stem]
            saved_mesh = meshes[key]
            recipe = inputs.manifest.recipe
            job_started = time.monotonic()
            mesh = model.grade_mesh_row(
                bundle, directory / checkpoint, capture, saved_mesh.mesh, cloud_recipe=recipe
            )
            mesh_seconds = time.monotonic() - job_started
            gym = model.grade_verified_gym_prediction(
                sandbox,
                bundle,
                inputs.c2[stem],
                capture,
                _model_prediction(prediction, cloud),
                cloud_recipe=recipe,
                target_timeout=settings.target_timeout,
                program_timeout=settings.program_timeout,
                alignment_timeout=settings.alignment_timeout,
                score_timeout=settings.score_timeout,
            )
            return _ReplayRow(
                checkpoint=checkpoint,
                cloud=cloud,
                prediction_sha256=saved_mesh.prediction_sha256,
                capture_status=prediction.status,
                capture_attempts=prediction.attempts,
                capture_message=prediction.message,
                raw_sha256=prediction.raw_sha256,
                oracle=saved_mesh.mesh.oracle,
                mesh=mesh,
                gym=gym,
            ), {
                "seconds": time.monotonic() - job_started,
                "stage_seconds": {"mesh_grade": mesh_seconds, **gym.timings},
                "target_message": gym.target_message,
                "program_message": gym.execution.message if gym.execution else None,
                "alignment_message": gym.alignment.message if gym.alignment else None,
                "score_message": gym.score.message if gym.score else None,
            }

        with ThreadPoolExecutor(max_workers=settings.workers) as pool:
            for row, profile in pool.map(replay_one, keys):
                rows.append(row)
                diagnostics[row.checkpoint][row.cloud.stem] = profile
                if len(rows) % _PROGRESS_INTERVAL == 0:
                    print(f"replayed {len(rows)}/{len(keys)} rows", file=sys.stderr, flush=True)

        row_bytes = b"".join(map(model._canonical_row, rows))
        provenance = {
            "source": cadrecode.REPO,
            "config": cadrecode.CONFIG,
            "revision": cadrecode.REVISION,
            "licence": cadrecode.LICENCE,
            "licence_url": references._LICENCE_URL,
            "attribution": _ATTRIBUTION,
        }
        summary: dict[str, JsonValue] = {
            **provenance,
            **_summarize(rows, selected),
            "version": 1,
            "corpus_programs": inputs.manifest.corpus_programs,
            "reference_manifest_sha256": manifest.reference_manifest_sha256,
            "cloud_manifest_sha256": pins.cloud_manifest_sha256,
            "prediction_manifest_sha256": manifest.prediction_manifest_sha256,
            "mesh_manifest_sha256": references._sha(_canonical(manifest)),
            "checkpoint_sources": {
                name: source.model_dump(mode="json") for name, source in pins.checkpoints.items()
            },
            "cloud_recipe": inputs.manifest.recipe.model_dump(mode="json"),
            "mesh_recipe": manifest.recipe.model_dump(mode="json"),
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
                    "seconds": time.monotonic() - started,
                    "jobs": {checkpoint: dict(jobs) for checkpoint, jobs in diagnostics.items()},
                }
            )
            + b"\n",
        )
    return summary


def _main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    capture = actions.add_parser("capture", help="freeze local Cadrille predictions")
    capture.add_argument("--assets", type=Path, required=True)
    mesh = actions.add_parser("mesh", help="freeze oracle meshes of captured Cadrille predictions")
    mesh.add_argument("--timeout", type=float, default=oracle_run.DEFAULT_TIMEOUT)
    replay = actions.add_parser("replay", help="verify and grade the frozen predictions offline")
    replay.add_argument("--out", type=Path, required=True)
    defaults = _ReplaySettings()
    for stage in ("target", "program", "alignment", "score"):
        replay.add_argument(
            f"--{stage}-timeout", type=float, default=getattr(defaults, f"{stage}_timeout")
        )
    replay.add_argument("--workers", type=int, default=defaults.workers)
    report = actions.add_parser("report", help="render the report from the verified replay pins")
    report.add_argument("--replay", type=Path, default=PINNED_REPLAY)
    report.add_argument("--out", type=Path, required=True)
    for action in (capture, mesh, replay):
        action.add_argument("--bundle", type=Path, required=True)
        action.add_argument("--c2", type=Path, required=True)
        action.add_argument("--frozen", type=Path, required=True)
        action.add_argument("--stem", action="append", default=[])
    args = parser.parse_args(argv)
    interrupts = _Interrupts()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, interrupts.receive)
    try:
        if args.action == "report":
            write_report(args.replay, args.out)
            return 0
        if args.action == "replay":
            summary = _replay(
                args.bundle,
                args.c2,
                args.frozen,
                args.out,
                args.stem,
                _ReplaySettings(
                    target_timeout=args.target_timeout,
                    program_timeout=args.program_timeout,
                    alignment_timeout=args.alignment_timeout,
                    score_timeout=args.score_timeout,
                    workers=args.workers,
                ),
            )
            print(f"{summary['records']} replayed rows, {summary['digest']}")
            return 0
        if args.action == "mesh":
            manifest = _capture_meshes(
                args.bundle, args.c2, args.frozen, args.stem, args.timeout, interrupts
            )
            meshed = sum(
                row.mesh.oracle is not None and row.mesh.oracle.mesh.status == "ok"
                for row in manifest.rows
            )
            print(f"{len(manifest.rows)} mesh records, {meshed} complete meshes")
            return 0
        rows = _capture(
            args.bundle, args.c2, args.frozen, args.assets.resolve(), args.stem, interrupts
        )
    except _Interrupted as exc:
        return 128 + exc.signum
    except (OSError, EOFError, ValueError, SandboxUnavailable, oracle_run.ZygoteUnavailable) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    extracted = sum(row.status == "ok" for row in rows.values())
    print(f"{len(rows)} prediction records, {extracted} extracted programs")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
