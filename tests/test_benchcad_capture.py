"""Verify the frozen four-arm capture and its one-shot reservation offline."""

from __future__ import annotations

import gzip
import json
from decimal import Decimal
from pathlib import Path

import pytest

from benchcad._bundle import _Manifest, _Prediction, _read_rows, _sha
from benchcad._capture import _capture_matched, _CaptureRow
from benchcad._matched import _MATCHED, _prepare_matched
from benchcad._responses import _MODELS, _Attempt, _RequestMetadata, _reserve_cost, _Response


@pytest.fixture
def matched(tmp_path: Path) -> Path:
    root = tmp_path / "bundle"
    _prepare_matched(root)
    return root


def _prompt(bundle: Path) -> tuple[str, str]:
    row = _read_rows(bundle / "qwen/predictions.jsonl", _Prediction)[0]
    prompt = json.loads(row.prompt)
    return str(prompt["system"]), str(prompt["user"])


def test_matched_capture_keeps_all_failures_and_reserves_each_call_once(
    matched: Path, tmp_path: Path
) -> None:
    system, user = _prompt(matched)
    prior = Decimal("0.568320")
    out = tmp_path / "captured"
    charged = sum(_reserve_cost(model) for model in _MODELS) + _reserve_cost(_MODELS[0])
    ids = [
        row["record_id"] for row in json.loads((matched / "manifest.json").read_bytes())["tasks"]
    ]
    first = (matched / "renders" / f"{ids[0]}.png").read_bytes()
    second = (matched / "renders" / f"{ids[1]}.png").read_bytes()
    partial = "  result = \r\n"
    refusal = (
        b'{"model":"served","status":"completed","output":[{"type":"message","role":"assistant",'
        b'"content":[{"type":"refusal","refusal":"declined"}]}]}'
    )
    incomplete = json.dumps(
        {
            "model": "served",
            "status": "incomplete",
            "incomplete_details": {"reason": "max_output_tokens"},
            "output": [
                {
                    "type": "message",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": partial}],
                }
            ],
            "usage": {"input_tokens": 600, "output_tokens": 4096},
        }
    ).encode()

    def respond(model: str, sent_system: str, sent_user: str, render: bytes) -> _Attempt:
        assert (sent_system, sent_user) == (system, user)
        assert render in (first, second)
        record_id = ids[0] if render == first else ids[1]
        journal = (out / "reservations.jsonl").read_text().splitlines()
        assert (
            sum(
                json.loads(line)["model"] == model and json.loads(line)["record_id"] == record_id
                for line in journal
            )
            == 1
        )
        request = _RequestMetadata(model=model, render_sha256=_sha(render), request_sha256="0" * 64)
        if model == _MODELS[0] and render == first:
            return _Attempt(request=request, payload=b"\xff", http_status=429, failure="http_error")
        if model == _MODELS[1]:
            return _Attempt(request=request, failure="transport_error", delivery_uncertain=True)
        payload = refusal if model == _MODELS[2] else incomplete
        return _Attempt(
            request=request,
            http_status=200,
            payload=payload,
            response=_Response.model_validate_json(payload),
        )

    extracted: list[str] = []

    def extract(raw: str) -> bytes:
        assert raw == partial
        extracted.append(raw)
        if len(extracted) == 1:
            raise UnicodeError("offline extractor failure")
        return b"result ="

    _capture_matched(
        matched,
        out,
        budget=prior + charged,
        prior=prior,
        workers=3,
        prompt=lambda _target, _render: (system, user),
        respond=respond,
        extract=extract,
    )

    assert extracted == [partial, partial]
    summary = json.loads((out / "capture.json").read_bytes())
    assert summary["total_reserved_usd"] == str(prior + charged)
    assert summary["manifest_sha256"] == _sha((matched / "manifest.json").read_bytes())
    assert summary["reservations_sha256"] == _sha((out / "reservations.jsonl").read_bytes())
    assert len((out / "reservations.jsonl").read_bytes().splitlines()) == 5
    for model, expected in zip(_MODELS, (2, 1, 1, 1), strict=True):
        arm = out / model
        evidence = summary["arms"][model]
        assert evidence["records"] == len(ids) == 30
        assert evidence["attempted"] == expected
        archive = (arm / "responses.jsonl.gz").read_bytes()
        assert evidence["responses_sha256"] == _sha(archive)
        assert evidence["predictions_sha256"] == _sha((arm / "predictions.jsonl").read_bytes())
        attempts = [
            _CaptureRow.model_validate_json(line) for line in gzip.decompress(archive).splitlines()
        ]
        predictions = _read_rows(arm / "predictions.jsonl", _Prediction)
        assert [attempt.record_id for attempt in attempts] == ids
        assert [prediction.record_id for prediction in predictions] == ids
        assert all(
            entry.attempt is None and entry.skipped == "budget" for entry in attempts[expected:]
        )
        assert all(row.failure == "generation_failed" for row in predictions[expected:])
        attempt = attempts[0].attempt
        assert attempt is not None
        match model:
            case "gpt-6-luna":
                assert attempt.payload == b"\xff"
                assert attempt.http_status == 429
                assert predictions[0].failure == "generation_failed"
                assert attempts[1].extraction_error == "UnicodeError"
                assert predictions[1].failure == "extraction_failed"
                assert predictions[1].raw_response == partial
            case "gpt-6.1-terra":
                assert attempt.failure == "transport_error"
                assert attempt.delivery_uncertain
                assert predictions[0].failure == "generation_failed"
            case "gpt-6.2-sol":
                assert attempt.payload == refusal
                assert predictions[0].failure == "generation_failed"
            case "gpt-6.2-astra":
                assert attempt.payload == incomplete
                assert predictions[0].raw_response == partial
                assert predictions[0].program_sha256 == _sha(b"result =")
                assert predictions[0].model_revision == "served"


@pytest.mark.parametrize("damage", ["manifest", "render", "target", "prompt"])
def test_matched_capture_rejects_changed_inputs_before_scheduling(
    matched: Path, tmp_path: Path, damage: str
) -> None:
    system, user = _prompt(matched)
    match damage:
        case "manifest":
            (matched / "manifest.json").write_bytes(b"{}")
        case "render":
            next((matched / "renders").iterdir()).write_bytes(b"tampered render")
        case "target":
            next((matched / "targets").iterdir()).write_bytes(b"tampered target")
        case "prompt":
            user += "changed"
    out = tmp_path / "captured"

    def respond(*_args: str | bytes) -> _Attempt:
        pytest.fail("a changed input reached the API")

    with pytest.raises(ValueError, match=damage):
        _capture_matched(
            matched,
            out,
            budget=Decimal("10"),
            prior=Decimal("0"),
            workers=1,
            prompt=lambda _target, _render: (system, user),
            respond=respond,
            extract=lambda _: b"",
        )
    assert not out.exists()


def test_frozen_api_arms_preserve_every_admitted_call_and_prediction() -> None:
    summary = json.loads((_MATCHED / "capture.json").read_bytes())
    manifest_bytes = (_MATCHED / "manifest.json").read_bytes()
    assert _sha(manifest_bytes) == summary["manifest_sha256"]
    tasks = _Manifest.model_validate_json(manifest_bytes).tasks
    journal = (_MATCHED / "reservations.jsonl").read_bytes()
    assert _sha(journal) == summary["reservations_sha256"]
    entries = [json.loads(line) for line in journal.splitlines()]
    assert [(entry["record_id"], entry["model"]) for entry in entries] == [
        (task.record_id, model) for task in tasks for model in _MODELS
    ]
    assert all(Decimal(entry["reserved_usd"]) == _reserve_cost(entry["model"]) for entry in entries)
    total = sum(Decimal(entry["reserved_usd"]) for entry in entries)
    assert total + Decimal(summary["prior_reserved_usd"]) == Decimal(summary["total_reserved_usd"])
    assert Decimal(summary["total_reserved_usd"]) <= Decimal(summary["budget_usd"])

    for model in _MODELS:
        arm = _MATCHED / model
        pins = summary["arms"][model]
        archive = (arm / "responses.jsonl.gz").read_bytes()
        assert _sha(archive) == pins["responses_sha256"]
        prediction_path = arm / "predictions.jsonl"
        assert _sha(prediction_path.read_bytes()) == pins["predictions_sha256"]
        responses = [
            _CaptureRow.model_validate_json(line) for line in gzip.decompress(archive).splitlines()
        ]
        predictions = _read_rows(prediction_path, _Prediction)
        assert pins["attempted"] == pins["records"] == len(tasks) == 30
        for task, row, prediction in zip(tasks, responses, predictions, strict=True):
            assert row.record_id == task.record_id == prediction.record_id
            assert (row.target_sha256, row.source, row.licence) == (
                task.target_sha256,
                task.source,
                task.licence,
            )
            assert row.skipped is row.extraction_error is None
            attempt = row.attempt
            assert attempt is not None
            assert attempt.failure is None
            assert attempt.http_status == 200
            assert attempt.request.model == prediction.model == model
            assert attempt.request.render_sha256 == prediction.render_sha256 == task.render_sha256
            assert prediction.prompt_sha256 == summary["prompt_sha256"]
            assert attempt.payload is not None
            response = _Response.model_validate_json(attempt.payload)
            assert attempt.response == response
            assert response.status == "completed"
            assert prediction.model_revision == response.model
            assert prediction.raw_response == response._text
            assert prediction._outcome() == "program"
