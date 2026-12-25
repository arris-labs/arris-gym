"""Private frozen reconstruction attempt records (ADR-0061, ADR-0063 and ADR-0064)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction

from pydantic import BaseModel, ConfigDict, Field

from arris_gym.describe._compare import compare
from arris_gym.describe._records import BoundaryGrade
from arris_gym.sandbox._comparison import IncompleteTrim
from arris_gym.sandbox._frame import BodyFrame
from arris_gym.sandbox._run import Verdict
from arris_gym.sandbox._zygote import Zygote
from arris_gym.sandbox.outcome import ArrisRefusal, Dialect, ExecResult, Measures, Status, Versions

# The proof and credit rule have their own version, independent of the reward.
_GRADING_VERSION = 4
_CONFIG = ConfigDict(frozen=True, extra="forbid")


@dataclass(frozen=True)
class Attempt:
    """One frozen candidate and its private target, with their source and licence."""

    source: str
    licence: str
    candidate: ExecResult
    target: ExecResult


class _Execution(BaseModel):
    """Execution fields retained in each row, including digests and diagnostics."""

    model_config = _CONFIG

    program_sha256: str
    body_sha256: str | None
    dialect: Dialect
    versions: Versions
    status: Status
    message: str
    refusal: ArrisRefusal | None
    violations: tuple[str, ...]
    measures: Measures | None

    @classmethod
    def from_result(cls, result: ExecResult) -> _Execution:
        return cls(
            program_sha256=result.program_sha256,
            body_sha256=None if result.body is None else result.body.sha256,
            dialect=result.dialect,
            versions=result.versions,
            status=result.status,
            message=result.message,
            refusal=result.refusal,
            violations=result.violations,
            measures=result.measures,
        )


class _WorkerFailure(BaseModel):
    """How a comparison worker ended without a usable reply."""

    model_config = _CONFIG

    status: Status
    message: str


class _GradeRow(BaseModel):
    """One attempt's execution outcomes and any comparison outcome, with no timing."""

    model_config = _CONFIG

    source: str
    licence: str
    grading_version: int = _GRADING_VERSION
    candidate: _Execution
    target: _Execution
    candidate_readback_failure: BodyFrame | None = None
    target_readback_failure: BodyFrame | None = None
    candidate_serialization_refusal: ArrisRefusal | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    target_serialization_refusal: ArrisRefusal | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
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
    worker_failure: _WorkerFailure | None = None
    grade: BoundaryGrade | None = None
    credit: int


def _counts(outcomes: Iterable[str]) -> dict[str, int]:
    return dict(sorted(Counter(outcomes).items()))


class _GradeTable(BaseModel):
    """Frozen rows in attempt order, including all execution and comparison failures."""

    model_config = _CONFIG

    rows: tuple[_GradeRow, ...]

    @property
    def counts(self) -> dict[str, dict[str, int]]:
        """Count statuses, grades, native refusals and incomplete trim reasons."""
        return {
            "candidate": _counts(row.candidate.status.value for row in self.rows),
            "target": _counts(row.target.status.value for row in self.rows),
            "candidate_readback_failure": _counts(
                row.candidate_readback_failure.status.value
                for row in self.rows
                if row.candidate_readback_failure is not None
            ),
            "target_readback_failure": _counts(
                row.target_readback_failure.status.value
                for row in self.rows
                if row.target_readback_failure is not None
            ),
            "candidate_serialization_refusal": _counts(
                row.candidate_serialization_refusal.kind
                for row in self.rows
                if row.candidate_serialization_refusal is not None
            ),
            "target_serialization_refusal": _counts(
                row.target_serialization_refusal.kind
                for row in self.rows
                if row.target_serialization_refusal is not None
            ),
            "candidate_trim_refusal": _counts(
                row.candidate_trim_refusal.kind
                for row in self.rows
                if row.candidate_trim_refusal is not None
            ),
            "target_trim_refusal": _counts(
                row.target_trim_refusal.kind
                for row in self.rows
                if row.target_trim_refusal is not None
            ),
            "candidate_incomplete_trim": _counts(
                row.candidate_incomplete_trim.reason
                for row in self.rows
                if row.candidate_incomplete_trim is not None
                and row.candidate_incomplete_trim.reason is not None
            ),
            "target_incomplete_trim": _counts(
                row.target_incomplete_trim.reason
                for row in self.rows
                if row.target_incomplete_trim is not None
                and row.target_incomplete_trim.reason is not None
            ),
            "worker_failure": _counts(
                row.worker_failure.status.value
                for row in self.rows
                if row.worker_failure is not None
            ),
            "grade": _counts(row.grade.value for row in self.rows if row.grade is not None),
        }

    @property
    def lower_bound(self) -> Fraction | None:
        """Proven matches over all attempts, undefined for an empty table."""
        return Fraction(sum(row.credit for row in self.rows), len(self.rows)) if self.rows else None

    @property
    def publication_blocked(self) -> bool:
        """Block publication if any target failed to build or failed comparison readback."""
        return any(
            row.target.status is not Status.OK or row.target_readback_failure is not None
            for row in self.rows
        )


def _grade_attempt(zygote: Zygote, attempt: Attempt) -> _GradeRow:
    candidate, target = attempt.candidate, attempt.target
    frame = None
    failure = None
    if candidate.status is Status.OK and target.status is Status.OK:
        assert candidate.body is not None
        assert target.body is not None
        comparison = compare(zygote, candidate.body.data, target.body.data)
        if isinstance(comparison, Verdict):
            failure = _WorkerFailure(status=comparison.status, message=comparison.message)
        else:
            frame = comparison
    grade = None if frame is None else frame.grade
    return _GradeRow(
        source=attempt.source,
        licence=attempt.licence,
        candidate=_Execution.from_result(candidate),
        target=_Execution.from_result(target),
        grade=grade,
        credit=int(grade is BoundaryGrade.MATCH),
        candidate_readback_failure=None if frame is None else frame.candidate_failure,
        target_readback_failure=None if frame is None else frame.target_failure,
        candidate_serialization_refusal=(
            None if frame is None else frame.candidate_serialization_refusal
        ),
        target_serialization_refusal=None if frame is None else frame.target_serialization_refusal,
        candidate_trim_refusal=None if frame is None else frame.candidate_trim_refusal,
        target_trim_refusal=None if frame is None else frame.target_trim_refusal,
        candidate_incomplete_trim=None if frame is None else frame.candidate_incomplete_trim,
        target_incomplete_trim=None if frame is None else frame.target_incomplete_trim,
        worker_failure=failure,
    )


def grade_attempts(zygote: Zygote, attempts: Iterable[Attempt]) -> _GradeTable:
    """Grade every attempt in order, sending only checked pairs to the comparison worker."""
    return _GradeTable(rows=tuple(_grade_attempt(zygote, attempt) for attempt in attempts))
