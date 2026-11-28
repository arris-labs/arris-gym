"""The frozen matched selection, local inputs and comparison digests."""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import tarfile
from collections import Counter
from pathlib import Path

import pytest

from benchcad._matched import _MATCHED, _PILOT, _prepare_matched
from benchcad._replay import _replay

_EXPECTED = {
    "qwen": ("87ab1629714bbc3f7c8fbe2496103b9b7b406c3a04d972db291d78756cb7e4fe", 0),
    "bonsai": ("c46ef574ff4f60f0f88f0986d1924de6a673e278ca0d812077dace5fe23c5afa", 10),
}


@pytest.fixture(scope="module")
def matched(tmp_path_factory: pytest.TempPathFactory) -> Path:
    bundle = tmp_path_factory.mktemp("benchcad") / "matched"
    _prepare_matched(bundle)
    return bundle


@pytest.mark.parametrize("arm", _EXPECTED)
def test_matched_local_arm_replays(matched: Path, tmp_path: Path, arm: str) -> None:
    out = tmp_path / "replay"
    _replay(matched / arm, out, workers=4, score_timeout=60)
    report = json.loads((out / "comparison.json").read_bytes())
    rows = report["rows"]
    official_ids = [
        task["record_id"] for task in json.loads((matched / "manifest.json").read_bytes())["tasks"]
    ]
    assert [row["task"]["record_id"] for row in rows] == sorted(set(official_ids))
    assert Counter(row["task"]["family"] for row in rows) == {
        "lobed_knob": 10,
        "phone_stand": 10,
        "venturi_tube": 10,
    }
    digest, scored = _EXPECTED[arm]
    assert report["digest"] == digest
    assert report["aggregates"]["upstream_outcomes"]["scored"] == scored
    assert report["aggregates"]["paired_scored"]["records"] == 0


def test_bonsai_responses_preserve_output_and_usage(matched: Path) -> None:
    bonsai = matched / "bonsai"
    model = json.loads((bonsai / "model.json").read_bytes())
    generation = json.loads((bonsai / "generation.json").read_bytes())
    predictions = [
        json.loads(line) for line in (bonsai / "predictions.jsonl").read_bytes().splitlines()
    ]
    with tarfile.open(bonsai / "responses.tar.gz", "r:gz") as archive:
        assert sorted(member.name for member in archive if member.isfile()) == sorted(
            f"./{row['record_id']}.json" for row in predictions
        )
        for prediction in predictions:
            record_id = prediction["record_id"]
            stream = archive.extractfile(f"./{record_id}.json")
            assert stream is not None
            with stream:
                response = json.load(stream)
            choice = response["choices"][0]
            assert response["model"] == model["server_id"]
            assert choice["message"]["content"] == prediction["raw_response"]
            assert choice["finish_reason"] == generation[record_id]["finish"]
            assert response["usage"] == generation[record_id]["usage"]


@pytest.mark.parametrize(
    "edits",
    [
        {"record_id": "unknown", "stem": "unknown"},
        {"licence": "CC0"},
        {"source": "different corpus"},
        {"reference_sha256": "0" * 64},
        {"render_sha256": "0" * 64},
        {"target_sha256": "0" * 64},
    ],
)
def test_matched_rejects_changed_tasks(tmp_path: Path, edits: dict[str, str]) -> None:
    manifest = json.loads((_MATCHED / "manifest.json").read_bytes())
    manifest["tasks"][0].update(edits)
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    out = tmp_path / "new"
    with pytest.raises(ValueError, match="manifest differs from the pilot selection"):
        _prepare_matched(out, frozen=tmp_path)
    assert not out.exists()


@pytest.mark.parametrize("directory", ["renders", "targets"])
def test_matched_rejects_changed_pilot_assets(
    matched: Path, tmp_path: Path, directory: str
) -> None:
    pilot = tmp_path / "pilot.tar.gz"
    changed = min((matched / directory).iterdir()).name
    with tarfile.open(_PILOT, "r:gz") as source, tarfile.open(pilot, "w:gz") as dest:
        stream = source.extractfile("manifest.json")
        assert stream is not None
        with stream:
            dest.addfile(source.getmember("manifest.json"), stream)
        for asset in sorted((matched / "renders").iterdir()) + sorted(
            (matched / "targets").iterdir()
        ):
            data = asset.read_bytes()
            if asset.name == changed:
                data += b"changed"
            member = tarfile.TarInfo(f"{asset.parent.name}/{asset.name}")
            member.size = len(data)
            dest.addfile(member, io.BytesIO(data))
    out = tmp_path / "new"
    with pytest.raises(ValueError, match=f"pilot file hash differs at {directory}/"):
        _prepare_matched(out, pilot=pilot)
    assert not out.exists()


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ("record_id", "foreign prediction IDs"),
        ("program", "prediction text hash differs"),
        ("program_sha256", "upstream program hash differs"),
        ("render_sha256", "prediction render hash differs"),
        ("weights_sha256", "Bonsai model or generation metadata differs"),
    ],
)
def test_matched_rejects_changed_local_capture(tmp_path: Path, change: str, error: str) -> None:
    frozen = tmp_path / "frozen"
    shutil.copytree(_MATCHED, frozen)
    if change == "weights_sha256":
        model = frozen / "bonsai/model.json"
        data = json.loads(model.read_bytes())
        data[change] = "0" * 64
        model.write_text(json.dumps(data), encoding="utf-8")
    else:
        predictions = frozen / "bonsai/predictions.jsonl"
        first, tail = predictions.read_bytes().split(b"\n", 1)
        row = json.loads(first)
        if change == "program_sha256":
            row["program"] += "\n"
            row[change] = hashlib.sha256(row["program"].encode("utf-8")).hexdigest()
        else:
            row[change] = {"record_id": "unknown", "program": "pass", "render_sha256": "0" * 64}[
                change
            ]
        predictions.write_bytes(json.dumps(row).encode("utf-8") + b"\n" + tail)
    out = tmp_path / "new"
    with pytest.raises(ValueError, match=error):
        _prepare_matched(out, frozen=frozen)
    assert not out.exists()
