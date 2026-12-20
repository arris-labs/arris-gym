"""Comparison job transport and checked readback in the comparison worker."""

from __future__ import annotations

import os
from typing import Self

import arris
from pydantic import BaseModel, ConfigDict, model_validator

from arris_gym.describe._cylinder import grade_cylinders
from arris_gym.describe._records import BoundaryGrade
from arris_gym.sandbox import _body
from arris_gym.sandbox._frame import BodyFrame
from arris_gym.sandbox._program import read_all, write_frame
from arris_gym.sandbox.outcome import Status


class ComparisonJob(BaseModel):
    """The candidate and private target body bytes, in that order."""

    model_config = ConfigDict(
        frozen=True, extra="forbid", ser_json_bytes="base64", val_json_bytes="base64", strict=True
    )

    candidate: bytes
    target: bytes


class ComparisonFrame(BaseModel):
    """A boundary grade or independent readback failures for either body."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    grade: BoundaryGrade | None
    candidate_failure: BodyFrame | None
    target_failure: BodyFrame | None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        failures = self.candidate_failure, self.target_failure
        if (self.grade is None) != any(failure is not None for failure in failures):
            raise ValueError("a grade requires two successful readbacks")
        if any(failure is not None and failure.status is Status.OK for failure in failures):
            raise ValueError("a readback failure requires a failure status")
        return self


def _read_checked(data: bytes) -> _body.CheckedBody | BodyFrame:
    try:
        return _body._read_checked(data)
    except BaseException as error:  # noqa: BLE001 - decoder refusals and MemoryError
        return _body._runtime(error)


def _grade(candidate: _body.CheckedBody, target: _body.CheckedBody) -> BoundaryGrade:
    candidate_model, candidate_body, candidate_report = candidate
    target_model, target_body, target_report = target
    if candidate_report.unchecked or target_report.unchecked:
        return BoundaryGrade.UNDECIDED
    try:
        candidate_json = candidate_model.write_body_json(candidate_body)
        target_json = target_model.write_body_json(target_body)
    except arris.ArrisError:
        return BoundaryGrade.UNDECIDED
    return grade_cylinders(candidate_json, target_json)


def execute(payload_fd: int, result_fd: int) -> None:
    """Read each body in a fresh model, require full checks and write one comparison frame."""
    worker = os.getpid()
    job = ComparisonJob.model_validate_json(read_all(payload_fd))
    candidate = _read_checked(job.candidate)
    target = _read_checked(job.target)
    candidate_failure = candidate if isinstance(candidate, BodyFrame) else None
    target_failure = target if isinstance(target, BodyFrame) else None
    grade = None
    if not isinstance(candidate, BodyFrame) and not isinstance(target, BodyFrame):
        grade = _grade(candidate, target)
    write_frame(
        result_fd,
        ComparisonFrame(
            grade=grade, candidate_failure=candidate_failure, target_failure=target_failure
        ),
        worker,
    )
