import json
import sys
from pathlib import Path

import pytest

import replay_failures


def test_replay_inventory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "rows.jsonl"
    message = "first line\nsecond line "
    rows = [
        {
            "checkpoint": arm,
            "gym": {"input": {"stem": str(stem)}, "execution": {"status": "ok", "message": ""}},
            "capture_status": "truncated",
            "capture_message": "",
            "mesh": {"iou": {"status": "failed", "message": message if stem else "other"}},
        }
        for arm in ("sft", "rl")
        for stem in range(3)
    ]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    monkeypatch.setattr(sys, "argv", ["replay_failures.py", str(path)])
    replay_failures.main()
    capture, first, other = map(json.loads, capsys.readouterr().out.splitlines())
    assert (capture["stage"], capture["status"], capture["count"]) == ("capture", "truncated", 6)
    assert first == {
        "stage": "mesh.iou",
        "status": "failed",
        "message": message,
        "count": 4,
        "examples": [
            {"stem": "1", "checkpoint": "sft"},
            {"stem": "2", "checkpoint": "sft"},
            {"stem": "1", "checkpoint": "rl"},
        ],
    }
    assert (other["message"], other["count"]) == ("other", 2)


def test_reference_inventory_rejects_missing_diagnostic(tmp_path: Path) -> None:
    path = tmp_path / "rows.jsonl"
    row = '{"capture":{"stem":"7"},"target":{"status":"runtime","message":"error"}}\n'
    path.write_text(row)
    assert list(replay_failures._inventory(path)) == [
        dict(stage="target", status="runtime", message="error", count=1, examples=[{"stem": "7"}])
    ]
    path.write_text(row + '{"capture":{"stem":"8"},"target":{"status":"runtime"}}\n')
    with pytest.raises(ValueError, match=r"rows\.jsonl:2:"):
        list(replay_failures._inventory(path))
