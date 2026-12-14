"""Check that the CAD-Recode report reproduces every table from the frozen replay."""

from pathlib import Path

import pytest

import cadrecode_model_report as report

_ROOT = Path(__file__).resolve().parents[1]
_REPLAY = _ROOT / "tests" / "fixtures" / "cadrecode-model" / "replay"
_REPORT = _ROOT / "docs" / "reports" / "cadrecode-validation-model-rescoring.md"


def test_report_regenerates_byte_for_byte(tmp_path: Path) -> None:
    out = tmp_path / "report.md"
    assert report.main(["--replay", str(_REPLAY), "--out", str(out)]) == 0
    assert out.read_bytes() == _REPORT.read_bytes()


@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("rows.jsonl", "the replay rows do not match the summary"),
        ("summary.json", "the replay summary digest does not match its contents"),
    ],
)
def test_report_refuses_corrupt_replay(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str, message: str
) -> None:
    rows, summary = (_REPLAY / path for path in ("rows.jsonl", "summary.json"))
    (tmp_path / rows.name).write_bytes(rows.read_bytes())
    (tmp_path / summary.name).write_bytes(summary.read_bytes())
    corrupt = tmp_path / name
    corrupt.write_bytes(corrupt.read_bytes().replace(b"968", b"967", 1))
    out = tmp_path / "report.md"
    with pytest.raises(SystemExit) as exc:
        report.main(["--replay", str(tmp_path), "--out", str(out)])
    assert exc.value.code == 1
    assert message in capsys.readouterr().err
    assert not out.exists()
