"""Caller side of the private reconstruction body job."""

from __future__ import annotations

import time

import pydantic

from arris_gym.describe._records import DescriptionFrame
from arris_gym.sandbox import _run
from arris_gym.sandbox._zygote import JobKind, Zygote
from arris_gym.sandbox.outcome import Dialect


def extract(
    zygote: Zygote,
    body: bytes,
    *,
    timeout: float = _run.DEFAULT_TIMEOUT,
    memory: int = _run.DEFAULT_MEMORY,
) -> DescriptionFrame | _run.Verdict:
    """Get checked surface records and measures, or diagnostics without geometry."""
    _run.check_arguments(Dialect.ARRIS, timeout, memory)
    outcome = zygote.execute(
        JobKind.DESCRIBE_BODY, body, deadline=time.monotonic() + timeout, memory=memory
    )
    early = _run.ended(outcome, _run.BODY_WORKER, timeout)
    if early is not None:
        return early
    try:
        return DescriptionFrame.model_validate_json(outcome.data)
    except pydantic.ValidationError:
        return _run.not_a_frame(_run.BODY_WORKER, outcome)
