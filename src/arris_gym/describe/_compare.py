"""Caller side of the private reconstruction comparison job."""

from __future__ import annotations

import time

import pydantic

from arris_gym.sandbox import _run
from arris_gym.sandbox._comparison import ComparisonFrame, ComparisonJob
from arris_gym.sandbox._zygote import JobKind, Zygote
from arris_gym.sandbox.outcome import Dialect

_COMPARISON_WORKER = "comparison worker"


def compare(
    zygote: Zygote,
    candidate: bytes,
    target: bytes,
    *,
    timeout: float = _run.DEFAULT_TIMEOUT,
    memory: int = _run.DEFAULT_MEMORY,
) -> ComparisonFrame | _run.Verdict:
    """Compare two body byte strings in one isolated job and validate its reply."""
    _run.check_arguments(Dialect.ARRIS, timeout, memory)
    job = ComparisonJob(candidate=candidate, target=target)
    outcome = zygote.execute(
        JobKind.COMPARE_BODIES,
        job.model_dump_json().encode(),
        deadline=time.monotonic() + timeout,
        memory=memory,
    )
    early = _run.ended(outcome, _COMPARISON_WORKER, timeout)
    if early is not None:
        return early
    try:
        return ComparisonFrame.model_validate_json(outcome.data, strict=True)
    except pydantic.ValidationError:
        return _run.not_a_frame(_COMPARISON_WORKER, outcome)
