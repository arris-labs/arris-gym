"""Offline asset integrity checks through Cadrille's worker command."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_WORKER = Path(__file__).resolve().parents[1] / "tools/cadrille_inference/worker.py"


@pytest.mark.parametrize("kind", ["cadrille", "cadrille-rl", "processor"])
def test_verify_rejects_altered_or_unpinned_assets(tmp_path: Path, kind: str) -> None:
    worker = tmp_path / "worker.py"
    shutil.copyfile(_WORKER, worker)
    assets = tmp_path / "assets"
    payload = b"synthetic pinned asset"
    sources = {}
    for name in ("cadrille", "cadrille-rl", "processor"):
        directory = assets / name
        directory.mkdir(parents=True)
        (directory / "asset").write_bytes(payload)
        sources[name] = {
            "repository": "unused/offline",
            "revision": "0" * 40,
            "files": {"asset": hashlib.sha256(payload).hexdigest()},
        }
    worker.with_name("settings.json").write_text(json.dumps({"sources": sources}))
    command = [sys.executable, str(worker), "--assets", str(assets), "--verify"]
    subprocess.run(command, capture_output=True, check=True)

    file = assets / kind / "asset"
    file.write_bytes(payload + b" altered")
    altered = subprocess.run(command, capture_output=True, text=True, check=False)
    assert altered.returncode != 0
    assert f"{file} differs from its pinned SHA-256" in altered.stderr

    file.write_bytes(payload)
    (assets / kind / "untrusted.py").write_text("raise RuntimeError('unexpected import')\n")
    extra = subprocess.run(command, capture_output=True, text=True, check=False)
    assert extra.returncode != 0
    assert f"{file.parent} contains unpinned files: ['untrusted.py']" in extra.stderr
