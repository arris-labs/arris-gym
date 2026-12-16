"""Drive the retry command offline through delivery, extraction and Gym execution."""

from __future__ import annotations

import json
import os
import select
import signal
import sys
import tarfile
import time
from collections.abc import Callable
from contextlib import nullcontext
from datetime import date
from http.client import HTTPConnection
from pathlib import Path
from queue import Queue
from threading import Thread
from types import SimpleNamespace
from typing import Any, cast

import pytest

from arris_gym import Sandbox
from arris_gym.sandbox._zygote import Zygote
from benchcad import _retry_capture, vision2code
from benchcad._matched import _member
from benchcad._responses import _Attempt, _PreparedRequest, _Response, _send_response
from benchcad._retry_dispatch import _Call, _Reservation, _RetryDispatch
from benchcad._retry_requests import _RetryRates
from benchcad_replay_cases import FIXTURES
from test_benchcad_retries_requests import rates as rates

_LUNA = "gpt-6-luna"
_BOX = "import cadquery as cq\nresult = cq.Workplane('XY').box(1, 1, 1)"
_BAD = "raise RuntimeError('retry fixture diagnostic')"
_ORIGINALS = FIXTURES / "retries/eligibility.json"


def _response(
    request: _PreparedRequest, text: str | None, *, incomplete: bool = False, inputs: int = 100
) -> _Attempt:
    payload = {
        "model": request.metadata.model,
        "service_tier": "default",
        "status": "incomplete" if incomplete else "completed",
        "incomplete_details": {"reason": "max_output_tokens"} if incomplete else None,
        "reasoning": {"effort": request.metadata.reasoning_effort},
        "max_output_tokens": 4096,
        "tools": [],
        "tool_choice": "none",
        "store": False,
        "usage": {
            "input_tokens": inputs,
            "output_tokens": 20,
            "total_tokens": inputs + 20,
            "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
            "output_tokens_details": {"reasoning_tokens": 0},
        },
        "output": []
        if text is None
        else [
            {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "output_text", "text": text}],
            }
        ],
    }
    raw = json.dumps(payload).encode()
    return _Attempt(
        request=request.metadata,
        http_status=200,
        payload=raw,
        response=_Response.model_validate_json(raw),
    )


def _raw_delivery(request: _PreparedRequest, payload: bytes) -> _Attempt:
    incoming = SimpleNamespace(status=200, getheader=lambda _: None, read=lambda: payload)
    connection = SimpleNamespace(
        request=lambda *args, **kwargs: None,
        getresponse=lambda: nullcontext(incoming),
        close=lambda: None,
    )
    return _send_response(
        request, api_key="offline-test-key", connect=lambda: cast(HTTPConnection, connection)
    )


@pytest.fixture
def command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rates: _RetryRates
) -> Callable[..., Path]:
    """Run the actual argument path against a chosen subset of real originals."""
    base, out, frozen = (tmp_path / name for name in ("base", "out", "frozen"))
    arm = base / "matched" / _LUNA
    arm.mkdir(parents=True)
    (base / "matched/renders").mkdir()
    frozen.mkdir()
    original_rows = json.loads(_ORIGINALS.read_bytes())["eligible"]
    luna_rows = [row for row in original_rows if row["original_model"] == _LUNA]
    rate_path = tmp_path / "rates.json"
    rate_path.write_text(rates.model_copy(update={"as_of": date.today()}).model_dump_json())
    monkeypatch.setattr(_retry_capture, "_RETRIES", frozen)
    monkeypatch.setenv("OPENAI_API_KEY", "offline-test-key")
    monkeypatch.setattr(vision2code, "_connect", lambda: SimpleNamespace(close=lambda: None))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "vision2code",
            "capture-retries",
            "--base",
            str(base),
            "--rates",
            str(rate_path),
            "--out",
            str(out),
            "--upstream",
            str(tmp_path / "upstream"),
        ],
    )

    def run(
        respond: Callable[[_PreparedRequest], _Attempt],
        *,
        count: int = 2,
        extract: Callable[[str], bytes] | None = str.encode,
        upstream: Path | None = None,
    ) -> Path:
        selected = luna_rows[:count]
        eligibility = json.dumps({"eligible": selected})
        for directory in (frozen, base):
            (directory / "eligibility.json").write_text(eligibility)
        (arm / "predictions.jsonl").write_bytes(
            (FIXTURES / "matched" / _LUNA / "predictions.jsonl").read_bytes()
        )
        with tarfile.open(FIXTURES / "baseline/bundle.tar.gz") as pilot:
            for row in selected:
                name = f"renders/{row['record_id']}.png"
                (base / "matched" / name).write_bytes(_member(pilot, name))

        def transport(prepared: _PreparedRequest, *, api_key: str) -> _Attempt:
            assert api_key == "offline-test-key"
            return respond(prepared)

        monkeypatch.setattr(vision2code, "_send_response", transport)
        if extract is not None:
            monkeypatch.setattr(
                vision2code,
                "open_upstream",
                lambda _: nullcontext(SimpleNamespace(extract=extract)),
            )
        elif upstream is not None:
            sys.argv[-1] = str(upstream)
        vision2code._main()
        return out

    return run


def _journal(out: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in (out / "dispatch.jsonl").read_bytes().splitlines()]


def _observations(out: Path) -> list[_retry_capture._RetryObservation]:
    return [
        _retry_capture._RetryObservation.model_validate_json(path.read_bytes())
        for path in sorted(out.glob("matched-*.json"))
    ]


def _feedback(request: _PreparedRequest) -> dict[str, Any] | None:
    content = json.loads(request.body)["input"][1]["content"]
    return None if len(content) == 2 else json.loads(content[-1]["text"].split("\n", 1)[1])


def test_command_keeps_partial_text_and_uses_each_preceding_execution(
    command: Callable[..., Path],
) -> None:
    sent: list[_PreparedRequest] = []

    def respond(request: _PreparedRequest) -> _Attempt:
        sent.append(request)
        text = ("red", _BAD, _BAD, _BAD, _BOX)[len(sent) - 1]
        return _response(request, text, incomplete=len(sent) == 2)

    out = command(respond)
    rows = _observations(out)
    assert [row.call.attempt for row in rows] == [2, 3, 4, 2]
    assert [row.diagnostic.status.value for row in rows if row.diagnostic] == [
        "runtime",
        "runtime",
        "runtime",
        "ok",
    ]
    assert [row.program for row in rows] == [_BAD, _BAD, _BAD, _BOX]
    for request, row in zip(sent[2:4], rows[:2], strict=True):
        assert _feedback(request) == {
            "program": _BAD,
            "diagnostic": row.diagnostic.model_dump(mode="json") if row.diagnostic else None,
        }
    entries = _journal(out)[1:]
    assert len(entries) == 10
    for request, record in zip(sent, entries[::2], strict=True):
        assert _Reservation.model_validate_json(json.dumps(record)).request_body == request.body

    def unexpected(_: _PreparedRequest) -> _Attempt:
        pytest.fail("the resumed command resent an attempt")

    command(unexpected)
    assert _journal(out)[1:] == entries


@pytest.mark.parametrize("outcome", ["delivery_failed", "missing", "blank", "extraction_failed"])
def test_command_stops_after_non_program_delivery(
    command: Callable[..., Path],
    outcome: str,
) -> None:
    def respond(request: _PreparedRequest) -> _Attempt:
        if _feedback(request) is None:
            return _response(request, "red")
        if outcome == "delivery_failed":
            return _Attempt(
                request=request.metadata,
                payload=b"partial transport bytes",
                failure="transport_error",
                delivery_uncertain=True,
            )
        return _response(
            request, {"missing": None, "blank": " \n", "extraction_failed": _BOX}[outcome]
        )

    def extract(raw: str) -> bytes:
        if outcome == "extraction_failed":
            raise RuntimeError("recording extractor failure")
        return raw.encode()

    out = command(respond, count=1, extract=extract)
    (row,) = _observations(out)
    assert row.failure == outcome
    assert row.diagnostic is None
    assert len(_journal(out)) == 5


@pytest.mark.parametrize(
    "payload",
    [
        b'{"model":"gpt-6-luna","usage":{"input_tokens":16385}}',
        b'{"model":"gpt-6-luna","usage":{"input_tokens":"unknown","output_tokens":4097}}',
        b'{"model":"gpt-6-luna","usage":{"input_tokens":16384.000000000001}}',
    ],
)
def test_command_stops_all_dispatch_on_usage_in_an_invalid_response(
    command: Callable[..., Path], tmp_path: Path, capsys: pytest.CaptureFixture[str], payload: bytes
) -> None:
    sent: list[_PreparedRequest] = []

    def respond(request: _PreparedRequest) -> _Attempt:
        sent.append(request)
        if _feedback(request) is None:
            return _response(request, "red")
        if len(sent) == 2:
            return _raw_delivery(request, payload)
        return _response(request, _BOX)

    out = tmp_path / "out"
    with pytest.raises(SystemExit, match="2"):
        command(respond)
    assert "observed retry usage exceeds its reservation" in capsys.readouterr().err
    assert len(sent) == 2
    assert not _observations(out)
    journal = (out / "dispatch.jsonl").read_bytes()
    entries = _journal(out)
    assert len(entries) == 5
    delivery = _Attempt.model_validate_json(json.dumps(entries[-1]["attempt"]))
    assert delivery.http_status == 200
    assert delivery.payload == payload
    assert delivery.failure == "invalid_response"
    assert delivery.response is None

    with pytest.raises(SystemExit, match="2"):
        command(respond)
    assert "observed retry usage exceeds its reservation" in capsys.readouterr().err
    assert (out / "dispatch.jsonl").read_bytes() == journal
    assert len(sent) == 2


def test_command_continues_after_invalid_response_without_numeric_overage(
    command: Callable[..., Path],
) -> None:
    sent: list[_PreparedRequest] = []

    def respond(request: _PreparedRequest) -> _Attempt:
        sent.append(request)
        if _feedback(request) is None:
            return _response(request, "red")
        if len(sent) == 2:
            return _raw_delivery(
                request,
                b'{"model":"gpt-6-luna","usage":{"input_tokens":"16385","output_tokens":4096}}',
            )
        return _response(request, _BOX)

    out = command(respond)
    assert len(sent) == 3
    first, second = _observations(out)
    assert first.failure == "delivery_failed"
    assert first.observed_usd is None
    assert second.diagnostic is not None
    assert second.diagnostic.status.value == "ok"


def test_command_requires_all_probes_to_pass(command: Callable[..., Path]) -> None:
    def respond(request: _PreparedRequest) -> _Attempt:
        assert _feedback(request) is None
        return _response(request, "wrong")

    with pytest.raises(SystemExit, match="2"):
        command(respond, count=1)


def test_command_skips_an_interrupted_official_reservation(
    command: Callable[..., Path], tmp_path: Path
) -> None:
    def interrupt(request: _PreparedRequest) -> _Attempt:
        if _feedback(request) is None:
            return _response(request, "red")
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        command(interrupt)
    interrupted = _journal(tmp_path / "out")[-1]["call"]
    sent = []

    def resume(request: _PreparedRequest) -> _Attempt:
        sent.append(request)
        return _response(request, _BOX)

    out = command(resume)
    (row,) = _observations(out)
    assert len(sent) == 1
    assert row.call.record_id != interrupted["record_id"]
    assert row.call.attempt == interrupted["attempt"] == 2
    assert len(_journal(out)) == 6


def test_command_refuses_to_resend_an_interrupted_probe(
    command: Callable[..., Path], capsys: pytest.CaptureFixture[str]
) -> None:
    def interrupt(request: _PreparedRequest) -> _Attempt:
        assert _feedback(request) is None
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        command(interrupt, count=1)

    def unexpected(_: _PreparedRequest) -> _Attempt:
        pytest.fail("the command resent an interrupted probe")

    with pytest.raises(SystemExit, match="2"):
        command(unexpected, count=1)
    assert "retry probe has an interrupted reservation" in capsys.readouterr().err


def test_command_stops_when_next_feedback_cannot_fit(
    command: Callable[..., Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sent = []
    program = "raise RuntimeError('x' * 16384)"

    def respond(request: _PreparedRequest) -> _Attempt:
        sent.append(request)
        assert len(sent) <= 2
        return _response(request, "red" if _feedback(request) is None else program)

    with pytest.raises(SystemExit, match="2"):
        command(respond, count=1)
    assert "retry input exceeds the bounded payload envelope" in capsys.readouterr().err
    (row,) = _observations(tmp_path / "out")
    assert row.program == program
    assert row.diagnostic is not None
    assert "x" * 16384 in row.diagnostic.message
    assert len(_journal(tmp_path / "out")) == 5


@pytest.mark.parametrize("when", ["during reservation fsync", "reserved and queued"])
def test_command_stops_queued_call_on_observed_overage(
    command: Callable[..., Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    when: str,
) -> None:
    first: _PreparedRequest | None = None
    sends = 0

    def interrupt(request: _PreparedRequest) -> _Attempt:
        nonlocal first, sends
        sends += 1
        if _feedback(request) is None:
            return _response(request, "red")
        first = request
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        command(interrupt)
    assert first is not None
    overage = _response(first, _BOX, inputs=16_385)
    lines = _journal(tmp_path / "out")
    prior = _Call.model_validate(lines[-1]["call"])
    original_append = _RetryDispatch._append
    original_send = _RetryDispatch._send

    if when == "during reservation fsync":

        def append(owner: _RetryDispatch, entry: Any) -> None:
            if not isinstance(entry, _Reservation):
                original_append(owner, entry)
                return
            original_fsync = os.fsync

            def fsync(fd: int) -> None:
                with monkeypatch.context() as restore:
                    restore.setattr(os, "fsync", original_fsync)
                    owner._record_delivery(prior, overage)
                original_fsync(fd)

            with monkeypatch.context() as patch:
                patch.setattr(os, "fsync", fsync)
                original_append(owner, entry)

        monkeypatch.setattr(_RetryDispatch, "_append", append)
    else:

        def send(owner: _RetryDispatch, call: _Call, transport: Callable[[], _Attempt]) -> _Attempt:
            owner._record_delivery(prior, overage)
            return original_send(owner, call, transport)

        monkeypatch.setattr(_RetryDispatch, "_send", send)

    with pytest.raises(SystemExit, match="2"):
        command(interrupt)
    assert "observed retry usage exceeds its reservation" in capsys.readouterr().err
    assert sends == 2
    events = _journal(tmp_path / "out")
    assert len(events) == len(lines) + 2
    assert events[-1]["attempt"]["response"]["usage"]["input_tokens"] == 16_385
    assert events[-2]["call"]["record_id"] != prior.record_id
    with pytest.raises(SystemExit, match="2"):
        command(interrupt)
    assert "observed retry usage exceeds its reservation" in capsys.readouterr().err
    assert _journal(tmp_path / "out") == events
    assert sends == 2


def _children(pid: int) -> list[int]:
    try:
        return [
            int(value) for value in Path(f"/proc/{pid}/task/{pid}/children").read_text().split()
        ]
    except FileNotFoundError:
        return []


def test_command_cleans_up_live_gym_workers_on_interrupt(
    command: Callable[..., Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    live: Queue[int] = Queue()
    original = Sandbox._live_zygote

    def register(sandbox: Sandbox) -> Zygote:
        zygote = original(sandbox)
        live.put(zygote.pid)
        return zygote

    monkeypatch.setattr(Sandbox, "_live_zygote", register)
    fds: list[int] = []
    sends = 0

    def signal_during_work() -> None:
        zygote = live.get(timeout=10)
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            for warden in _children(zygote):
                workers = _children(warden)
                if workers:
                    fds.extend(os.pidfd_open(pid) for pid in (zygote, warden, *workers))
                    os.kill(os.getpid(), signal.SIGINT)
                    return
            time.sleep(0.01)

    def respond(request: _PreparedRequest) -> _Attempt:
        nonlocal sends
        sends += 1
        text = "red" if _feedback(request) is None else "while True:\n    pass"
        return _response(request, text)

    interrupter = Thread(target=signal_during_work)
    interrupter.start()
    try:
        with pytest.raises(KeyboardInterrupt):
            command(respond, count=1)
    finally:
        interrupter.join(timeout=10)
        try:
            assert len(fds) >= 3
            poll = select.poll()
            for fd in fds:
                poll.register(fd, select.POLLIN)
            assert {fd for fd, _ in poll.poll(0)} == set(fds)
        finally:
            for fd in fds:
                os.close(fd)
    assert sends == 2
    assert len(_journal(tmp_path / "out")) == 5
    assert not _observations(tmp_path / "out")


@pytest.mark.oracle
@pytest.mark.external
def test_command_uses_the_pinned_extractor_with_hostile_text(command: Callable[..., Path]) -> None:
    checkout = os.environ.get("BENCHCAD_CHECKOUT")
    if checkout is None:
        pytest.skip("set BENCHCAD_CHECKOUT to the pinned upstream checkout")

    def respond(request: _PreparedRequest) -> _Attempt:
        feedback = _feedback(request)
        if feedback is None:
            return _response(request, "red")
        program = _BAD if feedback["program"] != _BAD else _BOX
        raw = f"prose outside the fence\n```python\n{program}\n```\n"
        return _response(request, raw, incomplete=True)

    out = command(respond, count=1, extract=None, upstream=Path(checkout))
    assert [row.program for row in _observations(out)] == [_BAD, _BOX]
