"""Comparison job transport and checked readback in the comparison worker."""

from __future__ import annotations

import os
from typing import Self

import arris
from pydantic import BaseModel, ConfigDict, model_validator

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


def _native_write_refusal(checked: _body.CheckedBody) -> ArrisRefusal | None:
    model, body, _ = checked
    try:
        model.write_body_json(body)
    except arris.ArrisError as error:
        return refusal_of(error)
    return None


def _grade(candidate: _body.CheckedBody, target: _body.CheckedBody) -> ComparisonFrame:
    _, _, candidate_report = candidate
    _, _, target_report = target
    candidate_refusal = target_refusal = None
    # Neither family has exact world trim evidence on the pinned wheel.
    if not (candidate_report.unchecked or target_report.unchecked):
        candidate_refusal = _native_write_refusal(candidate)
        target_refusal = _native_write_refusal(target)
    return ComparisonFrame(
        grade=BoundaryGrade.UNDECIDED,
        candidate_failure=None,
        target_failure=None,
        candidate_serialization_refusal=candidate_refusal,
        target_serialization_refusal=target_refusal,
    )


def execute(payload_fd: int, result_fd: int) -> None:
    """Read each body in a fresh model, require full checks and write one comparison frame."""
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
