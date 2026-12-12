"""The step job: read a STEP text into a fresh model for independent readback.

Called by the zygote's dispatch (`sandbox/_zygote.py`) inside an isolated
step worker, under the same limits as a program worker, never in the
caller's process: a target's STEP is the output of a hostile program, so
reading it is a kernel call on hostile input (ADR-0011). For several solids
the worker verifies shared placement, separation and preservation before
delivering one body's bytes and the component expectations (ADR-0048).
Private.
"""

from __future__ import annotations

import math
import os
from itertools import combinations

import arris

from arris_gym.sandbox import _body
from arris_gym.sandbox._frame import CompoundMeasures, StepFrame
from arris_gym.sandbox._program import (
    TEXT_ERRORS,
    exception_line,
    read_all,
    refusal_of,
    write_frame,
)
from arris_gym.sandbox.outcome import ArrisRefusal, Measures, Status

# ADR-0048: relative allowance for measured totals, with a unit floor on
# the scale for coordinates. Placements and counts are compared exactly.
_PRESERVATION_REL = 1e-12
_IDENTITY = ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))


class _PolicyError(ValueError):
    """The STEP lacks evidence required to admit it as one target."""


def payload(step: str) -> bytes:
    """A step job's payload: the STEP text, encoded so that every string round-trips."""
    return step.encode("utf-8", TEXT_ERRORS)


def _solid_refusal(refusal: arris.Refusal) -> ArrisRefusal:
    """A solid's refusal as the kernel gives it: kind, message, the STEP instance."""
    return ArrisRefusal(
        kind=refusal.kind, message=refusal.message, entities=(f"#{refusal.entity}",)
    )


def _failure(
    status: Status,
    message: str,
    refusal: ArrisRefusal | None = None,
    *,
    error: BaseException | None = None,
) -> StepFrame:
    return StepFrame(
        status=status,
        message=message,
        refusal=refusal,
        body=None,
        out_of_memory=isinstance(error, MemoryError),
    )


def _occurrences(roots: list[arris.Occurrence]) -> list[arris.Occurrence]:
    """Occurrences in root-first order, visiting siblings in the wheel's order."""
    pending = list(reversed(roots))
    occurrences = []
    while pending:
        occurrence = pending.pop()
        occurrences.append(occurrence)
        pending.extend(reversed(occurrence.children))
    return occurrences


def _check_placement(occurrence: arris.Occurrence, *, root: bool) -> None:
    placement = occurrence.placement
    product = occurrence.product
    if placement is None:
        raise _PolicyError(f"the STEP product #{product} has no placement")
    if len(placement) != 4 or any(
        len(row) != 4 or any(not math.isfinite(value) for value in row) for row in placement
    ):
        raise _PolicyError(f"the STEP product #{product} requires a finite 4 by 4 placement")
    if any(
        value != identity
        for i, (row, identity_row) in enumerate(zip(placement, _IDENTITY, strict=True))
        for j, (value, identity) in enumerate(zip(row, identity_row, strict=True))
        if root or i == 3 or j != 3
    ):
        required = "identity" if root else "identity or pure translation"
        raise _PolicyError(f"the STEP product #{product} requires an {required} placement")


def _check_products(
    roots: list[arris.Occurrence], occurrences: list[arris.Occurrence], solid_count: int
) -> None:
    if len(roots) != 1:
        raise _PolicyError(
            f"the STEP has {len(roots)} product roots; a compound target requires one"
        )
    products: set[int] = set()
    indices: set[int] = set()
    for i, occurrence in enumerate(occurrences):
        product = occurrence.product
        if product is None:
            raise _PolicyError("a STEP occurrence has no product ID")
        if product in products:
            raise _PolicyError(f"the STEP repeats product #{product}")
        products.add(product)
        _check_placement(occurrence, root=i == 0)
        owned = occurrence.solids
        if occurrence.children:
            if owned:
                raise _PolicyError(f"the STEP product #{product} owns both solids and children")
        elif not owned:
            raise _PolicyError(f"the STEP leaf product #{product} owns no solids")
        for index in owned:
            if not 0 <= index < solid_count:
                raise _PolicyError(
                    f"the STEP product #{product} owns out-of-range solid index {index}"
                )
            if index in indices:
                raise _PolicyError(f"the STEP repeats solid index {index}")
            indices.add(index)
    if len(indices) != solid_count:
        raise _PolicyError("the STEP product tree does not cover every solid index")


def _checked_measures(model: arris.Model, body: arris.Body, subject: str) -> Measures:
    report = model.check(body, _body.CHECK_LEVEL)
    if not report.ok:
        raise _PolicyError(f"{subject} fails the full check")
    return _body._measures(model, body, report, tight_bounds=False)


def _expected_measures(parts: list[Measures]) -> CompoundMeasures:
    # Parts are already in the order of StepRead.solids. Bounds include the
    # same padding as the body worker's query.
    volume = math.fsum(part.volume for part in parts)
    area = math.fsum(part.area for part in parts)
    x, y, z = (
        math.fsum(part.volume * part.centroid[axis] for part in parts) / volume for axis in range(3)
    )
    left, front, bottom = (min(part.bounds[0][axis] for part in parts) for axis in range(3))
    right, back, top = (max(part.bounds[1][axis] for part in parts) for axis in range(3))
    return CompoundMeasures(
        volume=volume,
        area=area,
        centroid=(x, y, z),
        bounds=((left, front, bottom), (right, back, top)),
        solids=len(parts),
        shells=sum(part.shells for part in parts),
    )


def preservation_failure(expected: CompoundMeasures, measured: Measures) -> str | None:
    """The first compound preservation failure, or None if the measured body agrees."""
    for field, value, target in (
        ("volume", measured.volume, expected.volume),
        ("area", measured.area, expected.area),
    ):
        if value <= 0 or not math.isclose(value, target, rel_tol=_PRESERVATION_REL):
            return f"does not preserve component {field}"
    for field, measured_coords, expected_coords in (
        ("centroid", measured.centroid, expected.centroid),
        (
            "bounds",
            (*measured.bounds[0], *measured.bounds[1]),
            (*expected.bounds[0], *expected.bounds[1]),
        ),
    ):
        if any(
            not math.isclose(value, target, rel_tol=_PRESERVATION_REL, abs_tol=_PRESERVATION_REL)
            for value, target in zip(measured_coords, expected_coords, strict=True)
        ):
            return f"does not preserve component {field}"
    if measured.solids is None:
        return "has an unknown material piece count"
    if measured.solids != expected.solids:
        return "does not preserve the material piece count"
    if measured.shells != expected.shells:
        return "does not preserve the shell count"
    return None


def _compound(
    model: arris.Model, roots: list[arris.Occurrence], solids: list[arris.StepSolid]
) -> StepFrame:
    occurrences = _occurrences(roots)
    for occurrence in occurrences:
        if occurrence.placement_refusal is not None:
            refusal = _solid_refusal(occurrence.placement_refusal)
            return _failure(Status.ARRIS_REFUSAL, refusal.message, refusal)
    _check_products(roots, occurrences, len(solids))

    file_ids: set[int] = set()
    bodies: list[arris.Body] = []
    for solid in solids:
        subject = f"the STEP solid #{solid.file_id}"
        body = solid.body
        if body is None:
            raise _PolicyError(f"{subject} has neither a body nor a refusal")
        if solid.file_id in file_ids or solid.instance != 0:
            raise _PolicyError(f"{subject} is reused")
        file_ids.add(solid.file_id)
        bodies.append(body)

    parts: list[Measures] = []
    for solid, body in zip(solids, bodies, strict=True):
        subject = f"the STEP solid #{solid.file_id}"
        part = _checked_measures(model, body, subject)
        if part.solids is None:
            raise _PolicyError(f"{subject} has an unknown material piece count")
        if part.solids != 1:
            raise _PolicyError(f"{subject} must contain exactly one material piece")
        if not (
            math.isfinite(part.volume)
            and part.volume > 0
            and math.isfinite(part.area)
            and part.area > 0
            and all(math.isfinite(value) for value in part.centroid)
            and all(math.isfinite(value) for corner in part.bounds for value in corner)
        ):
            raise _PolicyError(f"{subject} has invalid measures for compound preservation")
        parts.append(part)

    for i, j in combinations(range(len(bodies)), 2):
        kind = model.interference(bodies[i], bodies[j]).kind
        if kind != "apart":
            raise _PolicyError(
                f"the STEP solids at indices {i} and {j} are {kind}; they must be apart"
            )

    expected = _expected_measures(parts)
    combined, _ = model.fuse_many(bodies)
    measured = _checked_measures(model, combined, "the combined STEP body")
    if (failure := preservation_failure(expected, measured)) is not None:
        raise _PolicyError(f"the combined STEP body {failure}")
    return StepFrame(
        status=Status.OK,
        message="",
        refusal=None,
        body=model.write_body(combined),
        compound=expected,
    )


def classify(step: str) -> StepFrame:
    """Read `step` into a fresh model for independent readback. Never raises.

    A single solid retains its body bytes. Several solids must share proven
    placement, be apart and survive combination. Native refusals retain
    their kind, message and entities, with solid refusals first in file
    order. Missing or unsupported evidence is `runtime`.
    """
    try:
        model = arris.Model()
        imported = model.read_step(step)
        solids = imported.solids
        for solid in solids:
            if solid.refusal is not None:
                refusal = _solid_refusal(solid.refusal)
                return _failure(Status.ARRIS_REFUSAL, refusal.message, refusal)
        if not solids:
            return _failure(Status.RUNTIME, "the STEP holds 0 solids; a target requires a body")
        if len(solids) > 1:
            return _compound(model, imported.products, solids)
        solid = solids[0]
        if solid.body is None:
            return _failure(Status.RUNTIME, "the STEP's solid has neither a body nor a refusal")
        data = model.write_body(solid.body)
        return StepFrame(status=Status.OK, message="", refusal=None, body=data)
    except arris.ArrisError as error:
        refusal = refusal_of(error)
        return _failure(Status.ARRIS_REFUSAL, refusal.message, refusal)
    except _PolicyError as error:
        return _failure(Status.RUNTIME, str(error))
    except BaseException as error:  # noqa: BLE001 - MemoryError, text the kernel cannot take
        return _failure(Status.RUNTIME, exception_line(error), error=error)


def execute(payload_fd: int, result_fd: int) -> None:
    """Read the STEP text on `payload_fd`; write one frame to `result_fd`."""
    worker = os.getpid()
    write_frame(result_fd, classify(read_all(payload_fd).decode("utf-8", TEXT_ERRORS)), worker)
