"""The frozen matched selection, local inputs and comparison digests."""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import tarfile
from collections import Counter
from importlib.metadata import version
from pathlib import Path

import pytest

from benchcad._bundle import _json
from benchcad._matched import _EXPANSION, _MATCHED, _PILOT, _prepare_matched
from benchcad._replay import _replay

_EXPECTED = {
    "qwen": (
        {
            "0.12.0": ("87ab1629714bbc3f7c8fbe2496103b9b7b406c3a04d972db291d78756cb7e4fe", 0),
            "0.13.0": ("c6d7bda7434e6bcae23e615d66cc07ddfcf2c3e4fd8c5e3dc6be1b95dce88591", 0),
            "0.14.0": ("57de432d4ea829c3cb0d83742db6be1b92af6f6bfa088ea7d200f63140ec51fe", 0),
            "0.15.0": ("6235861315d5c7d39a59666d773163cc1f4e0560acb093d34a651a4d67714f4a", 0),
        },
        0,
    ),
    "bonsai": (
        {
            "0.12.0": ("c46ef574ff4f60f0f88f0986d1924de6a673e278ca0d812077dace5fe23c5afa", 2),
            # Positional Vector translation adds the tenth pair under ADR-0037.
            "0.13.0": ("d28e596f7e44f3a67d8b8fb9faf2b4eac73933d75efde1f35a28d0279cfdee38", 10),
            "0.14.0": ("92e9ed722fda56c11e5b929dc5e37efc3439cd007fd2c0fd347c05436fa6f0ef", 10),
            "0.15.0": ("46cd2649e62f0085d151a2f83164532b68ea9c6e26a267eb01fac59ac40ea992", 10),
        },
        10,
    ),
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
    (arris_version,) = {row["gym"]["versions"]["arris"] for row in rows}
    expected, scored = _EXPECTED[arm]
    digest, paired = expected[arris_version]
    # Check the emitted report first, then compare with the frozen report
    # at its original package version. Keep kernel and reward versions pinned.
    emitted = report.pop("digest")
    assert hashlib.sha256(_json(report).encode()).hexdigest() == emitted
    installed = version("arris-gym")
    for row in rows:
        gym = row["gym"]
        for versions in (gym["versions"], gym["score"]["versions"]):
            assert versions["arris_gym"] == installed
            versions["arris_gym"] = "0.3.1.dev0"
    assert hashlib.sha256(_json(report).encode()).hexdigest() == digest
    assert report["aggregates"]["upstream_outcomes"]["scored"] == scored
    assert report["aggregates"]["paired_scored"]["records"] == paired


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


def test_expansion_is_the_next_thirty_pinned_tasks_per_family(
    matched: Path,
    tmp_path: Path,
) -> None:
    out = tmp_path / "expansion"
    _prepare_matched(out, cohort="expansion")
    manifest = (out / "manifest.json").read_bytes()
    assert manifest == (_EXPANSION / "manifest.json").read_bytes()
    baseline = (matched / "manifest.json").read_bytes()
    assert baseline == (_MATCHED / "manifest.json").read_bytes()
    baseline_ids = {row["record_id"] for row in json.loads(baseline)["tasks"]}
    expansion_ids = {row["record_id"] for row in json.loads(manifest)["tasks"]}
    assert baseline_ids.isdisjoint(expansion_ids)

    with tarfile.open(_PILOT, "r:gz") as archive:
        stream = archive.extractfile("manifest.json")
        assert stream is not None
        with stream:
            pilot = json.load(stream)
    original = []
    expansion = []
    for family in ("lobed_knob", "phone_stand", "venturi_tube"):
        tasks = [task for task in pilot["tasks"] if task["family"] == family]
        ranked = sorted(
            tasks,
            key=lambda task: (
                hashlib.sha256(task["record_id"].encode()).digest(),
                task["record_id"],
            ),
        )
        original.extend(ranked[:10])
        expansion.extend(ranked[10:40])
    assert len(expansion) == len(expansion_ids) == 90
    assert json.loads(baseline)["tasks"] == sorted(original, key=lambda task: task["record_id"])
    assert json.loads(manifest)["tasks"] == sorted(expansion, key=lambda task: task["record_id"])
    assert json.loads(manifest)["pins"] == pilot["pins"]
    assert sorted(path.name for path in out.iterdir()) == ["manifest.json", "renders", "targets"]
    for task in expansion:
        record_id = task["record_id"]
        target = (out / "targets" / f"{record_id}.step").read_bytes()
        render = (out / "renders" / f"{record_id}.png").read_bytes()
        assert hashlib.sha256(target).hexdigest() == task["target_sha256"]
        assert hashlib.sha256(render).hexdigest() == task["render_sha256"]


@pytest.mark.parametrize("field", ["render_sha256", "target_sha256", "reference_sha256"])
def test_expansion_rejects_changed_manifest_hashes(tmp_path: Path, field: str) -> None:
    frozen = tmp_path / "frozen"
    frozen.mkdir()
    manifest = json.loads((_EXPANSION / "manifest.json").read_bytes())
    manifest["tasks"][0][field] = "0" * 64
    (frozen / "manifest.json").write_text(json.dumps(manifest))
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="expansion manifest differs from the pilot selection"):
        _prepare_matched(out, frozen=frozen, cohort="expansion")
    assert not out.exists()
