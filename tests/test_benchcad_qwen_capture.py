"""Offline checks for the pinned Qwen worker protocol and capture files."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import shutil
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from pathlib import Path
from types import SimpleNamespace
from typing import NoReturn

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from numpy.typing import NDArray

from benchcad import _qwen, vision2code
from benchcad._bundle import _Prediction, _read_rows
from benchcad._qwen import _Generation
from benchcad._qwen_capture import _capture_qwen, _QwenCapture, _QwenTelemetry, _Worker
from benchcad._qwen_inputs import _prepare_qwen, _qwen_prompt, _QwenArm


@pytest.fixture(scope="module")
def probe(tmp_path_factory: pytest.TempPathFactory) -> Path:
    bundle = tmp_path_factory.mktemp("qwen-inputs") / "probe"
    _prepare_qwen(bundle, cohort="probe")
    return bundle


def test_worker_counts_only_generated_token_ids_before_decoding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cap = 2048
    eos = [42, 43]
    suffixes = [[13, 43], [13] * (cap - 1) + [42], [13] * cap, [13], [], [42]]
    remaining = iter(suffixes)
    decoding = iter(suffixes)

    class Inputs(dict[str, str]):
        input_ids = np.array([[42, 43]])  # EOS IDs in the input prefix never count.

        def to(self, device: str) -> Inputs:
            assert device == "cuda"
            return self

    def generate(*, do_sample: bool, max_new_tokens: int) -> NDArray[np.int64]:
        assert (do_sample, max_new_tokens) == (False, cap)
        if (suffix := next(remaining, None)) is None:
            raise RuntimeError("generation failed before returning token IDs")
        return np.array([Inputs.input_ids[0].tolist() + suffix], dtype=np.int64)

    def decode(tokens: list[int], *, skip_special_tokens: bool) -> str:
        assert skip_special_tokens
        assert tokens == next(decoding)
        if tokens == [42]:
            raise RuntimeError("decoding failed after returning token IDs")
        return "decoded"

    model = SimpleNamespace(generation_config=SimpleNamespace(eos_token_id=eos), generate=generate)
    model.to = lambda device: model
    model.eval = lambda: model
    processor = SimpleNamespace(apply_chat_template=lambda *args, **kwargs: Inputs(), decode=decode)
    transformers = SimpleNamespace(
        AutoProcessor=SimpleNamespace(from_pretrained=lambda *args, **kwargs: processor),
        Qwen3VLForConditionalGeneration=SimpleNamespace(
            from_pretrained=lambda *args, **kwargs: model
        ),
    )
    image = SimpleNamespace(
        open=lambda data: nullcontext(SimpleNamespace(convert=lambda mode: None))
    )
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(inference_mode=nullcontext))
    monkeypatch.setitem(sys.modules, "PIL", SimpleNamespace(Image=image))
    monkeypatch.setitem(sys.modules, "transformers", transformers)
    request = json.dumps({"system": "system", "user": "user", "render": "UE5H"}) + "\n"
    output = io.StringIO()
    monkeypatch.setattr(sys, "stdin", io.StringIO(request * (len(suffixes) + 1)))
    monkeypatch.setattr(sys, "__stdout__", output)

    _qwen._run()

    assert [_Generation(**json.loads(line)) for line in output.getvalue().splitlines()] == [
        _Generation("decoded", 2, "eos"),
        _Generation("decoded", cap, "eos"),
        _Generation("decoded", cap, "token_cap"),
        _Generation("decoded", 1, "unexpected"),
        _Generation("decoded", 0, "unexpected"),
        _Generation(None, 1, "eos"),
        _Generation(None, None, None),
    ]


def _cli(monkeypatch: pytest.MonkeyPatch, bundle: Path, out: Path, arm: _QwenArm) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "vision2code.py",
            "capture-qwen",
            "--upstream",
            "recording-checkout",
            "--bundle",
            str(bundle),
            "--model-python",
            sys.executable,
            "--arm",
            arm,
            "--out",
            str(out),
        ],
    )
    vision2code._main()


@pytest.mark.parametrize("arm", ["default", "compact"])
def test_capture_cli_sends_only_frozen_text_and_png_and_keeps_every_outcome(
    probe: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, arm: _QwenArm
) -> None:
    request_log = tmp_path / "requests.jsonl"
    worker = tmp_path / "worker.py"
    worker.write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        "with Path(sys.argv[0]).with_name('requests.jsonl').open('x') as log:\n"
        "    for index, line in enumerate(sys.stdin):\n"
        "        log.write(line)\n"
        "        log.flush()\n"
        "        raw = {0: 'response\\r\\n😀', 1: 'extraction fails', 2: None}.get(index, '')\n"
        "        stops = {0: (2048, 'eos'), 1: (2048, 'token_cap')}\n"
        "        count, reason = stops.get(index, (None, None))\n"
        "        row = dict(raw_response=raw, generated_tokens=count, stop_reason=reason)\n"
        "        print(json.dumps(row), flush=True)\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(_qwen, "__file__", str(worker))
    extracted = []

    def extract(raw: str) -> bytes:
        extracted.append(raw)
        if raw == "extraction fails":
            raise RuntimeError("recording extraction failed")
        return "# e\N{COMBINING ACUTE ACCENT}\r\nresult = ①\n".encode("utf-8") if raw else b""

    @contextmanager
    def upstream(checkout: Path) -> Iterator[SimpleNamespace]:
        assert checkout == Path("recording-checkout")
        yield SimpleNamespace(extract=extract)

    monkeypatch.setattr(vision2code, "open_upstream", upstream)
    out = tmp_path / arm
    _cli(monkeypatch, probe, out, arm)

    manifest = (probe / "manifest.json").read_bytes()
    ids = [task["record_id"] for task in json.loads(manifest)["tasks"]]
    system, user = _qwen_prompt(arm)
    assert [json.loads(line) for line in request_log.read_bytes().splitlines()] == [
        {
            "system": system,
            "user": user,
            "render": base64.b64encode(
                (probe / "renders" / f"{record_id}.png").read_bytes()
            ).decode("ascii"),
        }
        for record_id in ids
    ]
    assert (out / "manifest.json").read_bytes() == manifest
    predictions = _read_rows(out / "predictions.jsonl", _Prediction)
    telemetry = _read_rows(out / "telemetry.jsonl", _QwenTelemetry)
    summary = _QwenCapture.model_validate_json((out / "capture.json").read_bytes())
    assert [row.record_id for row in predictions] == [row.record_id for row in telemetry] == ids
    assert extracted == ["response\r\n😀", "extraction fails", *([""] * 27)]
    assert [row._outcome() for row in predictions] == [
        "program",
        "extraction_failed",
        "generation_failed",
        *(["blank"] * 27),
    ]
    assert [(row.generated_tokens, row.stop_reason) for row in telemetry] == [
        (2048, "eos"),
        (2048, "token_cap"),
        *([(None, None)] * 28),
    ]
    assert predictions[1].raw_response == "extraction fails"
    assert (summary.arm, summary.cohort, summary.attempted, summary.complete) == (
        arm,
        "probe",
        30,
        True,
    )
    assert {row.prompt_sha256 for row in predictions} == {summary.prompt_sha256}
    assert summary.manifest_sha256 == hashlib.sha256(manifest).hexdigest()
    assert (
        summary.predictions_sha256
        == hashlib.sha256((out / "predictions.jsonl").read_bytes()).hexdigest()
    )
    assert (
        summary.telemetry_sha256
        == hashlib.sha256((out / "telemetry.jsonl").read_bytes()).hexdigest()
    )


def test_worker_exit_keeps_incomplete_attempts_and_refuses_in_place_retry(
    probe: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    worker = tmp_path / "exit.py"
    worker.write_text(
        "import json, sys\n"
        "sys.stdin.readline()\n"
        "row = dict(raw_response='first', generated_tokens=1, stop_reason='eos')\n"
        "print(json.dumps(row), flush=True)\n"
        "sys.stdin.readline()\n"
        "sys.exit(17)\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(_qwen, "__file__", str(worker))
    entries = 0

    @contextmanager
    def upstream(checkout: Path) -> Iterator[SimpleNamespace]:
        nonlocal entries
        entries += 1
        yield SimpleNamespace(extract=lambda raw: raw.encode("utf-8"))

    monkeypatch.setattr(vision2code, "open_upstream", upstream)
    out = tmp_path / "incomplete"
    with pytest.raises(SystemExit) as aborted:
        _cli(monkeypatch, probe, out, "default")
    assert aborted.value.code == 2
    assert "generation worker exited with status 17" in capsys.readouterr().err

    predictions = _read_rows(out / "predictions.jsonl", _Prediction)
    telemetry = _read_rows(out / "telemetry.jsonl", _QwenTelemetry)
    summary = _QwenCapture.model_validate_json((out / "capture.json").read_bytes())
    ids = [row["record_id"] for row in json.loads((probe / "manifest.json").read_bytes())["tasks"]]
    assert [row.record_id for row in predictions] == [row.record_id for row in telemetry] == ids[:2]
    assert [row._outcome() for row in predictions] == ["program", "generation_failed"]
    assert [row.stop_reason for row in telemetry] == ["eos", None]
    assert (summary.complete, summary.attempted) == (False, 2)
    before = {path.name: path.read_bytes() for path in out.iterdir()}
    with pytest.raises(SystemExit):
        _cli(monkeypatch, probe, out, "default")
    assert entries == 1
    assert {path.name: path.read_bytes() for path in out.iterdir()} == before


@contextmanager
def _unexpected_worker() -> Iterator[_Worker]:
    def reject(*args: object) -> NoReturn:
        pytest.fail("unvalidated capture dispatched a worker")

    reject()
    yield reject, reject


@pytest.mark.parametrize("asset", ["targets", "renders", "manifest.json"])
def test_capture_checks_every_frozen_input_before_worker_dispatch(
    probe: Path, tmp_path: Path, asset: str
) -> None:
    bundle = tmp_path / "altered"
    shutil.copytree(probe, bundle)
    path = bundle / asset
    if path.is_dir():
        path = sorted(path.iterdir())[-1]
    path.write_bytes(path.read_bytes() + b"altered")
    out = tmp_path / "capture"

    with pytest.raises(ValueError, match=r"hash differs|differs from the canonical"):
        _capture_qwen(bundle, out, arm="compact", worker=_unexpected_worker())
    assert not out.exists()


def test_confirmation_requires_passing_probe_evidence_before_dispatch(tmp_path: Path) -> None:
    bundle = tmp_path / "confirmation"
    _prepare_qwen(bundle, cohort="confirmation")
    out = tmp_path / "capture"
    with pytest.raises(ValueError, match="confirmation requires"):
        _capture_qwen(bundle, out, arm="compact", worker=_unexpected_worker())
    assert not out.exists()


@settings(deadline=None)
@given(raw=st.text(), program=st.text())
def test_capture_hands_off_exact_utf8(probe: Path, raw: str, program: str) -> None:
    program_bytes = program.encode("utf-8")
    raw_bytes = raw.encode("utf-8")

    def generate(system: str, user: str, render: bytes) -> _Generation:
        return _Generation(raw, None, None)

    def extract(received: str) -> bytes:
        assert received.encode("utf-8") == raw_bytes
        return program_bytes

    with tempfile.TemporaryDirectory() as temporary:
        out = Path(temporary) / "capture"
        _capture_qwen(probe, out, arm="default", worker=nullcontext((generate, extract)))
        rows = _read_rows(out / "predictions.jsonl", _Prediction)
    assert len(rows) == 30
    for row in rows:
        assert row.raw_response is not None
        assert row.raw_response.encode("utf-8") == raw_bytes
        assert row.program is not None
        assert row.program.encode("utf-8") == program_bytes
        assert row.program_sha256 == hashlib.sha256(program_bytes).hexdigest()
        assert row.raw_response_sha256 == hashlib.sha256(raw_bytes).hexdigest()
