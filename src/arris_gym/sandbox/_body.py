"""The body job: read a program's body bytes back, check and measure them.

Called by the zygote's dispatch (`sandbox/_zygote.py`) inside an isolated
body worker, under the same limits as a program worker, never in the
caller's process: the bytes came from a program worker, which a program
controls, so reading them is a kernel call on hostile input (ADR-0002). The
worker reads them into a fresh model, runs `check(body, "full")` and the
measures, and writes one `BodyFrame` to the result pipe. Private.
"""

from __future__ import annotations

import math
import os
import re
from itertools import combinations

import arris
from pydantic import BaseModel, ConfigDict, FiniteFloat

from arris_gym.describe._records import DescriptionFrame, FaceGraph, SurfaceFrame, SurfaceRecord
from arris_gym.sandbox._frame import BodyFrame, TransformFrame
from arris_gym.sandbox._program import exception_line, read_all, refusal_of, write_frame
from arris_gym.sandbox.outcome import Measures, Status

# The level of the checker every delivered body must pass.
CHECK_LEVEL = "full"
# The message of a body that `read_body` accepted and the full check did not:
# the violations themselves are the checker's words.
FAILED_FULL_CHECK = f'the body read back fails check(body, "{CHECK_LEVEL}")'

# A readback and the full checker report from the same fresh model.
type CheckedBody = tuple[arris.Model, arris.Body, arris.Report]

# The AP214 writer emits one of these entities per outer shell, including
# when that shell contains cavities. Match entity records only.
_STEP_SOLID = re.compile(r"^#[0-9]+ = (?:MANIFOLD_SOLID_BREP|BREP_WITH_VOIDS)\(", re.MULTILINE)


class TransformJob(BaseModel):
    """A body in source coordinates, uniform scale about zero and world translation."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        ser_json_bytes="base64",
        val_json_bytes="base64",
        ser_json_inf_nan="constants",
    )

    body: bytes
    scale: float
    translation: tuple[FiniteFloat, FiniteFloat, FiniteFloat]


def _solid_count(model: arris.Model, body: arris.Body, shells: int) -> int | None:
    if shells == 1:
        return 1
    try:
        step = model.write_step([body])
    except arris.StepError:
        # A checked body can have a form the STEP writer cannot represent.
        return None
    return sum(1 for _ in _STEP_SOLID.finditer(step))


def _violations(report: arris.Report) -> tuple[str, ...]:
    """The checker's violations, each as the kernel writes it."""
    return tuple(str(v) for v in report.violations)


def _measures(
    model: arris.Model, body: arris.Body, report: arris.Report, *, tight_bounds: bool
) -> Measures:
    mass = model.mass_properties(body)
    bounds = model.tight_bounds(body) if tight_bounds else model.bounds(body)
    if bounds is None:
        raise ValueError("the kernel reports no bounds for the body")
    euler = report.euler
    if euler is None:
        raise ValueError("the kernel reports no Euler line for the body")
    kinds: dict[str, int] = {}
    for face in model.faces(body):
        kind = model.surface(face).kind
        kinds[kind] = kinds.get(kind, 0) + 1
    return Measures(
        volume=mass.volume,
        area=mass.area,
        centroid=mass.centroid,
        bounds=bounds,
        faces=euler.faces,
        shells=euler.shells,
        solids=_solid_count(model, body, euler.shells),
        genus=euler.genus,
        face_kinds=tuple(sorted(kinds.items())),
    )


def _read_checked(data: bytes) -> CheckedBody | BodyFrame:
    model = arris.Model()
    try:
        body = model.read_body(data).body
    except arris.BodyRejectedError as error:
        return BodyFrame(
            status=Status.CHECKER_FAIL,
            message=str(error),
            measures=None,
            violations=_violations(error.report),
            refusal=refusal_of(error),
        )
    report = model.check(body, CHECK_LEVEL)
    if not report.ok:
        return BodyFrame(
            status=Status.CHECKER_FAIL,
            message=FAILED_FULL_CHECK,
            measures=None,
            violations=_violations(report),
        )
    return model, body, report


def _verdict(data: bytes, *, tight_bounds: bool) -> BodyFrame:
    checked = _read_checked(data)
    if isinstance(checked, BodyFrame):
        return checked
    model, body, report = checked
    return BodyFrame(
        status=Status.OK,
        message="",
        measures=_measures(model, body, report, tight_bounds=tight_bounds),
        violations=(),
    )


def verdict(data: bytes, *, tight_bounds: bool = False) -> BodyFrame:
    """What the body bytes `data` are: ok with measures, checker_fail, or runtime.

    `BodyRejectedError` from `read_body` is `checker_fail` with its report's
    violations, as is a body the full check refuses; any other error, while
    reading or measuring, is `runtime` with Python's own line for it. Never
    raises.
    """
    try:
        return _verdict(data, tight_bounds=tight_bounds)
    except BaseException as error:  # noqa: BLE001 - MemoryError and the kernel's other refusals
        return _runtime(error)


def _runtime(error: BaseException) -> BodyFrame:
    return BodyFrame(
        status=Status.RUNTIME,
        message=exception_line(error),
        measures=None,
        violations=(),
        refusal=refusal_of(error) if isinstance(error, arris.ArrisError) else None,
        out_of_memory=isinstance(error, MemoryError),
    )


def _surface_record(surface: arris.SurfaceInfo) -> SurfaceRecord:
    frame = surface.frame
    return SurfaceRecord(
        kind=surface.kind,
        frame=None
        if frame is None
        else SurfaceFrame(origin=frame.origin, x=frame.x, y=frame.y, z=frame.z),
        origin=surface.origin,
        normal=surface.normal,
        axis=surface.axis,
        radius=surface.radius,
        major_radius=surface.major_radius,
        minor_radius=surface.minor_radius,
        half_angle=surface.half_angle,
    )


def _face_graph(model: arris.Model, body: arris.Body) -> FaceGraph:
    by_surface = [(face, _surface_record(model.surface(face))) for face in model.faces(body)]
    # Stable sort keeps the readback's face traversal order for bit-identical records.
    by_surface.sort(key=lambda item: item[1].order_key())
    local_indices = {face.index: index for index, (face, _) in enumerate(by_surface)}
    edges = {edge.index: edge for face, _ in by_surface for edge in model.edges_of(face)}
    pairs: set[tuple[int, int]] = set()
    for edge_index in sorted(edges):
        faces = {local_indices[face.index] for face in model.faces_of(body, edges[edge_index])}
        pairs.update(combinations(sorted(faces), 2))
    return FaceGraph(
        faces=tuple(surface for _, surface in by_surface),
        adjacency=tuple(sorted(pairs)),
    )


def _description(data: bytes) -> DescriptionFrame:
    try:
        checked = _read_checked(data)
        if not isinstance(checked, BodyFrame):
            model, body, report = checked
            return DescriptionFrame(
                status=Status.OK,
                message="",
                measures=_measures(model, body, report, tight_bounds=False),
                violations=(),
                geometry=_face_graph(model, body),
            )
    except BaseException as error:  # noqa: BLE001 - MemoryError and the kernel's other refusals
        checked = _runtime(error)
    return DescriptionFrame(
        status=checked.status,
        message=checked.message,
        measures=None,
        violations=checked.violations,
        out_of_memory=checked.out_of_memory,
        geometry=None,
    )


def _transform(data: bytes) -> TransformFrame:
    try:
        job = TransformJob.model_validate_json(data)
        if not math.isfinite(job.scale) or job.scale <= 0.0:
            raise ValueError("the body scale must be finite and positive")
        model = arris.Model()
        body = model.read_body(job.body).body
        scaled, _ = model.scale_body(body, job.scale)
        moved, _ = model.transform(scaled, job.translation)
        delivered = model.write_body(moved)
    except arris.ArrisError as error:
        return TransformFrame(refusal=refusal_of(error))
    except BaseException as error:  # noqa: BLE001 - the worker reports MemoryError too
        return TransformFrame(checked=_runtime(error))
    checked = verdict(delivered)
    return TransformFrame(
        checked=checked, body=delivered if checked.status is not Status.RUNTIME else None
    )


def execute(payload_fd: int, result_fd: int, *, tight_bounds: bool = False) -> None:
    """Read the body bytes on `payload_fd`; write one frame to `result_fd`."""
    worker = os.getpid()  # a forked child writes no frame (`write_frame`)
    write_frame(result_fd, verdict(read_all(payload_fd), tight_bounds=tight_bounds), worker)


def execute_transform(payload_fd: int, result_fd: int) -> None:
    """Read a transform job and deliver one native refusal or a checked readback."""
    worker = os.getpid()
    write_frame(result_fd, _transform(read_all(payload_fd)), worker)


def execute_description(payload_fd: int, result_fd: int) -> None:
    """Deliver checked description records from body bytes or the checker's diagnostics."""
    worker = os.getpid()
    write_frame(result_fd, _description(read_all(payload_fd)), worker)
