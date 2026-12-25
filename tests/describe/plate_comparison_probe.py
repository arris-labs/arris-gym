"""Evaluate the proposed plate proof in an isolated comparison worker."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass

import arris
from pydantic import BaseModel, ConfigDict

from arris_gym.describe._cylinder import prove_cylinder_collection
from arris_gym.describe._plate import (
    PlateBoundary,
    ProvedBoundary,
    compare_proved_boundaries,
    prove_plate_boundary,
)
from arris_gym.describe._records import BoundaryGrade
from arris_gym.describe._witness import _interior_horizontal_witness
from arris_gym.sandbox import _comparison, _zygote
from arris_gym.sandbox._comparison import ComparisonJob, IncompleteTrim
from arris_gym.sandbox._frame import BodyFrame
from arris_gym.sandbox._program import read_all, write_frame


class PlateProbeFrame(BaseModel):
    """The proposed grade, optional witness height and per-body trim diagnostics."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    grade: BoundaryGrade
    witness_height: float | None = None
    candidate_incomplete_trim: IncompleteTrim | None = None
    target_incomplete_trim: IncompleteTrim | None = None


@dataclass(frozen=True)
class _Readback:
    native: str
    boundary: ProvedBoundary | None
    incomplete_trim: IncompleteTrim | None = None


def _readback(data: bytes) -> _Readback:
    checked = _comparison._read_checked(data)
    assert not isinstance(checked, BodyFrame), checked
    model, body, report = checked
    assert not report.unchecked, report.unchecked
    native = _comparison._write_native(checked)
    assert isinstance(native, str), native
    evidence = _comparison._trim_evidence(checked, native)
    assert isinstance(evidence, (arris.TrimEvidence, IncompleteTrim)), evidence
    if isinstance(evidence, IncompleteTrim):
        return _Readback(native, None, evidence)
    boundary: ProvedBoundary | None = prove_plate_boundary(model, body, native, evidence)
    if boundary is None:
        boundary = prove_cylinder_collection(model, body, native, evidence)
    return _Readback(native, boundary)


def _witness(checked: _Readback, other: _Readback) -> float | None:
    if checked.boundary is not None or not isinstance(other.boundary, PlateBoundary):
        return None
    exterior = other.boundary.exterior
    return _interior_horizontal_witness(
        checked.native, exterior.min_corner[2], exterior.max_corner[2]
    )


def _compare(payload_fd: int, result_fd: int) -> None:
    worker = os.getpid()
    job = ComparisonJob.model_validate_json(read_all(payload_fd))
    candidate, target = _readback(job.candidate), _readback(job.target)
    grade = compare_proved_boundaries(candidate.boundary, target.boundary)
    height = _witness(candidate, target)
    if height is None:
        height = _witness(target, candidate)
    if height is not None:
        grade = BoundaryGrade.DIFFERENT
    frame = PlateProbeFrame(
        grade=grade,
        witness_height=height,
        candidate_incomplete_trim=candidate.incomplete_trim,
        target_incomplete_trim=target.incomplete_trim,
    )
    write_frame(result_fd, frame, worker)


if __name__ == "__main__":
    _zygote._HANDLERS[_zygote.JobKind.COMPARE_BODIES] = _compare
    sys.exit(_zygote.main(sys.argv))
