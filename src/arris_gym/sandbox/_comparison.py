"""Comparison job transport and checked readback in the comparison worker."""

from __future__ import annotations

import os
from typing import Self

import arris
from pydantic import BaseModel, ConfigDict, Field, model_validator

from arris_gym.describe._cylinder import prove_cylinder_collection
from arris_gym.describe._plate import (
    PlateBoundary,
    ProvedBoundary,
    compare_proved_boundaries,
    prove_plate_boundary,
)
from arris_gym.describe._records import BoundaryGrade
from arris_gym.describe._witness import _interior_horizontal_witness
from arris_gym.sandbox import _body
from arris_gym.sandbox._frame import BodyFrame
from arris_gym.sandbox._program import read_all, refusal_of, write_frame
from arris_gym.sandbox.outcome import ArrisRefusal, Status


class ComparisonJob(BaseModel):
    """The candidate and private target body bytes, in that order."""

    model_config = ConfigDict(
        frozen=True, extra="forbid", ser_json_bytes="base64", val_json_bytes="base64", strict=True
    )

    candidate: bytes
    target: bytes


class IncompleteTrim(BaseModel):
    """The native reason and local entity reported for incomplete trim evidence."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    reason: str | None
    entity: tuple[str, int] | None


class ComparisonFrame(BaseModel):
    """A grade or readback failures, with each side's proof diagnostics."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    grade: BoundaryGrade | None
    candidate_failure: BodyFrame | None
    target_failure: BodyFrame | None
    candidate_serialization_refusal: ArrisRefusal | None = None
    target_serialization_refusal: ArrisRefusal | None = None
    candidate_trim_refusal: ArrisRefusal | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    target_trim_refusal: ArrisRefusal | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    candidate_incomplete_trim: IncompleteTrim | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    target_incomplete_trim: IncompleteTrim | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        failures = self.candidate_failure, self.target_failure
        if (self.grade is None) != any(failure is not None for failure in failures):
            raise ValueError("a grade requires two successful readbacks")
        if any(failure is not None and failure.status is Status.OK for failure in failures):
            raise ValueError("a readback failure requires a failure status")
        for serialization, trim, incomplete in (
            (
                self.candidate_serialization_refusal,
                self.candidate_trim_refusal,
                self.candidate_incomplete_trim,
            ),
            (
                self.target_serialization_refusal,
                self.target_trim_refusal,
                self.target_incomplete_trim,
            ),
        ):
            count = sum(diagnostic is not None for diagnostic in (serialization, trim, incomplete))
            if count > 1:
                raise ValueError("each body has at most one proof diagnostic")
            if (serialization is not None or trim is not None) and (
                self.grade is not BoundaryGrade.UNDECIDED
            ):
                raise ValueError("a native proof refusal requires an undecided grade")
            if incomplete is not None and self.grade not in (
                BoundaryGrade.UNDECIDED,
                BoundaryGrade.DIFFERENT,
            ):
                raise ValueError(
                    "incomplete trim requires an undecided grade or a proven difference"
                )
        if (
            self.grade is BoundaryGrade.DIFFERENT
            and self.candidate_incomplete_trim is not None
            and self.target_incomplete_trim is not None
        ):
            raise ValueError("a proven difference requires complete trim on at least one side")
        return self


def _read_checked(data: bytes) -> _body.CheckedBody | BodyFrame:
    try:
        return _body._read_checked(data)
    except BaseException as error:  # noqa: BLE001 - decoder refusals and MemoryError
        return _body._runtime(error)


def _write_native(checked: _body.CheckedBody) -> str | ArrisRefusal:
    model, body, _ = checked
    try:
        return model.write_body_json(body)
    except arris.ArrisError as error:
        return refusal_of(error)


def _trim_evidence(
    checked: _body.CheckedBody, native: str | ArrisRefusal
) -> arris.TrimEvidence | IncompleteTrim | ArrisRefusal | None:
    if isinstance(native, ArrisRefusal):
        return None
    model, body, _ = checked
    try:
        evidence = model.world_trim_images(body)
    except arris.ArrisError as error:
        return refusal_of(error)
    if evidence.complete:
        return evidence
    entity = evidence.entity
    return IncompleteTrim(
        reason=evidence.reason,
        entity=None if entity is None else (type(entity).__name__, entity.index),
    )


def _prove_boundary(
    checked: _body.CheckedBody,
    native: str | ArrisRefusal,
    trim: arris.TrimEvidence | IncompleteTrim | ArrisRefusal | None,
) -> ProvedBoundary | None:
    if not isinstance(native, str) or not isinstance(trim, arris.TrimEvidence):
        return None
    model, body, _ = checked
    plate = prove_plate_boundary(model, body, native, trim)
    return plate if plate is not None else prove_cylinder_collection(model, body, native, trim)


def _differs_from_plate(
    native: str | ArrisRefusal,
    trim: arris.TrimEvidence | IncompleteTrim | ArrisRefusal | None,
    other: ProvedBoundary | None,
) -> bool:
    if (
        not isinstance(native, str)
        or not isinstance(trim, (arris.TrimEvidence, IncompleteTrim))
        or not isinstance(other, PlateBoundary)
    ):
        return False
    exterior = other.exterior
    return (
        _interior_horizontal_witness(native, exterior.min_corner[2], exterior.max_corner[2])
        is not None
    )


def _grade(candidate: _body.CheckedBody, target: _body.CheckedBody) -> ComparisonFrame:
    _, _, candidate_report = candidate
    _, _, target_report = target
    if candidate_report.unchecked or target_report.unchecked:
        return ComparisonFrame(
            grade=BoundaryGrade.UNDECIDED, candidate_failure=None, target_failure=None
        )

    candidate_json = _write_native(candidate)
    target_json = _write_native(target)
    candidate_trim = _trim_evidence(candidate, candidate_json)
    target_trim = _trim_evidence(target, target_json)
    candidate_boundary = _prove_boundary(candidate, candidate_json, candidate_trim)
    target_boundary = _prove_boundary(target, target_json, target_trim)
    grade = compare_proved_boundaries(candidate_boundary, target_boundary)
    if grade is BoundaryGrade.UNDECIDED and (
        _differs_from_plate(candidate_json, candidate_trim, target_boundary)
        or _differs_from_plate(target_json, target_trim, candidate_boundary)
    ):
        grade = BoundaryGrade.DIFFERENT
    return ComparisonFrame(
        grade=grade,
        candidate_failure=None,
        target_failure=None,
        candidate_serialization_refusal=(
            candidate_json if isinstance(candidate_json, ArrisRefusal) else None
        ),
        target_serialization_refusal=(
            target_json if isinstance(target_json, ArrisRefusal) else None
        ),
        candidate_trim_refusal=candidate_trim if isinstance(candidate_trim, ArrisRefusal) else None,
        target_trim_refusal=target_trim if isinstance(target_trim, ArrisRefusal) else None,
        candidate_incomplete_trim=(
            candidate_trim if isinstance(candidate_trim, IncompleteTrim) else None
        ),
        target_incomplete_trim=target_trim if isinstance(target_trim, IncompleteTrim) else None,
    )


def execute(payload_fd: int, result_fd: int) -> None:
    """Check both bodies in fresh models and return the grade their evidence proves."""
    worker = os.getpid()
    job = ComparisonJob.model_validate_json(read_all(payload_fd))
    candidate = _read_checked(job.candidate)
    target = _read_checked(job.target)
    if isinstance(candidate, BodyFrame) or isinstance(target, BodyFrame):
        frame = ComparisonFrame(
            grade=None,
            candidate_failure=candidate if isinstance(candidate, BodyFrame) else None,
            target_failure=target if isinstance(target, BodyFrame) else None,
        )
    else:
        frame = _grade(candidate, target)
    write_frame(result_fd, frame, worker)
