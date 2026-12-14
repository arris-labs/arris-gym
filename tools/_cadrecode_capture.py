"""Typed capture outcomes for CAD-Recode's isolated paired export."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    StringConstraints,
    ValidationError,
    model_validator,
)

import oracle_run
from arris_gym.fidelity import OracleStatus, OracleVersions, program_sha256
from arris_gym.sandbox import Status, _exec
from arris_gym.sandbox._run import ended
from arris_gym.sandbox._target import step_sha256
from arris_gym.sandbox._zygote import Outcome

_CONFIG = ConfigDict(frozen=True, extra="forbid")
_WORKER = "CAD-Recode oracle worker"
_WORKER_STATUSES = frozenset(
    {OracleStatus.OK, OracleStatus.SYNTAX, OracleStatus.RUNTIME, OracleStatus.NO_RESULT}
)
_PREDICTION_MESH_STATUSES = _WORKER_STATUSES | {OracleStatus.INVALID}
_MESHED_STATUSES = frozenset({OracleStatus.OK, OracleStatus.INVALID})
type Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
type Coordinate = Annotated[float, Field(strict=True, allow_inf_nan=False)]
type Point = tuple[Coordinate, Coordinate, Coordinate]
type Index = Annotated[int, Field(strict=True, ge=0)]
type Count = Annotated[int, Field(strict=True, ge=0)]


class FaceMesh(BaseModel):
    """One face's world vertices and oriented triangles in face-local indexing."""

    model_config = _CONFIG

    vertices: tuple[Point, ...] = Field(min_length=3)
    triangles: tuple[tuple[Index, Index, Index], ...] = Field(min_length=1)
    triangle_count: Count

    @model_validator(mode="after")
    def _complete(self) -> Self:
        if len(self.triangles) != self.triangle_count:
            raise ValueError("the face lost triangles")
        for a, b, c in self.triangles:
            if max(a, b, c) >= len(self.vertices) or len({a, b, c}) != 3:
                raise ValueError("a triangle has invalid vertex indices")
        return self


class SolidMesh(BaseModel):
    """One solid's complete, ordered face meshes."""

    model_config = _CONFIG

    faces: tuple[FaceMesh, ...] = Field(min_length=1)
    face_count: Count

    @model_validator(mode="after")
    def _complete(self) -> Self:
        if len(self.faces) != self.face_count:
            raise ValueError("the solid lost faces")
        return self


class ReferenceMesh(BaseModel):
    """One world-space mesh with every triangle attributable to a solid and face.

    Triangle winding gives the world-space face normals for later sampling.
    """

    model_config = _CONFIG

    solids: tuple[SolidMesh, ...] = Field(min_length=1)


class StepExport(BaseModel):
    """The blanked STEP text and its verified full-file and DATA-section hashes."""

    model_config = _CONFIG

    text: str
    sha256: Sha256
    data_sha256: Sha256

    @model_validator(mode="after")
    def _verified(self) -> Self:
        if self.sha256 != hashlib.sha256(self.text.encode("ascii")).hexdigest():
            raise ValueError("the STEP differs from its full-file hash")
        if self.data_sha256 != step_sha256(self.text):
            raise ValueError("the STEP differs from its DATA-section hash")
        return self


class Stage[Payload](BaseModel):
    """A capture stage's payload, native error message or unavailable prerequisite."""

    model_config = _CONFIG

    status: Literal["ok", "failed", "unavailable"]
    message: str = ""
    payload: Payload | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if (self.status == "ok") != (self.payload is not None and not self.message):
            raise ValueError("only a successful stage has a payload")
        if self.status != "ok" and (self.payload is not None or not self.message):
            raise ValueError("a stage without a payload has a diagnostic")
        return self


class PairedCapture(BaseModel):
    """One bounded oracle job's program outcome and independent capture stages."""

    model_config = _CONFIG

    status: OracleStatus
    message: str
    program_sha256: Sha256
    versions: OracleVersions | None = None
    solids: Count | None = None
    export: Stage[StepExport]
    mesh: Stage[ReferenceMesh]


class PredictionMeshCapture[Payload](BaseModel):
    """The oracle's checked program outcome and independent complete mesh outcome."""

    model_config = _CONFIG

    status: OracleStatus
    message: str
    program_sha256: Sha256
    versions: OracleVersions | None = None
    solids: Annotated[int, Field(strict=True, gt=0)] | None = None
    mesh: Stage[Payload]

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if (self.versions is not None) != (self.status in _PREDICTION_MESH_STATUSES):
            raise ValueError("the oracle versions contradict the program outcome")
        has_solids = self.status in _MESHED_STATUSES
        if (self.solids is not None) != has_solids or (
            self.mesh.status != "unavailable"
        ) != has_solids:
            raise ValueError("the solid count or mesh stage contradicts the program outcome")
        if bool(self.message) != (self.status is not OracleStatus.OK):
            raise ValueError("the program diagnostic contradicts its outcome")
        return self


class _WorkerFrame(BaseModel):
    model_config = _CONFIG

    status: OracleStatus
    message: str
    program_sha256: Sha256
    versions: OracleVersions
    solids: Count | None
    export: JsonValue
    mesh: JsonValue


class _PredictionMeshFrame(BaseModel):
    model_config = _CONFIG

    status: OracleStatus
    message: str
    program_sha256: Sha256
    versions: OracleVersions
    solids: Count | None
    mesh: JsonValue


class _WorkerStage(BaseModel):
    model_config = _CONFIG

    message: str
    payload: JsonValue


def _stage[Payload: BaseModel](
    data: JsonValue, model: type[Payload], *, solids: int
) -> Stage[Payload]:
    try:
        raw = _WorkerStage.model_validate(data)
        if raw.payload is None:
            return Stage[Payload](status="failed", message=raw.message)
        payload = model.model_validate(raw.payload)
        if isinstance(payload, ReferenceMesh) and len(payload.solids) != solids:
            raise ValueError("the mesh lost solids")
        return Stage[Payload](status="ok", message=raw.message, payload=payload)
    except ValidationError as exc:
        # Keep the diagnostic without copying malformed geometry into it.
        detail = exc.errors(include_url=False, include_context=False, include_input=False)
        return Stage[Payload](status="failed", message=str(detail))
    except (ValueError, RecursionError) as exc:
        return Stage[Payload](status="failed", message=str(exc))


def parse_capture(outcome: Outcome, program: str, *, timeout: float) -> PairedCapture:
    """Return one validated capture for a job, even when it timed out or its frame is corrupt."""
    sha = program_sha256(program)

    def unavailable(
        status: OracleStatus, message: str, versions: OracleVersions | None = None
    ) -> PairedCapture:
        prerequisite = status.value
        return PairedCapture(
            status=status,
            message=message,
            program_sha256=sha,
            versions=versions,
            export=Stage(status="unavailable", message=prerequisite),
            mesh=Stage(status="unavailable", message=prerequisite),
        )

    # Stderr can carry machine diagnostics. It belongs outside the capture row.
    early = ended(replace(outcome, stderr=b""), _WORKER, timeout)
    if early is not None:
        status = OracleStatus.TIMEOUT if early.status is Status.TIMEOUT else OracleStatus.CRASH
        return unavailable(status, early.message)
    try:
        frame = _WorkerFrame.model_validate_json(outcome.data)
        if frame.program_sha256 != sha or frame.status not in _WORKER_STATUSES:
            raise ValueError("the frame contradicts its job")
        if frame.status is not OracleStatus.OK:
            if frame.solids is not None or frame.export is not None or frame.mesh is not None:
                raise ValueError("the frame carries geometry without a shape")
            return unavailable(frame.status, frame.message, frame.versions)
        if frame.solids is None or frame.message:
            raise ValueError("the shape outcome is incomplete")
    except (ValidationError, ValueError, RecursionError):
        return unavailable(OracleStatus.CRASH, f"the {_WORKER} delivered an invalid frame")

    return PairedCapture(
        status=frame.status,
        message=frame.message,
        program_sha256=sha,
        versions=frame.versions,
        solids=frame.solids,
        export=_stage(frame.export, StepExport, solids=frame.solids),
        mesh=_stage(frame.mesh, ReferenceMesh, solids=frame.solids),
    )


def reference_spec() -> _exec.ExecSpec:
    """Return the oracle zygote's paired export mode in its ordinary isolation."""
    spec = oracle_run.spec()
    return replace(spec, argv=(*spec.argv, "--cadrecode-reference"))


def prediction_mesh_spec() -> _exec.ExecSpec:
    """Return the isolated oracle zygote's checked prediction mesh mode."""
    spec = oracle_run.spec()
    return replace(spec, argv=(*spec.argv, "--cadrecode-prediction-mesh"))


def parse_prediction_mesh(
    outcome: Outcome, program: str, *, timeout: float
) -> PredictionMeshCapture[ReferenceMesh]:
    """Validate a prediction worker's frame or return its timeout or crash outcome."""
    sha = program_sha256(program)

    def unavailable(status: OracleStatus, message: str) -> PredictionMeshCapture[ReferenceMesh]:
        return PredictionMeshCapture[ReferenceMesh](
            status=status,
            message=message,
            program_sha256=sha,
            mesh=Stage(status="unavailable", message=status.value),
        )

    early = ended(replace(outcome, stderr=b""), _WORKER, timeout)
    if early is not None:
        status = OracleStatus.TIMEOUT if early.status is Status.TIMEOUT else OracleStatus.CRASH
        return unavailable(status, early.message)
    try:
        frame = _PredictionMeshFrame.model_validate_json(outcome.data)
        if frame.program_sha256 != sha or frame.status not in _PREDICTION_MESH_STATUSES:
            raise ValueError("the frame contradicts its job")
        if (frame.mesh is not None) != (frame.status in _MESHED_STATUSES):
            raise ValueError("the frame contradicts its mesh stage")
        if frame.solids is None:
            mesh = Stage[ReferenceMesh](status="unavailable", message=frame.status.value)
        else:
            mesh = _stage(frame.mesh, ReferenceMesh, solids=frame.solids)
        return PredictionMeshCapture[ReferenceMesh](
            status=frame.status,
            message=frame.message,
            program_sha256=sha,
            versions=frame.versions,
            solids=frame.solids,
            mesh=mesh,
        )
    except (ValueError, RecursionError):
        return unavailable(OracleStatus.CRASH, f"the {_WORKER} delivered an invalid frame")
