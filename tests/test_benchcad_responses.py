"""Verify the direct Responses API wire contract against a loopback recorder."""

from __future__ import annotations

import base64
import gzip
import http.client
import json
import shutil
import sys
import tarfile
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from decimal import Decimal
from functools import partial
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Event, Thread
from typing import TextIO

import pytest
from hypothesis import given
from hypothesis import strategies as st

from benchcad import _capture, probe_responses
from benchcad._budget import _append_reservation
from benchcad._bundle import UpstreamGrade, _Grade, _Manifest, _Prediction, _read_rows
from benchcad._capture import _capture_matched, _CaptureRow
from benchcad._matched import _MATCHED, _Cohort, _prepare_matched
from benchcad._responses import (
    _MODELS,
    _Attempt,
    _connect,
    _RequestMetadata,
    _reserve_cost,
    _respond,
    _Response,
)

_BASELINE = Path(__file__).parent / "fixtures/benchcad-vision2code/baseline/bundle.tar.gz"
_FAKE_KEY = "test-key"


def test_openai_connection_tunnels_through_configured_proxy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tunnels = []

    def record_tunnel(connection: http.client.HTTPSConnection, host: str, port: int) -> None:
        tunnels.append((connection.host, connection.port, host, port))

    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:7890")
    monkeypatch.setattr(http.client.HTTPSConnection, "set_tunnel", record_tunnel)
    _connect().close()
    assert tunnels == [("127.0.0.1", 7890, "api.openai.com", 443)]


@contextmanager
def _recorder(
    replies: list[tuple[int, bytes] | None],
) -> Iterator[tuple[int, list[tuple[str, str | None, bytes]]]]:
    requests: list[tuple[str, str | None, bytes]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            payload = self.rfile.read(int(self.headers["Content-Length"]))
            requests.append((self.path, self.headers.get("Authorization"), payload))
            reply = replies[len(requests) - 1]
            if reply is None:
                return
            status, data = reply
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("x-request-id", f"request-{len(requests)}")
            self.end_headers()
            self.wfile.write(data)

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            yield server.server_port, requests
        finally:
            server.shutdown()
            thread.join()


def test_requests_contain_only_their_own_pinned_text_and_png() -> None:
    with tarfile.open(_BASELINE, "r:gz") as bundle:
        predictions = bundle.extractfile("predictions.jsonl")
        assert predictions is not None
        first, second = (json.loads(predictions.readline()) for _ in range(2))
        pngs = []
        for row in (first, second):
            render = bundle.extractfile(f"renders/{row['record_id']}.png")
            assert render is not None
            pngs.append(render.read())
    prompt = json.loads(first["prompt"])
    assert json.loads(second["prompt"]) == prompt
    assert pngs[0] != pngs[1]

    output = "  ```python\r\n# ½\nresult = "
    reply = {
        "id": "response-that-must-not-carry-over",
        "model": "gpt-6.2-sol-test-pin",
        "status": "incomplete",
        "incomplete_details": {"reason": "max_output_tokens"},
        "output": [
            {"type": "reasoning", "content": [{"type": "reasoning_text", "text": "ignore"}]},
            {
                "type": "message",
                "role": "assistant",
                "content": [
                    {"type": "output_text", "text": output[:5]},
                    {"type": "output_text", "text": output[5:]},
                ],
            },
        ],
        "usage": {
            "input_tokens": 500,
            "input_tokens_details": {"cached_tokens": 34, "cache_write_tokens": 56},
            "output_tokens": 4096,
            "output_tokens_details": {"reasoning_tokens": 4000},
            "total_tokens": 4596,
        },
        "service_tier": "default",
    }
    reply_bytes = json.dumps(reply, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"
    refusal = b'{"model":"gpt-6.2-sol","status":"completed","output":[{"type":"message",'
    refusal += b'"role":"assistant","content":[{"type":"refusal","refusal":"Refused"}]}]}'
    with _recorder([(200, reply_bytes), (200, refusal)]) as (port, requests):

        def connect() -> http.client.HTTPConnection:
            return http.client.HTTPConnection("127.0.0.1", port, timeout=2)

        first_attempt = _respond(
            "gpt-6.2-sol",
            prompt["system"],
            prompt["user"],
            pngs[0],
            api_key=_FAKE_KEY,
            connect=connect,
        )
        second_attempt = _respond(
            "gpt-6.2-sol",
            prompt["system"],
            prompt["user"],
            pngs[1],
            api_key=_FAKE_KEY,
            connect=connect,
        )

    assert len(requests) == 2
    for (path, authorization, payload), png, attempt in zip(
        requests, pngs, (first_attempt, second_attempt), strict=True
    ):
        assert path == "/v1/responses"
        assert authorization == f"Bearer {_FAKE_KEY}"
        request = json.loads(payload)
        image_url = request["input"][1]["content"][0].pop("image_url")
        prefix, encoded = image_url.split(",", 1)
        assert prefix == "data:image/png;base64"
        assert base64.b64decode(encoded, validate=True) == png
        assert request == {
            "model": "gpt-6.2-sol",
            "input": [
                {"role": "system", "content": [{"type": "input_text", "text": prompt["system"]}]},
                {
                    "role": "user",
                    "content": [
                        {"type": "input_image", "detail": "high"},
                        {"type": "input_text", "text": prompt["user"]},
                    ],
                },
            ],
            "reasoning": {"effort": "low"},
            "max_output_tokens": 4096,
            "store": False,
            "tool_choice": "none",
            "service_tier": "default",
        }
        assert attempt.request.request_sha256 == sha256(payload).hexdigest()
        assert attempt.request.render_sha256 == sha256(png).hexdigest()
        archive = attempt.model_dump_json()
        assert _FAKE_KEY not in archive
        assert _Attempt.model_validate_json(archive) == attempt

    assert first_attempt.failure is None
    assert first_attempt.http_status == 200
    assert first_attempt.request_id == "request-1"
    assert first_attempt.payload == reply_bytes
    first_response = first_attempt.response
    assert first_response is not None
    assert first_response.model == "gpt-6.2-sol-test-pin"
    assert first_response.status == "incomplete"
    assert first_response._text == output
    assert first_response.incomplete_details is not None
    assert first_response.incomplete_details.reason == "max_output_tokens"
    assert first_response.usage is not None
    assert first_response.usage.model_dump() == reply["usage"]

    assert second_attempt.payload == refusal
    second_response = second_attempt.response
    assert second_response is not None
    assert second_response._text is None
    assert second_response.output[0].content[0].refusal == "Refused"
    assert second_response.usage is None
    assert second_response.incomplete_details is None


def test_http_and_transport_failures_keep_one_attempt_each() -> None:
    replies = [(429, b"limit"), None, (502, b"gateway"), (408, b"timeout"), (200, b"not JSON")]
    with _recorder(replies) as (port, requests):

        def connect() -> http.client.HTTPConnection:
            return http.client.HTTPConnection("127.0.0.1", port, timeout=2)

        attempts = [
            _respond("gpt-6-luna", "system", "user", b"png", api_key=_FAKE_KEY, connect=connect)
            for _ in replies
        ]

    assert len(requests) == len(replies)
    http_error, disconnected, gateway, timeout, invalid = attempts
    assert (http_error.failure, http_error.http_status, http_error.payload) == (
        "http_error",
        429,
        b"limit",
    )
    assert not http_error.delivery_uncertain
    assert (disconnected.failure, disconnected.transport_error) == (
        "transport_error",
        "RemoteDisconnected",
    )
    assert disconnected.delivery_uncertain
    assert (gateway.failure, gateway.http_status, gateway.payload) == (
        "http_error",
        502,
        b"gateway",
    )
    assert gateway.delivery_uncertain
    assert (timeout.failure, timeout.http_status, timeout.payload) == (
        "http_error",
        408,
        b"timeout",
    )
    assert timeout.delivery_uncertain
    assert (invalid.failure, invalid.http_status, invalid.payload) == (
        "invalid_response",
        200,
        b"not JSON",
    )
    assert all(attempt.response is None for attempt in attempts)


@given(st.binary())
def test_attempt_archive_round_trips_arbitrary_response_bytes(payload: bytes) -> None:
    request = _RequestMetadata(model="gpt-6-luna", request_sha256="0" * 64, render_sha256="1" * 64)
    attempt = _Attempt(request=request, payload=payload)
    assert _Attempt.model_validate_json(attempt.model_dump_json()) == attempt


def test_reservation_includes_four_probes_and_thirty_requests_per_model() -> None:
    assert sum(_reserve_cost(model) for model in _MODELS) == Decimal("0.284160")
    assert sum(31 * _reserve_cost(model) for model in _MODELS) == Decimal("8.808960")


def _expansion_rates() -> dict[str, dict[str, str]]:
    return {
        "gpt-6.1-terra": {
            "input": "1",
            "cached_input": "0.05",
            "cache_write": "1.25",
            "output": "5",
        },
        "gpt-6.2-astra": {
            "input": "8",
            "cached_input": "0.40",
            "cache_write": "10",
            "output": "40",
        },
    }


@pytest.mark.parametrize(
    ("astra_output", "budget", "needed"),
    [("40", "20.966399", "20.966400"), ("50", "22", "24.693760")],
)
def test_expansion_probes_reject_insufficient_full_reservation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    astra_output: str,
    budget: str,
    needed: str,
) -> None:
    rates = _expansion_rates()
    rates["gpt-6.2-astra"]["output"] = astra_output
    snapshot = tmp_path / "rates.json"
    snapshot.write_text(json.dumps({"as_of": "2026-11-29", "models": rates}))
    out = tmp_path / "probes"
    monkeypatch.setenv("OPENAI_API_KEY", _FAKE_KEY)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "probe_responses",
            str(out),
            "--cohort",
            "expansion",
            "--budget-usd",
            budget,
            "--rate-snapshot",
            str(snapshot),
        ],
    )

    def reject(*args: object, **kwargs: object) -> _Attempt:
        pytest.fail("a budget rejection dispatched a probe")

    monkeypatch.setattr(probe_responses, "_respond", reject)
    with pytest.raises(SystemExit, match="2"):
        probe_responses._main()
    assert needed in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.parametrize("interrupt", [False, True])
def test_expansion_probes_journal_reservations_before_dispatch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    interrupt: bool,
) -> None:
    snapshot = tmp_path / "rates.json"
    snapshot.write_text(json.dumps({"as_of": "2026-11-29", "models": _expansion_rates()}))
    out = tmp_path / "probes"
    journal = out / "reservations.jsonl"
    monkeypatch.setenv("OPENAI_API_KEY", _FAKE_KEY)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "probe_responses",
            str(out),
            "--cohort",
            "expansion",
            "--budget-usd",
            "20.9664",
            "--rate-snapshot",
            str(snapshot),
        ],
    )
    sent: list[str] = []
    models = ["gpt-6.1-terra", "gpt-6.2-astra"]

    def respond(model: str, system: str, user: str, png: bytes, *, api_key: str) -> _Attempt:
        assert (system, user) == (
            "Describe the image. Answer with the color only.",
            "What color fills this image?",
        )
        assert png == (out / "probe.png").read_bytes()
        assert api_key == _FAKE_KEY
        assert (out / "rates.json").read_bytes() == snapshot.read_bytes()
        sent.append(model)
        entries = [json.loads(line) for line in journal.read_text().splitlines()]
        assert [
            (entry["record_id"], entry["model"], Decimal(entry["reserved_usd"]))
            for entry in entries
        ] == [
            ("probe", arm, cost)
            for arm, cost in zip(sent, (Decimal("0.0256"), Decimal("0.2048")), strict=False)
        ]
        if interrupt and model == models[1]:
            raise KeyboardInterrupt
        return _Attempt(
            request=_RequestMetadata(
                model=model, request_sha256="0" * 64, render_sha256=sha256(png).hexdigest()
            ),
            failure="transport_error",
            delivery_uncertain=True,
        )

    monkeypatch.setattr(probe_responses, "_respond", respond)
    if interrupt:
        with pytest.raises(KeyboardInterrupt):
            probe_responses._main()
    else:
        probe_responses._main()
    assert sent == models
    assert len(journal.read_text().splitlines()) == 2
    terra = _Attempt.model_validate_json((out / f"{models[0]}.json").read_bytes())
    assert terra.delivery_uncertain
    assert (out / f"{models[1]}.json").exists() is not interrupt
    with pytest.raises(SystemExit, match="2"):
        probe_responses._main()
    assert sent == models


@pytest.fixture(scope="module")
def expansion_bundle(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("benchcad-expansion") / "bundle"
    _prepare_matched(out, cohort="expansion")
    return out


@pytest.fixture
def expansion_probes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    rates = tmp_path / "rates.json"
    rates.write_text(json.dumps({"as_of": "2026-11-29", "models": _expansion_rates()}))
    probes = tmp_path / "probes"
    monkeypatch.setenv("OPENAI_API_KEY", _FAKE_KEY)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "probe_responses",
            str(probes),
            "--cohort",
            "expansion",
            "--budget-usd",
            "22",
            "--rate-snapshot",
            str(rates),
        ],
    )

    def respond(model: str, system: str, user: str, png: bytes, *, api_key: str) -> _Attempt:
        payload = json.dumps(
            {
                "model": model,
                "status": "completed",
                "service_tier": "default",
                "usage": {"input_tokens": 31},
                "output": [],
            }
        ).encode()
        return _Attempt(
            request=_RequestMetadata(
                model=model, request_sha256="0" * 64, render_sha256=sha256(png).hexdigest()
            ),
            http_status=200,
            payload=payload,
            response=_Response.model_validate_json(payload),
        )

    monkeypatch.setattr(probe_responses, "_respond", respond)
    probe_responses._main()
    return rates, probes


def _pilot_prompt() -> tuple[str, str]:
    with tarfile.open(_BASELINE, "r:gz") as archive:
        stream = archive.extractfile("predictions.jsonl")
        assert stream is not None
        with stream:
            prompt = json.loads(json.loads(stream.readline())["prompt"])
    return str(prompt["system"]), str(prompt["user"])


@pytest.mark.parametrize("cohort", ["matched", "expansion"])
def test_capture_reproduces_the_pinned_wire_contract_on_both_cohorts(
    cohort: _Cohort,
    expansion_bundle: Path,
    expansion_probes: tuple[Path, Path],
    tmp_path: Path,
) -> None:
    expansion = cohort == "expansion"
    rates, probes = expansion_probes
    bundle = expansion_bundle
    models: tuple[str, ...] = ("gpt-6.1-terra", "gpt-6.2-astra")
    if not expansion:
        bundle = tmp_path / "matched"
        _prepare_matched(bundle)
        models = _MODELS
    system, user = _pilot_prompt()
    tasks = _Manifest.model_validate_json((bundle / "manifest.json").read_bytes()).tasks
    incomplete = json.dumps(
        {
            "model": "gpt-6.1-terra",
            "status": "incomplete",
            "incomplete_details": {"reason": "max_output_tokens"},
            "output": [
                {
                    "type": "message",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": "result ="}],
                }
            ],
            "usage": {"input_tokens": 600, "output_tokens": 4096},
        }
    ).encode()
    replies = [(200, incomplete), None] + [(503, b"busy")] * (len(tasks) * len(models) - 2)
    out = tmp_path / "capture"

    with _recorder(replies) as (port, requests):

        def connect() -> http.client.HTTPConnection:
            return http.client.HTTPConnection("127.0.0.1", port, timeout=2)

        _capture_matched(
            bundle,
            out,
            budget=Decimal("22" if expansion else "10"),
            workers=1,
            prior=None if expansion else Decimal("0.568320"),
            rate_snapshot=rates if expansion else None,
            probes=probes if expansion else None,
            cohort=cohort,
            prompt=lambda _target, _render: (system, user),
            respond=partial(_respond, api_key=_FAKE_KEY, connect=connect),
            extract=lambda raw: raw.encode(),
        )

    assert len(requests) == (180 if expansion else 120)
    measured = [(task, model) for task in tasks for model in models]
    for (task, model), (_, _, data) in zip(measured, requests, strict=True):
        render = (bundle / "renders" / f"{task.record_id}.png").read_bytes()
        body = json.loads(data)
        assert body == {
            "model": model,
            "input": [
                {"role": "system", "content": [{"type": "input_text", "text": system}]},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_image",
                            "detail": "high",
                            "image_url": "data:image/png;base64,"
                            + base64.b64encode(render).decode(),
                        },
                        {"type": "input_text", "text": user},
                    ],
                },
            ],
            "reasoning": {"effort": "low"},
            "max_output_tokens": 4096,
            "tool_choice": "none",
            "store": False,
            "service_tier": "default",
        }
    summary = json.loads((out / "capture.json").read_bytes())
    assert set(summary["arms"]) == set(models)
    entries = [json.loads(line) for line in (out / "reservations.jsonl").read_text().splitlines()]
    assert [(entry["record_id"], entry["model"]) for entry in entries] == [
        (task.record_id, model) for task, model in measured
    ]
    for model in models:
        evidence = gzip.decompress((out / model / "responses.jsonl.gz").read_bytes()).splitlines()
        responses = [_CaptureRow.model_validate_json(line) for line in evidence]
        assert [response.record_id for response in responses] == [task.record_id for task in tasks]
        assert all(response.skipped is None for response in responses)
        first = responses[0].attempt
        assert first is not None
        if model == models[0]:
            assert first.response is not None
            assert first.response._text == "result ="
        elif model == models[1]:
            assert first.delivery_uncertain
            assert first.failure == "transport_error"
        if not expansion:
            original = gzip.decompress(
                (_MATCHED / model / "responses.jsonl.gz").read_bytes()
            ).splitlines()
            assert [json.loads(row)["attempt"]["request"] for row in evidence] == [
                json.loads(row)["attempt"]["request"] for row in original
            ]
    if expansion:
        assert Decimal(summary["prior_reserved_usd"]) == Decimal("0.230400")
        assert Decimal(summary["total_reserved_usd"]) == Decimal("20.966400")
        assert (out / "rates.json").read_bytes() == rates.read_bytes()
        assert summary["rates_sha256"] == sha256(rates.read_bytes()).hexdigest()
        assert (out / "probes/reservations.jsonl").read_bytes() == (
            probes / "reservations.jsonl"
        ).read_bytes()
        assert all(
            digest == sha256((out / "probes" / name).read_bytes()).hexdigest()
            for name, digest in summary["probes_sha256"].items()
        )

        # Attach synthetic upstream rows to exercise the offline replay bundles
        # that preparation can materialize after both graders finish.
        for model in models:
            arm = out / model
            predictions = _read_rows(arm / "predictions.jsonl", _Prediction)
            grades = [
                _Grade(
                    record_id=task.record_id,
                    target_sha256=task.target_sha256,
                    program_sha256=prediction.program_sha256,
                    grade=UpstreamGrade(
                        outcome="missing" if prediction.program is None else "export_error",
                        iou=0.0,
                    ),
                )
                for task, prediction in zip(tasks, predictions, strict=True)
            ]
            (arm / "upstream.jsonl").write_text(
                "".join(row.model_dump_json() + "\n" for row in grades)
            )
        replay_bundles = tmp_path / "replay-bundles"
        _prepare_matched(replay_bundles, frozen=out, cohort=cohort, include_api_arms=True)
        assert {
            path.name for path in replay_bundles.iterdir() if (path / "upstream.jsonl").exists()
        } == set(models)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("rates", "rate snapshot differs"),
        ("probe", "exceeding the 4096-token estimate"),
        ("journal", "probe reservations differ"),
        ("budget", r"requires a total \$20.966400 reservation"),
        ("render", "render file hash differs"),
        ("started", "already admitted an expansion capture"),
    ],
)
def test_capture_rejects_expansion_preflight_failures_before_dispatch(
    expansion_bundle: Path,
    expansion_probes: tuple[Path, Path],
    tmp_path: Path,
    change: str,
    message: str,
) -> None:
    rates, probes = expansion_probes
    bundle = expansion_bundle
    budget = Decimal("22")
    match change:
        case "rates":
            rates.write_bytes(rates.read_bytes() + b"\n")
        case "probe":
            attempt = probes / "gpt-6.1-terra.json"
            entry = json.loads(attempt.read_bytes())
            entry["response"]["usage"]["input_tokens"] = 4097
            attempt.write_text(json.dumps(entry))
        case "journal":
            path = probes / "reservations.jsonl"
            path.write_bytes(path.read_bytes().splitlines()[0] + b"\n")
        case "budget":
            budget = Decimal("20.966399")
        case "render":
            bundle = tmp_path / "bad-render"
            shutil.copytree(expansion_bundle, bundle)
            min((bundle / "renders").iterdir()).write_bytes(b"changed")
        case "started":
            (probes / "capture-started").touch()
    out = tmp_path / "capture"

    def respond(*_args: str | bytes) -> _Attempt:
        pytest.fail("a preflight failure dispatched an official attempt")

    with pytest.raises(ValueError, match=message):
        _capture_matched(
            bundle,
            out,
            budget=budget,
            workers=1,
            cohort="expansion",
            rate_snapshot=rates,
            probes=probes,
            prompt=lambda _target, _render: _pilot_prompt(),
            respond=respond,
            extract=str.encode,
        )
    assert not out.exists()


@pytest.mark.parametrize("stop_during", ["sequential", "reservation", "worker_start"])
def test_capture_records_budget_skips_when_observed_input_exceeds_the_estimate(
    expansion_bundle: Path,
    expansion_probes: tuple[Path, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    stop_during: str,
) -> None:
    rates, probes = expansion_probes
    out = tmp_path / "capture"
    called: list[str] = []
    release_terra = Event()
    terra_finished = Event()

    def append_reservation(journal: TextIO, record_id: str, model: str, cost: Decimal) -> None:
        if stop_during == "reservation" and model == "gpt-6.2-astra":
            release_terra.set()
            assert terra_finished.wait(timeout=5)
        _append_reservation(journal, record_id, model, cost)

    class CaptureExecutor(ThreadPoolExecutor):
        terra_submitted = False

        def submit[T, **P](
            self, fn: Callable[P, T], /, *args: P.args, **kwargs: P.kwargs
        ) -> Future[T]:
            first = not self.terra_submitted
            self.terra_submitted = True

            def invoke() -> T:
                if stop_during == "worker_start" and not first:
                    release_terra.set()
                    assert terra_finished.wait(timeout=5)
                return fn(*args, **kwargs)

            future = super().submit(invoke)
            if first:
                future.add_done_callback(lambda _: terra_finished.set())
            return future

    if stop_during != "sequential":
        monkeypatch.setattr(_capture, "_append_reservation", append_reservation)
        monkeypatch.setattr(_capture, "ThreadPoolExecutor", CaptureExecutor)

    def respond(model: str, system: str, user: str, render: bytes) -> _Attempt:
        called.append(model)
        assert model == "gpt-6.1-terra"
        if stop_during != "sequential":
            assert release_terra.wait(timeout=5)
        payload = json.dumps(
            {
                "status": "incomplete",
                "model": model,
                "output": [],
                "usage": {"input_tokens": 4097},
            }
        ).encode()
        return _Attempt(
            request=_RequestMetadata(
                model=model, request_sha256="0" * 64, render_sha256=sha256(render).hexdigest()
            ),
            http_status=200,
            payload=payload,
            response=_Response.model_validate_json(payload),
        )

    with pytest.raises(ValueError, match="exceeding the 4096-token estimate"):
        _capture_matched(
            expansion_bundle,
            out,
            budget=Decimal("22"),
            workers=1 if stop_during == "sequential" else 2,
            cohort="expansion",
            rate_snapshot=rates,
            probes=probes,
            prompt=lambda _target, _render: _pilot_prompt(),
            respond=respond,
            extract=str.encode,
        )
    assert called == ["gpt-6.1-terra"]
    assert (probes / "capture-started").exists()
    summary = json.loads((out / "capture.json").read_bytes())
    assert "4097 input tokens" in summary["budget_stop"]
    reservations = [
        json.loads(line) for line in (out / "reservations.jsonl").read_text().splitlines()
    ]
    assert [(row["model"], Decimal(row["reserved_usd"])) for row in reservations] == (
        [("gpt-6.1-terra", Decimal("0.025600"))]
        if stop_during == "sequential"
        else [("gpt-6.1-terra", Decimal("0.025600")), ("gpt-6.2-astra", Decimal("0.204800"))]
    )
    assert Decimal(summary["total_reserved_usd"]) == Decimal(
        "0.256000" if stop_during == "sequential" else "0.460800"
    )
    for model, attempted in (("gpt-6.1-terra", 1), ("gpt-6.2-astra", 0)):
        archive = gzip.decompress((out / model / "responses.jsonl.gz").read_bytes())
        rows = [_CaptureRow.model_validate_json(row) for row in archive.splitlines()]
        assert len(rows) == 90
        assert summary["arms"][model]["attempted"] == attempted
        assert all(row.attempt is None and row.skipped == "budget" for row in rows[attempted:])
        if attempted:
            attempt = rows[0].attempt
            assert attempt is not None
            assert attempt.response is not None
            assert attempt.response.usage is not None
            assert attempt.response.usage.input_tokens == 4097
