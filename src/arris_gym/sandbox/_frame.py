"""Frames: what a worker tells the caller, as one JSON document each.

A `ProgramFrame` is written by `sandbox/_program.py` inside a program
worker, a `StepFrame` by `sandbox/_step.py` inside a step worker, a
`BodyFrame` by `sandbox/_body.py` inside a body worker; each is parsed in
the caller (`sandbox/_run.py`, `sandbox/_target.py`). The caller trusts neither (a
program can reach its result pipe and write its own): a frame that is not
one whole, or whose fields contradict its status, is refused at parsing and
the job is a `crash`. Private.
"""

from __future__ import annotations

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StrictBool, model_validator

from arris_gym.sandbox.outcome import ArrisRefusal, Measures, Status

# The statuses a program worker decides. `checker_fail` and the measures
# are the body worker's, `timeout` and `crash` the caller's: a program frame
# claiming one of them is refused, never believed.
PROGRAM_STATUSES = frozenset(
    {Status.OK, Status.SYNTAX, Status.RUNTIME, Status.UNSUPPORTED_API, Status.ARRIS_REFUSAL}
)
# The statuses a body worker decides: the body read back, checked and
# measured (`ok`), rejected by the checker, or unreadable (`runtime`).
BODY_STATUSES = frozenset({Status.OK, Status.CHECKER_FAIL, Status.RUNTIME})
# A step worker delivers body bytes to read back, a native refusal, or a
# runtime failure.
STEP_STATUSES = frozenset({Status.OK, Status.RUNTIME, Status.ARRIS_REFUSAL})

_CONFIG = ConfigDict(frozen=True, extra="forbid", ser_json_bytes="base64", val_json_bytes="base64")


class ProgramFrame(BaseModel):
    """A program worker's account of how a program ended.

    Guarantees, enforced on parsing: `status` is one a program worker
    decides (`PROGRAM_STATUSES`); `body`, the `write_body` bytes of the
    program's `result`, is set exactly when `status` is `OK`, which then
    means only "a body to read back"; `refusal` is set exactly when
    `status` is `ARRIS_REFUSAL`. `body` travels as base64. `out_of_memory`
    says the program ended on a `MemoryError`, by type: the result depends on
    the memory limit and the machine, so it is not cached. `standalone_cylinder`
    requests the body worker's tight bounds query for a successful `cq` job.
    The frame carries no measures.
    """

    model_config = _CONFIG

    status: Status
    message: str
    refusal: ArrisRefusal | None
    body: bytes | None
    standalone_cylinder: StrictBool = False
    out_of_memory: bool = False

    @model_validator(mode="after")
    def _fields_agree_with_status(self) -> Self:
        if self.status not in PROGRAM_STATUSES:
            raise ValueError(f"a program worker does not decide {self.status.value}")
        if (self.body is not None) != (self.status is Status.OK):
            raise ValueError("body is set exactly when status is OK")
        if (self.refusal is not None) != (self.status is Status.ARRIS_REFUSAL):
            raise ValueError("refusal is set exactly when status is ARRIS_REFUSAL")
        if self.standalone_cylinder and self.status is not Status.OK:
            raise ValueError("standalone_cylinder requires a body to measure")
        return self


class CompoundMeasures(BaseModel):
    """Component expectations for a compound target's checked readback (ADR-0048)."""

    model_config = _CONFIG

    volume: FiniteFloat = Field(gt=0)
    area: FiniteFloat = Field(gt=0)
    centroid: tuple[FiniteFloat, FiniteFloat, FiniteFloat]
    bounds: tuple[
        tuple[FiniteFloat, FiniteFloat, FiniteFloat],
        tuple[FiniteFloat, FiniteFloat, FiniteFloat],
    ]
    solids: int = Field(strict=True, ge=2)
    shells: int = Field(strict=True, ge=2)

    @model_validator(mode="after")
    def _consistent_counts_and_bounds(self) -> Self:
        if self.shells < self.solids:
            raise ValueError("the solid count exceeds the shell count")
        if any(low > high for low, high in zip(*self.bounds, strict=True)):
            raise ValueError("the lower bounds exceed the upper bounds")
        return self


class StepFrame(BaseModel):
    """A step worker's account of the STEP text it was given (ADR-0011, ADR-0048).

    Guarantees, enforced on parsing: `status` is one a step worker decides
    (`STEP_STATUSES`); `body` is set exactly when `status` is `OK`, which
    means a body to read back; `refusal` is set exactly for `ARRIS_REFUSAL`.
    `compound` carries the component expectations when several solids
    produced the body and is permitted only with `OK`. `body` travels as
    base64. `out_of_memory` is as in `ProgramFrame`.
    """

    model_config = _CONFIG

    status: Status
    message: str
    refusal: ArrisRefusal | None
    body: bytes | None
    compound: CompoundMeasures | None = Field(default=None, exclude_if=lambda value: value is None)
    out_of_memory: bool = False

    @model_validator(mode="after")
    def _fields_agree_with_status(self) -> Self:
        if self.status not in STEP_STATUSES:
            raise ValueError(f"a step worker does not decide {self.status.value}")
        if (self.body is not None) != (self.status is Status.OK):
            raise ValueError("body is set exactly when status is OK")
        if (self.refusal is not None) != (self.status is Status.ARRIS_REFUSAL):
            raise ValueError("refusal is set exactly when status is ARRIS_REFUSAL")
        if self.compound is not None and self.status is not Status.OK:
            raise ValueError("compound expectations require a body to read back")
        return self


class BodyFrame(BaseModel):
    """A body worker's account of the body bytes it was given.

    Guarantees, enforced on parsing: `status` is one a body worker decides
    (`BODY_STATUSES`); `measures` is set exactly when it is `OK`;
    `violations`, the checker's in its own words, are non-empty exactly when
    it is `CHECKER_FAIL`. `refusal` preserves an Arris exception if one
    caused the failure. `out_of_memory` is as in `ProgramFrame`.
    """

    model_config = _CONFIG

    status: Status
    message: str
    measures: Measures | None
    violations: tuple[str, ...]
    refusal: ArrisRefusal | None = Field(default=None, exclude_if=lambda value: value is None)
    out_of_memory: bool = False

    @model_validator(mode="after")
    def _fields_agree_with_status(self) -> Self:
        if self.status not in BODY_STATUSES:
            raise ValueError(f"a body worker does not decide {self.status.value}")
        if (self.measures is not None) != (self.status is Status.OK):
            raise ValueError("measures are set exactly when status is OK")
        if bool(self.violations) != (self.status is Status.CHECKER_FAIL):
            raise ValueError("violations are set exactly when status is CHECKER_FAIL")
        if self.refusal is not None and (self.status is Status.OK or self.out_of_memory):
            raise ValueError("a native refusal requires a body failure")
        return self


class TransformFrame(BaseModel):
    """An isolated body transform's checked readback or native refusal."""

    model_config = _CONFIG

    body: bytes | None = None
    checked: BodyFrame | None = None
    refusal: ArrisRefusal | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if (self.checked is None) == (self.refusal is None):
            raise ValueError("a body transform delivers either a readback or a refusal")
        has_body = self.checked is not None and self.checked.status in (
            Status.OK,
            Status.CHECKER_FAIL,
        )
        if bool(self.body) != has_body:
            raise ValueError("a body requires an ok or checker_fail readback")
        return self


class MeshFrame(BaseModel):
    """A mesh worker's account of the body bytes it was given: a tessellation.

    Guarantees, enforced on parsing: `status` is `OK` or `RUNTIME`;
    `positions` (little-endian float64 triples) and `triangles` (little-endian
    uint32 triples) are non-empty exactly when it is `OK`. They travel as
    base64. That the triangles index the positions is checked by the reader
    (`sandbox/_picture.py`), which trusts nothing.
    """

    model_config = _CONFIG

    status: Status
    message: str
    positions: bytes
    triangles: bytes

    @model_validator(mode="after")
    def _fields_agree_with_status(self) -> Self:
        if self.status not in (Status.OK, Status.RUNTIME):
            raise ValueError(f"a mesh worker does not decide {self.status.value}")
        if bool(self.positions) != (self.status is Status.OK) or bool(self.triangles) != (
            self.status is Status.OK
        ):
            raise ValueError("a mesh is delivered exactly when status is OK")
        return self
