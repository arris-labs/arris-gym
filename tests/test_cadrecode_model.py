"""Offline controls for capture identity, extraction, and one attempt per frozen cloud."""

from __future__ import annotations

import base64
import gzip
import hashlib
import json
import shutil
from contextlib import nullcontext
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

import cadrecode_model as model

FIXTURES = Path(__file__).parent / "fixtures"
BUNDLE = FIXTURES / "cadrecode-references"
C2 = FIXTURES / "c2" / "cadrecode"
PREFIX = "<|im_end|>" * 256 + "<|im_start|>"
END = "<|endoftext|>"
PROGRAM = "\n# pièce\r\nimport cadquery as cq\nr = cq.Workplane('XY').box(2, 3, 5)\n"
IDENTITY = model._Input(stem="0")
SETTINGS = model._pins(BUNDLE).settings


def _raw(program: str) -> bytes:
    return (PREFIX + program + END).encode("utf-8")


def _unexpected(_cloud: bytes) -> bytes:
    pytest.fail("a frozen or unselected input reached the decoder")


def _rows(out: Path) -> tuple[model.Prediction, ...]:
    return model.PredictionManifest.model_validate_json((out / "manifest.json").read_bytes()).rows


def _digest(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _bundle_manifest() -> dict[str, Any]:
    data: dict[str, Any] = json.loads((BUNDLE / "manifest.json").read_bytes())
    return data


def _fixture_cloud(stem: str) -> bytes:
    row = next(item for item in _bundle_manifest()["rows"] if item["stem"] == stem)
    return gzip.decompress((BUNDLE / row["cloud"]["payload"]["artifact"]["path"]).read_bytes())


def test_repeated_stems_resume_in_canonical_order_with_full_inputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []

    def decode(cloud: bytes) -> bytes:
        calls.append(cloud)
        assert _rows(tmp_path)[-1].status == "reserved"
        return _raw(PROGRAM)

    monkeypatch.setattr(model, "_local_decoder", lambda _assets: nullcontext(decode))
    argv = ["capture", "--bundle", str(BUNDLE), "--c2", str(C2), "--out", str(tmp_path)]
    assert model.main([*argv, "--stem", "2", "--stem", "0"]) == 0
    assert calls == [_fixture_cloud("0"), _fixture_cloud("2")]
    data = (tmp_path / "manifest.json").read_bytes()
    manifest = model.PredictionManifest.model_validate_json(data)
    assert manifest.corpus_programs == 968
    assert [row.input.stem for row in manifest.rows] == ["0", "2"]
    for row, cloud in zip(manifest.rows, calls, strict=True):
        assert row.attempts == 1
        assert row.status == "ok"
        assert row.input.cloud_sha256 == _digest(cloud)
        assert row.input.transform is not None
        assert row.input.licence == "CC-BY-NC-4.0"
        assert row.raw == _raw(PROGRAM)
        assert row.raw_sha256 == _digest(_raw(PROGRAM))
        assert row.program == PROGRAM.encode()
        assert row.program_sha256 == _digest(PROGRAM.encode())
    assert model.main([*argv, "--stem", "0", "--stem", "2"]) == 0
    assert (tmp_path / "manifest.json").read_bytes() == data
    assert len(calls) == 2
    assert model.main([*argv, "--stem", "2", "--stem", "2"]) == 1


@pytest.mark.parametrize("corruption", ["cloud bytes", "cloud transform", "missing row"])
def test_unselected_inputs_are_checked_before_decoding(tmp_path: Path, corruption: str) -> None:
    bundle = tmp_path / "bundle"
    shutil.copytree(BUNDLE, bundle)
    data = _bundle_manifest()
    index = next(i for i, row in enumerate(data["rows"]) if row["stem"] == "900")
    cloud = data["rows"][index]["cloud"]["payload"]
    if corruption == "cloud bytes":
        path = bundle / cloud["artifact"]["path"]
        path.write_bytes(gzip.compress(b"perturbed"))
        message = "clouds payload differs from its full hash"
    else:
        path = bundle / "manifest.json"
        if corruption == "cloud transform":
            cloud["transform"]["cloud_units_per_mm"] *= 2
            message = "cloud capture, seed or transform differs from its mesh"
        else:
            data["rows"].pop(index)
            message = "capture manifest: 1 missing"
        path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        model.capture(bundle, C2, tmp_path / "out", decoder=nullcontext(_unexpected), stems=("0",))


@pytest.mark.parametrize("corruption", ["settings", "program"])
def test_resume_verifies_settings_and_raw_extraction(tmp_path: Path, corruption: str) -> None:
    manifest = model.capture(
        BUNDLE, C2, tmp_path, decoder=nullcontext(lambda _: _raw(PROGRAM)), stems=("0",)
    )
    data = manifest.model_dump(mode="json")
    if corruption == "settings":
        data["pins"]["settings"]["seed"] += 1
        failure = "differs from the reference or inference pins"
    else:
        substituted = b"r = None"
        data["rows"][0]["program"] = base64.b64encode(substituted).decode("ascii")
        data["rows"][0]["program_sha256"] = _digest(substituted)
        failure = "prediction outcome differs from its stored bytes"
    (tmp_path / "manifest.json").write_text(
        json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n"
    )
    with pytest.raises(ValueError, match=failure):
        model.capture(BUNDLE, C2, tmp_path, decoder=nullcontext(_unexpected), stems=("2",))


def test_interrupted_attempt_is_terminal_on_resume(tmp_path: Path) -> None:
    def interrupted(_cloud: bytes) -> bytes:
        (row,) = _rows(tmp_path)
        assert row.attempts == 1
        assert row.status == "reserved"
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        model.capture(BUNDLE, C2, tmp_path, decoder=nullcontext(interrupted), stems=("0",))
    manifest = model.capture(BUNDLE, C2, tmp_path, decoder=nullcontext(_unexpected), stems=("0",))
    (row,) = manifest.rows
    assert row.attempts == 1
    assert row.status == "interrupted"
    assert row.raw is None
    assert row.program is None
    assert _rows(tmp_path) == manifest.rows


def test_decoder_failure_does_not_prevent_later_attempts(tmp_path: Path) -> None:
    replies = iter([_raw(PROGRAM)])
    first = _fixture_cloud("0")

    def decode(cloud: bytes) -> bytes:
        if cloud == first:
            raise model._DecodeFailure("RuntimeError: decoder error")
        return next(replies)

    manifest = model.capture(BUNDLE, C2, tmp_path, decoder=nullcontext(decode), stems=("0", "2"))
    assert [(row.status, row.attempts) for row in manifest.rows] == [
        ("decoder_error", 1),
        ("ok", 1),
    ]
    assert manifest.rows[0].message == "RuntimeError: decoder error"
    assert manifest.rows[0].raw is None


@pytest.mark.parametrize(
    ("raw", "status"),
    [
        (b"", "empty"),
        (_raw(" \r\n"), "empty"),
        ((PREFIX + "r = cq.Wor").encode(), "truncated"),
        (b"\xff", "invalid_response"),
        (b"r = None", "invalid_response"),
        (_raw(PROGRAM) + b"trailing text", "invalid_response"),
    ],
)
def test_incomplete_responses_preserve_raw_bytes(raw: bytes, status: str) -> None:
    row = model._raw_prediction(raw, IDENTITY, SETTINGS)
    assert row.status == status
    assert row.raw == raw
    assert row.raw_sha256 == _digest(raw)
    assert row.program is None
    assert row.program_sha256 is None


@given(st.text())
def test_arbitrary_text_round_trips_without_parsing_as_code(text: str) -> None:
    raw = _raw(text)
    row = model._raw_prediction(raw, IDENTITY, SETTINGS)
    assert model.Prediction.model_validate_json(row.model_dump_json()) == row
    assert row.raw == raw
    assert row.raw_sha256 == _digest(raw)
    if END in text:
        assert row.status == "invalid_response"
    elif not text.strip():
        assert row.status == "empty"
    else:
        assert row.status == "ok"
        assert row.program == text.encode("utf-8")
        assert row.program_sha256 == _digest(text.encode("utf-8"))
