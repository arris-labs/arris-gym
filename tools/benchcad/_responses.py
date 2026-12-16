"""One tool-free Responses API request for a text-and-PNG input."""

from __future__ import annotations

import base64
import http.client
import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
from http import HTTPStatus
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError

_IMAGE_DETAIL = "high"
_REASONING_EFFORT = "low"
_MAX_OUTPUT_TOKENS = 4096
_SERVICE_TIER = "default"
_REQUEST_TIMEOUT = 180.0  # Allow reasoning and generation up to the output cap.
_INPUT_TOKEN_ESTIMATE = 4096  # Reserve for the prompt and one frozen PNG (ADR-0033).
# USD per million tokens at Standard short-context rates, assuming cache writes
# for all input tokens. OpenAI's pricing and the budget are recorded in ADR-0033.
_RESERVE_RATES = {
    "gpt-6-luna": (Decimal("0.125"), Decimal("0.50")),
    "gpt-6.1-terra": (Decimal("1.25"), Decimal("5.00")),
    "gpt-6.2-sol": (Decimal("2.50"), Decimal("10.00")),
    "gpt-6.2-astra": (Decimal("10.00"), Decimal("40.00")),
}
_MODELS = tuple(_RESERVE_RATES)
_Tokens = Annotated[int, Field(ge=0)]


class _Telemetry(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True)


class _InputTokens(_Telemetry):
    cached_tokens: _Tokens | None = None
    cache_write_tokens: _Tokens | None = None


class _OutputTokens(_Telemetry):
    reasoning_tokens: _Tokens | None = None


class _Usage(_Telemetry):
    input_tokens: _Tokens | None = None
    output_tokens: _Tokens | None = None
    total_tokens: _Tokens | None = None
    input_tokens_details: _InputTokens | None = None
    output_tokens_details: _OutputTokens | None = None


class _Incomplete(_Telemetry):
    reason: str | None = None


class _Content(_Telemetry):
    type: str
    text: str | None = None
    refusal: str | None = None


class _Output(_Telemetry):
    type: str
    role: str | None = None
    content: tuple[_Content, ...] = ()


class _Response(_Telemetry):
    id: str | None = None
    model: str
    status: str | None = None
    incomplete_details: _Incomplete | None = None
    service_tier: str | None = None
    usage: _Usage | None = None
    output: tuple[_Output, ...]

    @property
    def _text(self) -> str | None:
        """Return output text in API order, including any partial output."""
        chunks = [
            part.text
            for item in self.output
            if item.type == "message" and item.role == "assistant"
            for part in item.content
            if part.type == "output_text" and part.text is not None
        ]
        return "".join(chunks) if chunks else None


class _RequestMetadata(_Telemetry):
    model: str
    max_output_tokens: int = _MAX_OUTPUT_TOKENS
    image_detail: str = _IMAGE_DETAIL
    reasoning_effort: str = _REASONING_EFFORT
    service_tier: str = _SERVICE_TIER
    request_sha256: str
    render_sha256: str


class _Attempt(_Telemetry):
    """Preserve the status, safe request metadata and received body bytes."""

    model_config = ConfigDict(ser_json_bytes="base64", val_json_bytes="base64")

    request: _RequestMetadata
    http_status: int | None = None
    request_id: str | None = None
    payload: bytes | None = None
    response: _Response | None = None
    failure: Literal["http_error", "transport_error", "invalid_response"] | None = None
    transport_error: str | None = None
    delivery_uncertain: bool = False


def _reserve_cost(model: str) -> Decimal:
    """Estimate a Standard request with a full output and the reserved input."""
    input_rate, output_rate = _RESERVE_RATES[model]
    return (_INPUT_TOKEN_ESTIMATE * input_rate + _MAX_OUTPUT_TOKENS * output_rate) / 1_000_000


def _connect() -> http.client.HTTPConnection:
    proxy_url = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if not proxy_url:
        return http.client.HTTPSConnection("api.openai.com", timeout=_REQUEST_TIMEOUT)
    proxy = urlsplit(proxy_url)
    if (
        proxy.scheme != "http"
        or not proxy.hostname
        or proxy.username is not None
        or proxy.path not in ("", "/")
        or proxy.query
        or proxy.fragment
    ):
        raise ValueError("HTTPS_PROXY must be an unauthenticated HTTP proxy URL")
    connection = http.client.HTTPSConnection(
        proxy.hostname, proxy.port or 80, timeout=_REQUEST_TIMEOUT
    )
    connection.set_tunnel("api.openai.com", 443)
    return connection


def _validate_api_key(api_key: str) -> None:
    if not api_key or any(not 33 <= ord(char) <= 126 for char in api_key):
        raise ValueError("a valid OPENAI_API_KEY is required")


@dataclass(frozen=True)
class _PreparedRequest:
    body: bytes
    metadata: _RequestMetadata


def _prepare_response_request(
    model: str,
    system: str,
    user: str,
    render: bytes,
    *,
    effort: str = _REASONING_EFFORT,
    feedback: str | None = None,
) -> _PreparedRequest:
    image_url = "data:image/png;base64," + base64.b64encode(render).decode("ascii")
    content: list[JsonValue] = [
        {"type": "input_image", "image_url": image_url, "detail": _IMAGE_DETAIL},
        {"type": "input_text", "text": user},
    ]
    if feedback is not None:
        content.append({"type": "input_text", "text": feedback})
    body = json.dumps(
        {
            "model": model,
            "input": [
                {"role": "system", "content": [{"type": "input_text", "text": system}]},
                {"role": "user", "content": content},
            ],
            "reasoning": {"effort": effort},
            "max_output_tokens": _MAX_OUTPUT_TOKENS,
            "tool_choice": "none",
            "store": False,
            "service_tier": _SERVICE_TIER,
        },
        ensure_ascii=False,
    ).encode("utf-8")
    return _PreparedRequest(
        body=body,
        metadata=_RequestMetadata(
            model=model,
            reasoning_effort=effort,
            request_sha256=sha256(body).hexdigest(),
            render_sha256=sha256(render).hexdigest(),
        ),
    )


def _respond(
    model: str,
    system: str,
    user: str,
    render: bytes,
    *,
    api_key: str,
    connect: Callable[[], http.client.HTTPConnection] = _connect,
) -> _Attempt:
    """Submit one request and retain its response without replaying a failure."""
    return _send_response(
        _prepare_response_request(model, system, user, render), api_key=api_key, connect=connect
    )


def _send_response(
    prepared: _PreparedRequest,
    *,
    api_key: str,
    connect: Callable[[], http.client.HTTPConnection] = _connect,
) -> _Attempt:
    """Send exactly the prepared body once and retain the response or transport outcome."""
    _validate_api_key(api_key)
    request = prepared.metadata
    http_status = None
    request_id = None
    try:
        connection = connect()
        try:
            connection.request(
                "POST",
                "/v1/responses",
                body=prepared.body,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            )
            with connection.getresponse() as incoming:
                http_status = incoming.status
                request_id = incoming.getheader("x-request-id")
                payload = incoming.read()
        finally:
            connection.close()
    except (OSError, http.client.HTTPException) as exc:
        return _Attempt(
            request=request,
            http_status=http_status,
            request_id=request_id,
            payload=exc.partial if isinstance(exc, http.client.IncompleteRead) else None,
            failure="transport_error",
            transport_error=type(exc).__name__,
            delivery_uncertain=True,
        )

    if not 200 <= http_status < 300:
        return _Attempt(
            request=request,
            http_status=http_status,
            request_id=request_id,
            payload=payload,
            failure="http_error",
            delivery_uncertain=(
                http_status == HTTPStatus.REQUEST_TIMEOUT
                or http_status >= HTTPStatus.INTERNAL_SERVER_ERROR
            ),
        )
    try:
        response = _Response.model_validate_json(payload)
    except ValidationError:
        return _Attempt(
            request=request,
            http_status=http_status,
            request_id=request_id,
            payload=payload,
            failure="invalid_response",
        )
    return _Attempt(
        request=request,
        http_status=http_status,
        request_id=request_id,
        payload=payload,
        response=response,
    )
