"""Offline controls for full-input verification and Cadrille capture lifecycle."""

from __future__ import annotations

import base64
import gzip
import hashlib
import json
import os
import select
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

import cadrille
from arris_gym.census import cadrecode

_FIXTURES = Path(__file__).parent / "fixtures"
_BUNDLE = _FIXTURES / "cadrecode-references"
_C2 = _FIXTURES / "c2/cadrecode"
_TOOLS = _FIXTURES.parents[1] / "tools"
_DECODER = _FIXTURES / "cadrille/capture/decoder.py"
_PROGRAM = "# café\r\nr = None\n".encode()
_ARMS = ("cadrille", "cadrille-rl")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json(path: Path) -> Any:
    return json.loads(path.read_bytes())


def _reply(raw: bytes, *, length: bool = False) -> bytes:
    return (
        json.dumps(
            {
                "raw": base64.b64encode(raw).decode(),
                "token_count": 768 if length else 4,
                "finish_reason": "length" if length else "stop",
            }
        ).encode()
        + b"\n"
    )


class _Capture:
    def __init__(self, path: Path) -> None:
        self.frozen = path / "frozen"
        self.assets = path / "assets"
        self.bundle = path / "bundle"
        self.tool_path = path / "bin"
        for directory in (self.assets, self.bundle, self.tool_path):
            directory.mkdir()
        fake = self.tool_path / "uv"
        fake.write_bytes(f"#!{sys.executable}\n".encode() + _DECODER.read_bytes())
        fake.chmod(0o755)
        manifest = _json(_BUNDLE / "manifest.json")
        manifest["rows"] = [row for row in manifest["rows"] if row["stem"] in ("0", "2")]
        manifest["corpus_programs"] = 2
        for row in manifest["rows"]:
            for artifact in (
                row["mesh"]["payload"],
                row["cloud"]["payload"]["artifact"],
                row["export"]["payload"] or row["quarantine"],
            ):
                if artifact is None:
                    continue
                relative = artifact["path"]
                target = self.bundle / relative
                target.parent.mkdir(exist_ok=True)
                shutil.copyfile(_BUNDLE / relative, target)
        (self.bundle / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        self.configure({})

    def configure(self, replies: dict[str, dict[str, str | bool]]) -> None:
        (self.assets / "replies.json").write_text(json.dumps(replies), encoding="utf-8")

    def command(self, *stems: str, full: bool = False) -> list[str]:
        if full:
            invocation = [str(_TOOLS / "cadrille.py")]
        else:
            # Verify C2 as usual, then use the two-stem reference fixture.
            invocation = [
                "-c",
                "import cadrille; "
                "read_c2 = cadrille.references.read_c2; "
                "cadrille.references.read_c2 = lambda p: "
                "{k:v for k,v in read_c2(p).items() if k in ('0','2')}; "
                "raise SystemExit(cadrille._main())",
            ]
        return [
            sys.executable,
            *invocation,
            "capture",
            "--bundle",
            str(_BUNDLE if full else self.bundle),
            "--c2",
            str(_C2),
            "--frozen",
            str(self.frozen),
            "--assets",
            str(self.assets),
            *(argument for stem in stems for argument in ("--stem", stem)),
        ]

    def environment(self) -> dict[str, str]:
        return {
            **os.environ,
            "PATH": f"{self.tool_path}{os.pathsep}{os.environ['PATH']}",
            "PYTHONPATH": str(_TOOLS),
            "CADRILLE_TEST_FROZEN": str(self.frozen),
        }

    def run(self, *stems: str, full: bool = False) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            self.command(*stems, full=full),
            env=self.environment(),
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )

    def row(self, checkpoint: str, stem: str) -> Path:
        return self.frozen / "predictions" / checkpoint / f"{stem}.json"

    def log(self) -> list[dict[str, Any]]:
        path = self.assets / "requests.jsonl"
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_bytes().splitlines() if line.endswith(b"}")]


def test_capture_stem_zero_pairs_the_frozen_cloud_and_binds_the_decoder(tmp_path: Path) -> None:
    capture = _Capture(tmp_path)
    result = capture.run("0", full=True)
    assert result.returncode == 0, result.stderr
    cloud_data = (capture.frozen / "clouds/manifest.json").read_bytes()
    clouds = json.loads(cloud_data)
    assert clouds["corpus_programs"] == len(clouds["rows"]) == 968
    assert clouds["recipe"]["id"] == "cadrille-area-farthest-pcg64-v1"
    assert clouds["reference_manifest_sha256"] == _sha((_BUNDLE / "manifest.json").read_bytes())
    pins = _json(capture.frozen / "predictions/manifest.json")
    assert pins["cloud_manifest_sha256"] == _sha(cloud_data)
    assert pins["decoder_sha256"] == {
        name: _sha((_TOOLS / "cadrille_inference" / name).read_bytes())
        for name in ("settings.json", "worker.py", "uv.lock")
    }
    events = [entry for entry in capture.log() if entry["action"] == "dispatch"]
    assert [(entry["checkpoint"], entry["stem"]) for entry in events] == [
        ("cadrille", "0"),
        ("cadrille-rl", "0"),
    ]
    assert len({entry["cloud"] for entry in events}) == 1
    sample = clouds["rows"][0]["sample"]
    assert sample["artifact"]["sha256"] == events[0]["cloud"]
    assert sample["seed"] == int.from_bytes(
        __import__("hashlib")
        .sha256(f"cadrille-area-farthest-pcg64-v1:{cadrecode.REVISION}/0".encode())
        .digest()[:8],
        "big",
    )
    payload = gzip.decompress((capture.frozen / "clouds" / sample["artifact"]["path"]).read_bytes())
    assert len(payload) == 3072
    assert _sha(payload) == events[0]["cloud"]
    for checkpoint in _ARMS:
        row = _json(capture.row(checkpoint, "0"))
        assert row["checkpoint"] == checkpoint
        assert row["licence"] == "CC-BY-NC-4.0"
        assert row["status"] == "ok"
        assert row["attempts"] == 1
        assert row["cloud_sha256"] == events[0]["cloud"]
        assert base64.b64decode(row["raw"]) == _PROGRAM
        assert base64.b64decode(row["program"]) == _PROGRAM
        assert row["program_sha256"] == _sha(_PROGRAM)


@pytest.mark.parametrize("kind", ["step", "mesh", "original cloud", "frozen cloud", "prediction"])
def test_corrupt_unselected_evidence_refuses_dispatch(tmp_path: Path, kind: str) -> None:
    capture = _Capture(tmp_path)
    if kind in ("step", "mesh", "original cloud"):
        manifest = _json(capture.bundle / "manifest.json")
        row = manifest["rows"][1]
        artifact = {
            "step": row["export"]["payload"] or row["quarantine"],
            "mesh": row["mesh"]["payload"],
            "original cloud": row["cloud"]["payload"]["artifact"],
        }[kind]
        (capture.bundle / artifact["path"]).write_bytes(gzip.compress(b"altered"))
    else:
        original = capture.run("2")
        assert original.returncode == 0, original.stderr
        if kind == "frozen cloud":
            manifest = _json(capture.frozen / "clouds/manifest.json")
            artifact = manifest["rows"][1]["sample"]["artifact"]
            (capture.frozen / "clouds" / artifact["path"]).write_bytes(gzip.compress(b"altered"))
        else:
            path = capture.row("cadrille", "2")
            row = _json(path)
            row["checkpoint"] = "cadrille-rl"
            path.write_text(json.dumps(row, separators=(",", ":"), ensure_ascii=False) + "\n")
    logged = capture.log()
    result = capture.run("0")
    assert result.returncode == 1, result.stderr
    assert "2:" in result.stderr
    assert capture.log() == logged


def test_completion_failures_resume_without_dispatch_and_recover_worker_death(
    tmp_path: Path,
) -> None:
    capture = _Capture(tmp_path)
    capture.configure(
        {
            "cadrille/0": {"exit": True},
            "cadrille/2": {"text": "# apparently complete", "finish_reason": "length"},
            "cadrille-rl/0": {"text": ""},
            "cadrille-rl/2": {"error": "RuntimeError: synthetic decoder error"},
        }
    )
    result = capture.run()
    assert result.returncode == 0, result.stderr
    files = [capture.row(checkpoint, stem) for checkpoint in _ARMS for stem in ("0", "2")]
    content = [path.read_bytes() for path in files]
    rows = [json.loads(data) for data in content]
    assert [row["status"] for row in rows] == [
        "decoder_error",
        "truncated",
        "empty",
        "decoder_error",
    ]
    assert [row["attempts"] for row in rows] == [1, 1, 1, 1]
    assert all(row["program"] is None for row in rows)
    assert base64.b64decode(rows[1]["raw"]) == b"# apparently complete"
    assert rows[1]["token_count"] == 768
    assert base64.b64decode(rows[2]["raw"]) == b""
    assert rows[3]["message"] == "RuntimeError: synthetic decoder error"
    log = capture.log()
    assert [row["checkpoint"] for row in log if row["action"] == "start"] == [
        "cadrille",
        "cadrille",
        "cadrille-rl",
    ]
    result = capture.run()
    assert result.returncode == 0, result.stderr
    assert [path.read_bytes() for path in files] == content
    assert capture.log() == log


@pytest.mark.parametrize("signum", [signal.SIGINT, signal.SIGTERM])
def test_interrupt_cleans_up_descendants_and_keeps_reservation(
    tmp_path: Path, signum: signal.Signals
) -> None:
    capture = _Capture(tmp_path)
    capture.configure({"cadrille/0": {"hold": True}})
    with subprocess.Popen(
        capture.command("0"),
        env=capture.environment(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as process:
        try:
            deadline = time.monotonic() + 15
            events = []
            while time.monotonic() < deadline and process.poll() is None:
                events = [row for row in capture.log() if row["action"] == "dispatch"]
                if events:
                    break
                time.sleep(0.02)
            assert len(events) == 1
            event = events[0]
            reserved = _json(capture.row("cadrille", "0"))
            assert reserved["status"] == "reserved"
            assert reserved["attempts"] == 1
            descriptors = [os.pidfd_open(event[name]) for name in ("parent", "child")]
            try:
                poll = select.poll()
                for fd in descriptors:
                    poll.register(fd, select.POLLIN)
                assert poll.poll(0) == []
                process.send_signal(signum)
                _, stderr = process.communicate(timeout=10)
                assert process.returncode == 128 + signum, stderr
                for fd in descriptors:
                    exited = select.poll()
                    exited.register(fd, select.POLLIN)
                    assert exited.poll(3000)
            finally:
                for fd in descriptors:
                    os.close(fd)
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
    resumed = capture.run("0")
    assert resumed.returncode == 0, resumed.stderr
    assert _json(capture.row("cadrille", "0"))["status"] == "interrupted"
    assert _json(capture.row("cadrille", "0"))["attempts"] == 1
    dispatches = [row for row in capture.log() if row["action"] == "dispatch"]
    assert [row["checkpoint"] for row in dispatches] == list(_ARMS)
    assert dispatches[0]["cloud"] == dispatches[1]["cloud"]


@given(st.binary())
def test_arbitrary_decoder_lines_are_recorded_without_raising(line: bytes) -> None:
    row = cadrille._decode_reply("cadrille", cadrille._Cloud(stem="0"), line, 768)
    assert row.attempts == 1
    assert row.reply == line
    assert cadrille._Prediction.model_validate_json(cadrille._canonical(row)) == row


@given(st.text(), st.booleans())
def test_utf8_replies_are_preserved_exactly_as_data(text: str, length: bool) -> None:
    raw = text.encode("utf-8")
    row = cadrille._decode_reply(
        "cadrille-rl", cadrille._Cloud(stem="0"), _reply(raw, length=length), 768
    )
    assert row.raw == raw
    assert row.raw_sha256 == _sha(raw)
    if length:
        assert row.status == "truncated"
        assert row.program is None
    elif text.strip():
        assert row.status == "ok"
        assert row.program == raw
        assert row.program_sha256 == _sha(raw)
    else:
        assert row.status == "empty"
        assert row.program is None


@pytest.mark.parametrize(
    "line",
    [
        b'{"error":"\\ud800"}\n',
        b'{"error":"one","error":"two"}\n',
        b'{"raw":"%%","token_count":4,"finish_reason":"stop"}\n',
        b'{"raw":"eA==","token_count":4,"finish_reason":"length"}\n',
        b'{"raw":"eA==","token_count":4,"finish_reason":"stop"}',
        _reply(b"\xff"),
    ],
)
def test_malformed_replies_have_no_eligible_program(line: bytes) -> None:
    row = cadrille._decode_reply("cadrille", cadrille._Cloud(stem="0"), line, 768)
    assert row.status == "invalid_response"
    assert row.program is None
    assert row.reply == line
