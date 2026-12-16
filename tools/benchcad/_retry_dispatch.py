"""Own a Vision2Code retry capture and account for every paid reservation."""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation
from fcntl import LOCK_EX, LOCK_NB, flock
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal, Self, TextIO

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

from benchcad._budget import _sync_directory
from benchcad._responses import _MAX_OUTPUT_TOKENS, _Attempt

_RETRY_CAP = Decimal("2")
_RETRY_INPUT_TOKENS = 16_384


class _Record(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")


class _Call(_Record):
    """Identify a retry by its original arm and task, or a probe by its model."""

    cohort: Literal["matched", "expansion", "probe"]
    model: str
    record_id: str | None
    attempt: Annotated[int, Field(ge=1, le=4)]

    @model_validator(mode="after")
    def _check_identity(self) -> Self:
        if self.cohort == "probe":
            if self.record_id is not None or self.attempt != 1:
                raise ValueError("a probe has one attempt and no official ID")
        elif not self.record_id or self.attempt == 1:
            raise ValueError("a retry requires an official ID and an attempt from 2 to 4")
        return self


class _Reservation(_Record):
    model_config = ConfigDict(ser_json_bytes="base64", val_json_bytes="base64")

    call: _Call
    reserved_usd: Annotated[Decimal, Field(gt=0, allow_inf_nan=False)]
    request_body: bytes | None = Field(default=None, exclude_if=lambda value: value is None)


class _Schedule(_Record):
    reservations: tuple[_Reservation, ...]


class _Delivery(_Record):
    call: _Call
    attempt: _Attempt


_Entry = TypeAdapter(_Reservation | _Delivery)


def _overage(attempt: _Attempt) -> bool:
    if attempt.response is not None:
        usage = attempt.response.usage
        return usage is not None and (
            (usage.input_tokens is not None and usage.input_tokens > _RETRY_INPUT_TOKENS)
            or (usage.output_tokens is not None and usage.output_tokens > _MAX_OUTPUT_TOKENS)
        )
    if attempt.failure != "invalid_response" or attempt.payload is None:
        return False
    # A rejected response can still report usage. Use the raw counts only for
    # the dispatch stop, with exact comparisons and no coercion of strings.
    try:
        payload: object = json.loads(attempt.payload, parse_int=Decimal, parse_float=Decimal)
    except (ValueError, RecursionError, InvalidOperation):
        return False
    if not isinstance(payload, dict) or not isinstance(raw_usage := payload.get("usage"), dict):
        return False
    return any(
        isinstance(count := raw_usage.get(field), Decimal) and count > limit
        for field, limit in (
            ("input_tokens", _RETRY_INPUT_TOKENS),
            ("output_tokens", _MAX_OUTPUT_TOKENS),
        )
    )


class _DispatchStopped(RuntimeError):
    """Signal that the capture cannot make another paid call."""


class _RetryDispatch:
    """Send only a freshly reserved call, and keep every reservation charged on resume."""

    def __init__(self, journal: TextIO, schedule: _Schedule) -> None:
        self._journal = journal
        self._costs = {entry.call: entry.reserved_usd for entry in schedule.reservations}
        self._history: dict[_Call, _Attempt | None] = {}
        self._request_bodies: dict[_Call, bytes | None] = {}
        self._stopped = False
        self._journal_failed = False
        self._pending: _Call | None = None
        self._dispatch_lock = Lock()

        journal.seek(0)
        header = journal.readline()
        if not header:
            self._append(schedule)
            return
        if not header.endswith("\n") or _Schedule.model_validate_json(header) != schedule:
            raise ValueError("retry dispatch schedule differs from the journal")
        for line in journal:
            if not line.endswith("\n"):
                raise ValueError("retry dispatch journal has an incomplete entry")
            entry = _Entry.validate_json(line)
            if isinstance(entry, _Reservation):
                if self._stopped:
                    raise ValueError("retry dispatch journal reserves a call after an overage")
                self._accept_reservation(entry)
            else:
                self._accept_delivery(entry)

    @property
    def _reserved_usd(self) -> Decimal:
        return sum((self._costs[call] for call in self._history), Decimal(0))

    def _append(self, entry: _Schedule | _Reservation | _Delivery) -> None:
        try:
            self._journal.write(entry.model_dump_json() + "\n")
            self._journal.flush()
            os.fsync(self._journal.fileno())
        except BaseException:
            self._journal_failed = True
            raise

    def _accept_reservation(self, entry: _Reservation) -> None:
        if self._costs.get(entry.call) != entry.reserved_usd or entry.call in self._history:
            raise ValueError("retry dispatch journal has an unplanned or duplicate reservation")
        self._history[entry.call] = None
        self._request_bodies[entry.call] = entry.request_body

    def _accept_delivery(self, entry: _Delivery) -> None:
        if entry.call not in self._history or self._history[entry.call] is not None:
            raise ValueError("retry delivery requires a unique reservation")
        self._history[entry.call] = entry.attempt
        self._stopped = self._stopped or _overage(entry.attempt)

    def _record_delivery(self, call: _Call, attempt: _Attempt) -> None:
        entry = _Delivery(call=call, attempt=attempt)
        self._accept_delivery(entry)
        self._append(entry)

    def _check_stop(self) -> None:
        if self._journal_failed:
            raise _DispatchStopped("the retry dispatch journal could not be synced")
        if self._stopped:
            raise _DispatchStopped("observed retry usage exceeds its reservation")

    def _reserve(self, call: _Call, request_body: bytes | None = None) -> None:
        self._check_stop()
        if self._pending is not None:
            raise _DispatchStopped("a retry call is already pending")
        if call not in self._costs or call in self._history:
            raise _DispatchStopped("retry call is unplanned or already reserved")
        entry = _Reservation(call=call, reserved_usd=self._costs[call], request_body=request_body)
        self._accept_reservation(entry)
        self._append(entry)
        self._pending = call
        self._check_stop()

    def _send(self, call: _Call, transport: Callable[[], _Attempt]) -> _Attempt:
        if call != self._pending or self._history[call] is not None:
            raise _DispatchStopped("retry transport requires a fresh reservation")
        self._pending = None
        self._check_stop()
        attempt = transport()
        self._record_delivery(call, attempt)
        return attempt

    def _dispatch(
        self, call: _Call, transport: Callable[[], _Attempt], *, request_body: bytes | None = None
    ) -> _Attempt:
        """Sync the reservation, send once and persist the attempt before another call."""
        if not self._dispatch_lock.acquire(blocking=False):
            raise _DispatchStopped("a retry dispatch is already in progress")
        try:
            self._reserve(call, request_body)
            return self._send(call, transport)
        finally:
            self._dispatch_lock.release()


def _schedule(costs: Mapping[_Call, Decimal]) -> _Schedule:
    reservations = tuple(
        _Reservation(call=call, reserved_usd=costs[call])
        for call in sorted(costs, key=lambda call: call.model_dump_json())
    )
    if sum((entry.reserved_usd for entry in reservations), Decimal(0)) > _RETRY_CAP:
        raise _DispatchStopped("full retry reservations exceed the approved $2 ceiling")
    return _Schedule(reservations=reservations)


@contextmanager
def _own_dispatch(out: Path, costs: Mapping[_Call, Decimal]) -> Iterator[_RetryDispatch]:
    """Hold the capture directory exclusively and verify its full reservation schedule."""
    schedule = _schedule(costs)
    out.mkdir(exist_ok=True)
    fd = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
    try:
        try:
            flock(fd, LOCK_EX | LOCK_NB)
        except BlockingIOError as exc:
            raise _DispatchStopped("the retry capture already has an owner") from exc
        _sync_directory(out.parent)
        path = out / "dispatch.jsonl"
        with path.open("a+", encoding="utf-8", newline="\n") as journal:
            os.fsync(fd)
            yield _RetryDispatch(journal, schedule)
    finally:
        os.close(fd)
