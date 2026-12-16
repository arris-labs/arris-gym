"""Verify retry reservation, exclusive capture ownership and stops offline."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from decimal import Decimal
from multiprocessing import get_context
from multiprocessing.connection import Connection
from pathlib import Path
from signal import SIGKILL

import pytest

from benchcad._responses import _Attempt, _RequestMetadata, _Response, _Usage
from benchcad._retry_dispatch import _Call, _DispatchStopped, _own_dispatch

_MODEL = "gpt-6-luna"
_PROBE = _Call(cohort="probe", model=_MODEL, record_id=None, attempt=1)
_FIRST = _Call(cohort="matched", model=_MODEL, record_id="one", attempt=2)
_NEXT = _Call(cohort="matched", model=_MODEL, record_id="two", attempt=2)
_COST = Decimal("0.004096")


def _result(input_tokens: int = 16_384, output_tokens: int = 4_096) -> _Attempt:
    return _Attempt(
        request=_RequestMetadata(model=_MODEL, request_sha256="0" * 64, render_sha256="1" * 64),
        response=_Response(
            model=_MODEL,
            output=(),
            usage=_Usage(input_tokens=input_tokens, output_tokens=output_tokens),
        ),
    )


def _unexpected_transport() -> _Attempt:
    pytest.fail("a stopped call reached transport")


def _interrupt_transport() -> _Attempt:
    raise KeyboardInterrupt


def _waiting_owner(out: Path, channel: Connection) -> None:
    def transport() -> _Attempt:
        channel.send("in transport")
        channel.recv()
        return _result()

    with _own_dispatch(out, {_PROBE: _COST, _FIRST: _COST}) as owner:
        owner._dispatch(_PROBE, transport)


def test_retry_dispatch_races_two_owners_and_resumes_after_interrupt(tmp_path: Path) -> None:
    out = tmp_path / "capture"
    context = get_context("fork")
    receive, send = context.Pipe()
    owner = context.Process(target=_waiting_owner, args=(out, send))
    owner.start()
    schedule = {_PROBE: _COST, _FIRST: _COST}
    try:
        with receive, send:
            assert receive.poll(10)
            assert receive.recv() == "in transport"
            with (
                pytest.raises(_DispatchStopped, match="already has an owner"),
                _own_dispatch(out, schedule) as contender,
            ):
                contender._dispatch(_PROBE, _unexpected_transport)
            records = [
                json.loads(row) for row in (out / "dispatch.jsonl").read_bytes().splitlines()
            ]
            assert records[1:] == [
                {"call": _PROBE.model_dump(), "reserved_usd": "0.004096"},
            ]
    finally:
        owner.kill()
        owner.join(10)
    assert owner.exitcode == -SIGKILL

    with _own_dispatch(out, schedule) as resumed:
        assert resumed._history == {_PROBE: None}
        assert resumed._reserved_usd == _COST
        with pytest.raises(_DispatchStopped, match="already reserved"):
            resumed._dispatch(_PROBE, _unexpected_transport)
        assert resumed._dispatch(_FIRST, _result) == _result()
        assert resumed._reserved_usd == 2 * _COST


@pytest.mark.parametrize("when", ["during reservation fsync", "reserved and queued"])
def test_retry_dispatch_stops_queued_call_on_observed_overage(
    when: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "capture"
    schedule = {_FIRST: _COST, _NEXT: _COST}
    with _own_dispatch(out, schedule) as owner:
        with pytest.raises(KeyboardInterrupt):
            owner._dispatch(_FIRST, _interrupt_transport)
        overage = _result(input_tokens=16_385)
        if when == "during reservation fsync":
            fsync = os.fsync
            injected = False

            def observe_during_fsync(fd: int) -> None:
                nonlocal injected
                if not injected:
                    injected = True
                    owner._record_delivery(_FIRST, overage)
                fsync(fd)

            monkeypatch.setattr(os, "fsync", observe_during_fsync)
        else:
            send = owner._send

            def observe_while_queued(call: _Call, transport: Callable[[], _Attempt]) -> _Attempt:
                owner._record_delivery(_FIRST, overage)
                return send(call, transport)

            monkeypatch.setattr(owner, "_send", observe_while_queued)

        with pytest.raises(_DispatchStopped, match="usage exceeds"):
            owner._dispatch(_NEXT, _unexpected_transport)
        assert owner._reserved_usd == 2 * _COST
        assert owner._history == {_FIRST: overage, _NEXT: None}

    with _own_dispatch(out, schedule) as resumed:
        assert resumed._history == {_FIRST: overage, _NEXT: None}
        with pytest.raises(_DispatchStopped, match="usage exceeds"):
            resumed._dispatch(_NEXT, _unexpected_transport)


def test_retry_dispatch_saves_output_overage_and_charges_uncertain_delivery(tmp_path: Path) -> None:
    out = tmp_path / "capture"
    schedule = {_PROBE: _COST, _FIRST: _COST, _NEXT: _COST}
    uncertain = _Attempt(
        request=_result().request, failure="transport_error", delivery_uncertain=True
    )
    overage = _result(output_tokens=4_097)
    with _own_dispatch(out, schedule) as owner:
        assert owner._dispatch(_PROBE, lambda: uncertain) == uncertain
        assert owner._dispatch(_FIRST, lambda: overage) == overage
        with pytest.raises(_DispatchStopped, match="usage exceeds"):
            owner._dispatch(_NEXT, _unexpected_transport)
        assert owner._reserved_usd == 2 * _COST
    with _own_dispatch(out, schedule) as resumed:
        assert resumed._history == {_PROBE: uncertain, _FIRST: overage}
        with pytest.raises(_DispatchStopped, match="usage exceeds"):
            resumed._dispatch(_NEXT, _unexpected_transport)


def test_retry_dispatch_allows_one_call_in_flight_per_owner(tmp_path: Path) -> None:
    schedule = {_FIRST: _COST, _NEXT: _COST}
    with _own_dispatch(tmp_path / "capture", schedule) as owner:

        def transport() -> _Attempt:
            with pytest.raises(_DispatchStopped, match="already in progress"):
                owner._dispatch(_NEXT, _unexpected_transport)
            assert owner._reserved_usd == _COST
            return _result()

        assert owner._dispatch(_FIRST, transport) == _result()
        assert owner._dispatch(_NEXT, _result) == _result()
        assert owner._reserved_usd == 2 * _COST


def test_retry_dispatch_checks_full_budget_and_freezes_schedule(tmp_path: Path) -> None:
    out = tmp_path / "capture"
    with (
        pytest.raises(_DispatchStopped, match=r"approved \$2 ceiling"),
        _own_dispatch(out, {_PROBE: Decimal("1"), _FIRST: Decimal("1.000001")}) as rejected,
    ):
        rejected._dispatch(_PROBE, _unexpected_transport)
    assert not out.exists()
    with _own_dispatch(out, {_PROBE: Decimal("1"), _FIRST: Decimal("1")}) as owner:
        assert owner._dispatch(_PROBE, _result) == _result()
        with pytest.raises(_DispatchStopped, match="unplanned"):
            owner._dispatch(_NEXT, _unexpected_transport)
    with (
        pytest.raises(ValueError, match="schedule differs"),
        _own_dispatch(out, {_PROBE: Decimal("1"), _FIRST: Decimal("0.99")}) as changed,
    ):
        changed._dispatch(_FIRST, _unexpected_transport)


def test_retry_dispatch_refuses_after_failed_reservation_sync(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_sync(_fd: int) -> None:
        raise OSError("reservation sync failed")

    schedule = {_FIRST: _COST, _NEXT: _COST}
    out = tmp_path / "capture"
    with _own_dispatch(out, schedule) as owner:
        with monkeypatch.context() as patch:
            patch.setattr(os, "fsync", fail_sync)
            with pytest.raises(OSError, match="reservation sync failed"):
                owner._dispatch(_FIRST, _unexpected_transport)
        with pytest.raises(_DispatchStopped, match="journal could not be synced"):
            owner._dispatch(_NEXT, _unexpected_transport)
