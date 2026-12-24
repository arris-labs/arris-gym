import json
import sys
from pathlib import Path

import pytest

import replay_diff


def _write(path: Path, *rows: object) -> Path:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    return path


def test_replay_diff(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def prediction(checkpoint: str, version: str, body: str, value: float) -> dict[str, object]:
        return {
            "checkpoint": checkpoint,
            "gym": {
                "input": {"stem": "473"},
                "program_sha256": "same",
                "versions": {"arris": version},
                "execution": {"body_sha256": body, "measures": {"centroid": [value]}},
                "alignment": {"body_sha256": body},
                "score": {"reward": value, "status": "ok"},
            },
        }

    unchanged = prediction("same", "a", "old", 0.0)
    old = _write(
        tmp_path / "old.jsonl",
        unchanged,
        prediction("sft", "a", "old", 0.0),
        prediction("rl", "a", "old", 0.0),
    )
    new = _write(
        tmp_path / "new.jsonl",
        unchanged,
        prediction("sft", "b", "old", 0.0),
        prediction("rl", "b", "new", -0.0),
    )
    details = tmp_path / "details.jsonl"
    monkeypatch.setattr(
        sys, "argv", ["replay_diff.py", str(old), str(new), "--details", str(details)]
    )
    replay_diff.main()
    assert json.loads(capsys.readouterr().out) == {
        "rows": 3,
        "versions_only": 1,
        "unchanged": 1,
        "payload_changed": 1,
        "fields": {
            "gym.execution.body_sha256": 1,
            "gym.alignment.body_sha256": 1,
            "gym.execution.measures.centroid": 1,
            "gym.score.reward": 1,
        },
    }
    delta = json.loads(details.read_text())
    assert delta["input"]["checkpoint"] == "rl"
    assert delta["changes"]["gym.alignment.body_sha256"] == {"before": "old", "after": "new"}
    assert json.dumps(delta["changes"]["gym.score.reward"]["after"]) == "-0.0"


def test_compound_report(tmp_path: Path) -> None:
    reference = {"record_id": "part", "program_sha256": "same"}
    old = tmp_path / "old.json"
    new = tmp_path / "new.json"
    old.write_text(json.dumps({"rows": [{"reference": reference, "target": {"status": "ok"}}]}))
    target = {"status": "arris_refusal", "message": "exact\n", "body_sha256": None}
    new.write_text(json.dumps({"rows": [{"reference": reference, "target": target}]}))
    _, details = replay_diff._compare(old, new)
    assert details[0]["changes"] == {
        "target.status": {"before": "ok", "after": "arris_refusal"},
        "target.message": {"after": "exact\n"},
        "target.body_sha256": {"after": None},
    }


@pytest.mark.parametrize(
    ("stems", "error"),
    [(("1",), "missing row"), (("2", "1"), "input mismatch"), (("1", "2", "3"), "missing row")],
)
def test_ordered_inputs(tmp_path: Path, stems: tuple[str, ...], error: str) -> None:
    def rows(name: str, values: tuple[str, ...]) -> Path:
        return _write(
            tmp_path / name,
            *({"capture": {"stem": stem, "program_sha256": stem}} for stem in values),
        )

    with pytest.raises(ValueError, match=error):
        replay_diff._compare(rows("old", ("1", "2")), rows("new", stems))


def test_reject_duplicate_and_empty_inputs(tmp_path: Path) -> None:
    row = {"capture": {"stem": "0", "program_sha256": "same"}}
    duplicate = _write(tmp_path / "duplicate", row, row)
    with pytest.raises(ValueError, match="duplicate input"):
        replay_diff._compare(duplicate, duplicate)
    empty = _write(tmp_path / "empty")
    with pytest.raises(ValueError, match="empty replay"):
        replay_diff._compare(empty, empty)
