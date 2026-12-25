"""Comparison job transport and checked readback in the comparison worker."""

from __future__ import annotations

import os
from typing import Self

import arris
from pydantic import BaseModel, ConfigDict, Field, model_validator

from arris_gym.describe._cylinder import compare_cylinder_collections, prove_cylinder_collection
from arris_gym.describe._records import BoundaryGrade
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
    """A grade or readback failures, with proof diagnostics on undecided pairs."""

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
        for diagnostics in (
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
            count = sum(diagnostic is not None for diagnostic in diagnostics)
            if count and self.grade is not BoundaryGrade.UNDECIDED:
                raise ValueError("a proof diagnostic requires an undecided grade")
            if count > 1:
                raise ValueError("each body has at most one proof diagnostic")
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


def _grade(
    candidate: _body.CheckedBody, target: _body.CheckedBody, *, prove_cylinders: bool
) -> ComparisonFrame:
    candidate_model, candidate_body, candidate_report = candidate
    target_model, target_body, target_report = target
    grade = BoundaryGrade.UNDECIDED
    candidate_refusal = target_refusal = None
    candidate_trim = target_trim = None
    if not (candidate_report.unchecked or target_report.unchecked):
        candidate_json = _write_native(candidate)
        target_json = _write_native(target)
        candidate_refusal = candidate_json if isinstance(candidate_json, ArrisRefusal) else None
        target_refusal = target_json if isinstance(target_json, ArrisRefusal) else None
        candidate_trim = _trim_evidence(candidate, candidate_json)
        target_trim = _trim_evidence(target, target_json)
        if (
            prove_cylinders
            and isinstance(candidate_json, str)
            and isinstance(target_json, str)
            and isinstance(candidate_trim, arris.TrimEvidence)
            and isinstance(target_trim, arris.TrimEvidence)
        ):
            grade = compare_cylinder_collections(
                prove_cylinder_collection(
                    candidate_model, candidate_body, candidate_json, candidate_trim
                ),
                prove_cylinder_collection(target_model, target_body, target_json, target_trim),
            )
    return ComparisonFrame(
        grade=grade,
        candidate_failure=None,
        target_failure=None,
        candidate_serialization_refusal=candidate_refusal,
        target_serialization_refusal=target_refusal,
        candidate_trim_refusal=candidate_trim if isinstance(candidate_trim, ArrisRefusal) else None,
        target_trim_refusal=target_trim if isinstance(target_trim, ArrisRefusal) else None,
        candidate_incomplete_trim=(
            candidate_trim if isinstance(candidate_trim, IncompleteTrim) else None
        ),
        target_incomplete_trim=target_trim if isinstance(target_trim, IncompleteTrim) else None,
    )


def execute(payload_fd: int, result_fd: int, *, prove_cylinders: bool = False) -> None:
    """Check both bodies in fresh models and grade cylinders only in the proof probe."""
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
        frame = _grade(candidate, target, prove_cylinders=prove_cylinders)
    write_frame(result_fd, frame, worker)
