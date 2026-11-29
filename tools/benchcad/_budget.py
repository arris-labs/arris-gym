"""Reserve the full cost of the expansion before dispatching its probes or tasks."""

from __future__ import annotations

import json
import os
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Self, TextIO

from pydantic import BaseModel, ConfigDict, Field, model_validator

from benchcad._responses import _INPUT_TOKEN_ESTIMATE, _MAX_OUTPUT_TOKENS, _Attempt

_EXPANSION_MODELS = ("gpt-6.1-terra", "gpt-6.2-astra")
_EXPANSION_TASKS_PER_ARM = 90
_EXPANSION_CAP = Decimal("22")
_Rate = Annotated[Decimal, Field(ge=0, allow_inf_nan=False)]


class _Rates(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    input: _Rate
    cached_input: _Rate
    cache_write: _Rate
    output: _Rate

    @model_validator(mode="after")
    def _check_cache_write(self) -> Self:
        if self.cache_write < max(self.input, self.cached_input):
            raise ValueError("the cache write rate must cover every input rate")
        return self

    def _reserve_cost(self) -> Decimal:
        return (
            _INPUT_TOKEN_ESTIMATE * self.cache_write + _MAX_OUTPUT_TOKENS * self.output
        ) / 1_000_000


class _RateSnapshot(BaseModel):
    """Capture-date Standard short-context rates in USD per million tokens."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    as_of: date
    models: dict[str, _Rates]

    @model_validator(mode="after")
    def _check_arms(self) -> Self:
        if self.models.keys() != set(_EXPANSION_MODELS):
            raise ValueError("rate snapshot must cover the two expansion model IDs")
        return self

    def _check_budget(self, budget: Decimal, prior: Decimal, attempts_per_arm: int) -> None:
        if not (
            budget.is_finite() and prior.is_finite() and 0 <= prior <= budget <= _EXPANSION_CAP
        ):
            raise ValueError(
                f"expansion budget must cover prior reservations and be at most ${_EXPANSION_CAP}"
            )
        projected = prior + attempts_per_arm * sum(
            (arm._reserve_cost() for arm in self.models.values()), Decimal(0)
        )
        if projected > budget:
            raise ValueError(f"expansion requires a total ${projected:.6f} reservation")


def _check_input_estimate(attempt: _Attempt) -> None:
    response = attempt.response
    usage = None if response is None else response.usage
    observed = None if usage is None else usage.input_tokens
    if observed is not None and observed > _INPUT_TOKEN_ESTIMATE:
        raise ValueError(
            f"{attempt.request.model} used {observed} input tokens, "
            f"exceeding the {_INPUT_TOKEN_ESTIMATE}-token estimate"
        )


def _sync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write(path: Path, data: bytes) -> None:
    """Publish a complete file, with contents and directory entry synced."""
    staging = path.with_suffix(path.suffix + ".tmp")
    with staging.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    staging.replace(path)
    _sync_directory(path.parent)


def _append_reservation(journal: TextIO, record_id: str, model: str, cost: Decimal) -> None:
    journal.write(
        json.dumps({"record_id": record_id, "model": model, "reserved_usd": str(cost)}) + "\n"
    )
    journal.flush()
    os.fsync(journal.fileno())
