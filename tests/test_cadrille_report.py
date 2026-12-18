"""The report is reproducible and only accepts the native-verified replay."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_REPLAY = _ROOT / "tests" / "fixtures" / "cadrille" / "replay"
_REPORT = _ROOT / "docs" / "reports" / "cadrille-validation-rescoring.md"


def _report(out: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(_ROOT / "tools" / "cadrille.py"), "report", "--out", str(out), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_report_regenerates_byte_for_byte(tmp_path: Path) -> None:
    out = tmp_path / "report.md"
    result = _report(out)
    assert result.returncode == 0, result.stderr
    assert out.read_bytes() == _REPORT.read_bytes()


def test_report_rejects_modified_summary_with_recomputed_digest(tmp_path: Path) -> None:
    out = tmp_path / "report.md"
    summary = json.loads((_REPLAY / "summary.json").read_bytes())
    summary["paired_iou"]["gained"] += 1
    del summary["digest"]
    canonical = json.dumps(summary, sort_keys=True, separators=(",", ":"), allow_nan=False)
    summary["digest"] = hashlib.sha256(canonical.encode()).hexdigest()
    (tmp_path / "summary.json").write_text(
        json.dumps(summary, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    )
    (tmp_path / "rows.jsonl").symlink_to(_REPLAY / "rows.jsonl")

    result = _report(out, "--replay", str(tmp_path))
    assert result.returncode == 1
    assert "does not match the native-verified summary SHA-256" in result.stderr
    assert not out.exists()


def test_report_rejects_modified_rows_with_pinned_summary(tmp_path: Path) -> None:
    out = tmp_path / "report.md"
    (tmp_path / "summary.json").symlink_to(_REPLAY / "summary.json")
    (tmp_path / "rows.jsonl").write_bytes((_REPLAY / "rows.jsonl").read_bytes() + b"\n")

    result = _report(out, "--replay", str(tmp_path))
    assert result.returncode == 1
    assert "does not match the replay summary" in result.stderr
    assert not out.exists()
