"""Comparison job transport and checked readback in the comparison worker."""

from __future__ import annotations

import os
from typing import Self

import arris
from pydantic import BaseModel, ConfigDict, model_validator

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


class ComparisonFrame(BaseModel):
    """A grade or readback failures, with native JSON write refusals on undecided pairs."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    grade: BoundaryGrade | None
    candidate_failure: BodyFrame | None
    target_failure: BodyFrame | None
    candidate_serialization_refusal: ArrisRefusal | None = None
    target_serialization_refusal: ArrisRefusal | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        failures = self.candidate_failure, self.target_failure
        if (self.grade is None) != any(failure is not None for failure in failures):
            raise ValueError("a grade requires two successful readbacks")
        if any(failure is not None and failure.status is Status.OK for failure in failures):
            raise ValueError("a readback failure requires a failure status")
        refusals = self.candidate_serialization_refusal, self.target_serialization_refusal
        if any(refusal is not None for refusal in refusals) and (
            self.grade is not BoundaryGrade.UNDECIDED
        ):
            raise ValueError("a native JSON write refusal requires an undecided grade")
        return self


def _read_checked(data: bytes) -> _body.CheckedBody | BodyFrame:
    try:
        return _body._read_checked(data)
    except BaseException as error:  # noqa: BLE001 - decoder refusals and MemoryError
        return _body._runtime(error)


def _write_native(checked: _body.CheckedBody, *, keep_json: bool) -> str | ArrisRefusal | None:
    model, body, _ = checked
    try:
        native = model.write_body_json(body)
    except arris.ArrisError as error:
        return refusal_of(error)
    return native if keep_json else None


def _grade(
    candidate: _body.CheckedBody, target: _body.CheckedBody, *, prove_cylinders: bool
) -> ComparisonFrame:
    candidate_model, candidate_body, candidate_report = candidate
    target_model, target_body, target_report = target
    grade = BoundaryGrade.UNDECIDED
    candidate_refusal = target_refusal = None
    if not (candidate_report.unchecked or target_report.unchecked):
        candidate_json = _write_native(candidate, keep_json=prove_cylinders)
        target_json = _write_native(target, keep_json=prove_cylinders)
        candidate_refusal = candidate_json if isinstance(candidate_json, ArrisRefusal) else None
        target_refusal = target_json if isinstance(target_json, ArrisRefusal) else None
        if isinstance(candidate_json, str) and isinstance(target_json, str):
            grade = compare_cylinder_collections(
                prove_cylinder_collection(candidate_model, candidate_body, candidate_json),
                prove_cylinder_collection(target_model, target_body, target_json),
            )
    return ComparisonFrame(
        grade=grade,
        candidate_failure=None,
        target_failure=None,
        candidate_serialization_refusal=candidate_refusal,
        target_serialization_refusal=target_refusal,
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
