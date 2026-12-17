"""Mesh evidence and interruption through Cadrille's frozen prediction inputs."""

from __future__ import annotations

import gzip
import json
import os
import select
import signal
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import cadrecode_model as model
import cadrecode_references as references
import cadrille
import oracle_run
from _cadrecode_capture import prediction_mesh_spec
from arris_gym.fidelity import OracleStatus
from arris_gym.sandbox._isolate import Ending, EndKind
from arris_gym.sandbox._zygote import Outcome, Zygote
from test_cadrille_capture import _ARMS, _C2, _FIXTURES, _Capture, _json, _reply, _sha

_MOCK_ORACLE = _FIXTURES / "cadrille/mesh/interrupt.py"
_BOX = (_FIXTURES / "cadrille/frames/displaced-box/program.py").read_text(encoding="utf-8")
_DIED = "# synthetic worker death"


class _Mesh(_Capture):
    @property
    def directory(self) -> Path:
        return self.frozen / "meshes"

    def mesh_command(self, *stems: str, mock: bool = False) -> list[str]:
        cmd = self.command(*stems)
        invocation = cmd[2]
        if mock:
            invocation = f"import runpy; runpy.run_path({str(_MOCK_ORACLE)!r}); " + invocation
        start = cmd.index("capture")
        assets = cmd.index("--assets", start)
        return [*cmd[:2], invocation, "mesh", *cmd[start + 1 : assets], *cmd[assets + 2 :]]

    def mesh(self, *stems: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            self.mesh_command(*stems),
            env=self.environment(),
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

    def verified(
        self, *, complete: bool
    ) -> tuple[cadrille._MeshManifest, dict[cadrille._Key, cadrille._MeshRow]]:
        inputs, pins, predictions = cadrille._verified_predictions(
            self.bundle, _C2, self.frozen, complete=complete
        )
        return cadrille._read_meshes(self.directory, inputs, pins, predictions, complete=complete)


@pytest.fixture
def capture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> _Mesh:
    filtered_read = references.read_c2
    monkeypatch.setattr(
        references,
        "read_c2",
        lambda path: {stem: ref for stem, ref in filtered_read(path).items() if stem in ("0", "2")},
    )
    return _Mesh(tmp_path)


def _capture(capture: _Mesh, *stems: str) -> None:
    result = capture.run(*stems)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("kind", ["reference", "cloud", "swapped", "missing"])
def test_mesh_checks_prediction_inputs_before_running_any_program(
    capture: _Mesh, kind: str
) -> None:
    _capture(capture)
    if kind == "reference":
        manifest = _json(capture.bundle / "manifest.json")
        artifact = manifest["rows"][1]["mesh"]["payload"]
        (capture.bundle / artifact["path"]).write_bytes(gzip.compress(b"altered"))
    elif kind == "cloud":
        manifest = _json(capture.frozen / "clouds/manifest.json")
        artifact = manifest["rows"][1]["sample"]["artifact"]
        (capture.frozen / "clouds" / artifact["path"]).write_bytes(gzip.compress(b"altered"))
    elif kind == "swapped":
        sft, rl = (capture.row(checkpoint, "2") for checkpoint in _ARMS)
        sft_data, rl_data = sft.read_bytes(), rl.read_bytes()
        sft.write_bytes(rl_data)
        rl.write_bytes(sft_data)
    else:
        capture.row("cadrille-rl", "0").unlink()
    result = capture.mesh("0")
    assert result.returncode == 1, result.stderr
    assert ("cadrille-rl/0" if kind == "missing" else "2:") in result.stderr
    assert not capture.directory.exists()


def test_capture_failure_records_require_no_oracle(
    capture: _Mesh, monkeypatch: pytest.MonkeyPatch
) -> None:
    capture.configure(
        {f"{checkpoint}/{stem}": {"text": ""} for checkpoint in _ARMS for stem in ("0", "2")}
    )
    _capture(capture)

    def unexpected() -> None:
        pytest.fail("the oracle started without a program")

    monkeypatch.setattr(cadrille, "prediction_mesh_spec", unexpected)
    manifest = cadrille._capture_meshes(
        capture.bundle,
        _C2,
        capture.frozen,
        (),
        oracle_run.DEFAULT_TIMEOUT,
        cadrille._Interrupts(),
    )
    assert len(manifest.rows) == 4
    assert all(
        row.mesh.capture_status == "empty" and row.mesh.oracle is None for row in manifest.rows
    )
    assert capture.verified(complete=True)[0] == manifest


@pytest.mark.oracle
def test_mesh_command_binds_checked_meshes_and_rejects_swapped_outcomes(capture: _Mesh) -> None:
    capture.configure(
        {
            "cadrille/0": {"text": _BOX},
            "cadrille-rl/0": {"text": "r = ("},
        }
    )
    _capture(capture)
    result = capture.mesh("0")
    assert result.returncode == 0, result.stderr
    manifest, rows = capture.verified(complete=False)
    with pytest.raises(ValueError, match="mesh evidence is incomplete"):
        capture.verified(complete=True)
    checked = rows["cadrille", "0"]
    syntax = rows["cadrille-rl", "0"]
    assert checked.prediction_sha256 == _sha(capture.row("cadrille", "0").read_bytes())
    assert checked.mesh.program_sha256 == _sha(_BOX.encode())
    assert checked.mesh.oracle is not None
    assert checked.mesh.oracle.status is OracleStatus.OK
    assert checked.mesh.oracle.mesh.payload is not None
    assert syntax.mesh.program_sha256 == _sha(b"r = (")
    assert syntax.mesh.oracle is not None
    assert syntax.mesh.oracle.status is OracleStatus.SYNTAX
    assert syntax.mesh.oracle.mesh.payload is None
    assert manifest.prediction_manifest_sha256 == _sha(
        (capture.frozen / "predictions/manifest.json").read_bytes()
    )
    assert manifest.recipe.id == "cadrille-shared-frame-mesh-v1"
    path = capture.directory / "manifest.json"
    original = path.read_bytes()
    result = capture.mesh("0")
    assert result.returncode == 0, result.stderr
    assert path.read_bytes() == original
    swapped = manifest.model_copy(
        update={
            "rows": (
                syntax.model_copy(update={"checkpoint": "cadrille"}),
                checked.model_copy(update={"checkpoint": "cadrille-rl"}),
            )
        }
    )
    path.write_bytes(cadrille._canonical(swapped))
    with pytest.raises(ValueError, match="oracle program differs from the frozen prediction"):
        capture.verified(complete=False)
    path.write_bytes(original)
    payload = capture.directory / "cadrille" / checked.mesh.oracle.mesh.payload.path
    payload.write_bytes(gzip.compress(b"altered"))
    result = capture.mesh("2")
    assert result.returncode == 1, result.stderr
    assert "0: meshes payload differs from its full hash" in result.stderr
    assert path.read_bytes() == original


@pytest.mark.oracle
def test_dead_worker_costs_one_record_and_later_programs_succeed(
    capture: _Mesh, monkeypatch: pytest.MonkeyPatch
) -> None:
    capture.configure({"cadrille/0": {"text": _DIED}, "cadrille/2": {"text": _BOX}})
    _capture(capture)
    original = oracle_run.OracleZygote.run

    def run(oracle: oracle_run.OracleZygote, program: str, *, timeout: float) -> Outcome:
        if program == _DIED:
            return Outcome(Ending(EndKind.SIGNALLED, signal.SIGTERM, True), b"", overflow=False)
        return original(oracle, program, timeout=timeout)

    monkeypatch.setattr(oracle_run.OracleZygote, "run", run)
    cadrille._capture_meshes(
        capture.bundle,
        _C2,
        capture.frozen,
        (),
        oracle_run.DEFAULT_TIMEOUT,
        cadrille._Interrupts(),
    )
    _, rows = capture.verified(complete=True)
    died, succeeded = (rows["cadrille", stem].mesh.oracle for stem in ("0", "2"))
    assert died is not None
    assert died.status is OracleStatus.CRASH
    assert died.program_sha256 == _sha(_DIED.encode())
    assert died.mesh.status == "unavailable"
    assert succeeded is not None
    assert succeeded.status is OracleStatus.OK


@pytest.fixture(scope="module")
def oracle(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[tuple[oracle_run.OracleZygote, Path]]:
    with (
        Zygote() as zygote,
        oracle_run.OracleZygote(zygote, prediction_mesh_spec()) as worker,
    ):
        yield worker, tmp_path_factory.mktemp("oracle-mesh-text")


@pytest.mark.oracle
@given(st.text())
@settings(max_examples=30, deadline=None)
def test_arbitrary_text_remains_program_data_in_the_oracle_mesh_path(
    oracle: tuple[oracle_run.OracleZygote, Path], text: str
) -> None:
    # A null byte makes the entire generated program invalid at compile time.
    program = ("\0" + text).encode("utf-8")
    row = cadrille._decode_reply("cadrille", cadrille._Cloud(stem="0"), _reply(program), 768)
    assert row.program == program
    worker, out = oracle
    outcome = model._capture_prediction_mesh(worker, out, "0", row.program, timeout=2.0)
    assert outcome.program_sha256 == row.program_sha256 == _sha(program)
    assert outcome.status is OracleStatus.SYNTAX
    assert outcome.mesh.status == "unavailable"


@pytest.mark.parametrize("signum", [signal.SIGINT, signal.SIGTERM])
def test_mesh_interrupt_drains_the_active_worker_and_closes_the_zygote(
    capture: _Mesh, signum: signal.Signals
) -> None:
    _capture(capture, "0")
    dispatch = capture.frozen / "mesh-dispatch.jsonl"
    with subprocess.Popen(
        capture.mesh_command("0", mock=True),
        env=capture.environment(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as process:
        try:
            deadline = time.monotonic() + 10
            entries: list[dict[str, Any]] = []
            while time.monotonic() < deadline and process.poll() is None:
                if dispatch.exists():
                    entries = [
                        json.loads(line)
                        for line in dispatch.read_bytes().splitlines()
                        if line.endswith(b"}")
                    ]
                    if entries:
                        break
                time.sleep(0.02)
            assert len(entries) == 1
            event = entries[0]
            descriptors = [os.pidfd_open(event[name]) for name in ("zygote", "worker")]
            try:
                for descriptor in descriptors:
                    poll = select.poll()
                    poll.register(descriptor, select.POLLIN)
                    assert not poll.poll(0)
                process.send_signal(signum)
                os.kill(event["worker"], signal.SIGTERM)
                _, stderr = process.communicate(timeout=10)
                assert process.returncode == 128 + signum, stderr
                for descriptor in descriptors:
                    poll = select.poll()
                    poll.register(descriptor, select.POLLIN)
                    assert poll.poll(1000)
            finally:
                for descriptor in descriptors:
                    os.close(descriptor)
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=35)
    assert len(dispatch.read_bytes().splitlines()) == 1
    assert not (capture.directory / "manifest.json").exists()
