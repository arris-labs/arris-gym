"""Verify the direct Responses API wire contract against a loopback recorder."""

from __future__ import annotations

import base64
import http.client
import json
import tarfile
from collections.abc import Iterator
from contextlib import contextmanager
from decimal import Decimal
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

import pytest
from hypothesis import given
from hypothesis import strategies as st

from benchcad._responses import (
    _MODELS,
    _Attempt,
    _connect,
    _RequestMetadata,
    _reserve_cost,
    _respond,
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
