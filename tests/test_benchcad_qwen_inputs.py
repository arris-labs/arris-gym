"""The frozen Qwen prompt texts and probe and confirmation inputs."""

from __future__ import annotations

import hashlib
import io
import json
import subprocess
import sys
import tarfile
from collections import Counter
from pathlib import Path

import pytest

from benchcad import _qwen_inputs
from benchcad._matched import _MATCHED, _PILOT
from benchcad._qwen_inputs import (
    _QWEN_ARMS,
    _QWEN_PROMPTS,
    _prepare_qwen,
    _qwen_manifest,
    _qwen_prompt,
    _QwenArm,
)

_CLI = Path(__file__).resolve().parents[1] / "tools/benchcad/vision2code.py"
_FAMILIES = ("lobed_knob", "phone_stand", "venturi_tube")


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read(archive: tarfile.TarFile, name: str | tarfile.TarInfo) -> bytes:
    stream = archive.extractfile(name)
    assert stream is not None
    with stream:
        return stream.read()


def test_prepare_qwen_partitions_all_pilot_tasks_and_copies_their_exact_assets(
    tmp_path: Path,
) -> None:
    with tarfile.open(_PILOT, "r:gz") as archive:
        pilot = json.loads(_read(archive, "manifest.json"))
    pilot_rows = {task["record_id"]: task for task in pilot["tasks"]}
    expected_probe: set[str] = set()
    for family in _FAMILIES:
        family_ids = [
            record_id for record_id, task in pilot_rows.items() if task["family"] == family
        ]
        expected_probe.update(
            sorted(family_ids, key=lambda record_id: (_hash(record_id.encode("utf-8")), record_id))[
                :10
            ]
        )

    cohorts = {"probe": expected_probe, "confirmation": pilot_rows.keys() - expected_probe}
    for cohort, ids in cohorts.items():
        out = tmp_path / cohort
        subprocess.run(
            [sys.executable, str(_CLI), "prepare-qwen", "--cohort", cohort, "--out", str(out)],
            check=True,
        )
        data = (out / "manifest.json").read_bytes()
        assert _qwen_manifest(data)[0] == cohort
        with pytest.raises(ValueError, match="canonical probe and confirmation manifests"):
            _qwen_manifest(data + b"\n")
        rows = [pilot_rows[record_id] for record_id in sorted(ids)]
        manifest = json.loads(data)
        assert manifest == {**pilot, "tasks": rows}
        assert data == (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
        assert len(ids) == (30 if cohort == "probe" else 270)
        assert Counter(row["family"] for row in rows) == dict.fromkeys(
            _FAMILIES, 10 if cohort == "probe" else 90
        )
        assert sorted(path.name for path in out.iterdir()) == [
            "manifest.json",
            "renders",
            "targets",
        ]
        assert {path.name for path in (out / "renders").iterdir()} == {
            f"{record_id}.png" for record_id in ids
        }
        assert {path.name for path in (out / "targets").iterdir()} == {
            f"{record_id}.step" for record_id in ids
        }
        with tarfile.open(_PILOT, "r:gz") as archive:
            # Read in archive order so each group of assets is decompressed once.
            assets = {"targets": ("step", "target_sha256"), "renders": ("png", "render_sha256")}
            for member in archive:
                directory, _, filename = member.name.partition("/")
                record_id = Path(filename).stem
                if directory not in assets or record_id not in ids:
                    continue
                extension, key = assets[directory]
                assert filename == f"{record_id}.{extension}"
                copied = (out / member.name).read_bytes()
                assert copied == _read(archive, member)
                assert _hash(copied) == pilot_rows[record_id][key]
    assert (tmp_path / "probe/manifest.json").read_bytes() == (
        _MATCHED / "manifest.json"
    ).read_bytes()
    assert cohorts["probe"].isdisjoint(cohorts["confirmation"])
    assert cohorts["probe"] | cohorts["confirmation"] == pilot_rows.keys()


@pytest.mark.parametrize(
    ("member", "error"),
    [
        ("manifest.json", "pilot manifest differs from its frozen bytes"),
        ("renders", "pilot file hash differs at renders/"),
        ("targets", "pilot file hash differs at targets/"),
    ],
)
def test_prepare_qwen_rejects_changed_pilot_members(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, member: str, error: str
) -> None:
    ids = [
        task["record_id"] for task in json.loads((_MATCHED / "manifest.json").read_bytes())["tasks"]
    ]
    names = [
        "manifest.json",
        *(f"renders/{record_id}.png" for record_id in ids),
        *(f"targets/{record_id}.step" for record_id in ids),
    ]
    changed = next(name for name in names if name.split("/")[0] == member)
    pilot = tmp_path / "pilot.tar.gz"
    with tarfile.open(_PILOT, "r:gz") as source, tarfile.open(pilot, "w:gz") as dest:
        for name in names:
            data = _read(source, name)
            if name == changed:
                data += b"\n"
            info = tarfile.TarInfo(name)
            info.size = len(data)
            dest.addfile(info, io.BytesIO(data))
    monkeypatch.setattr(_qwen_inputs, "_PILOT", pilot)
    out = tmp_path / "out"
    with pytest.raises(ValueError, match=error):
        _prepare_qwen(out, cohort="probe")
    assert not out.exists()


def test_prepare_qwen_rejects_changed_matched_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest = json.loads((_MATCHED / "manifest.json").read_bytes())
    manifest["tasks"][0]["licence"] = "CC0"
    data = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
    (tmp_path / "manifest.json").write_bytes(data)
    monkeypatch.setattr(_qwen_inputs, "_MATCHED", tmp_path)
    out = tmp_path / "out"
    with pytest.raises(
        ValueError, match="matched manifest differs from the canonical pilot selection"
    ):
        _prepare_qwen(out, cohort="confirmation")
    assert not out.exists()


def test_qwen_default_prompt_matches_every_pilot_prediction() -> None:
    default = (_QWEN_PROMPTS / "default.json").read_bytes()
    system, user = _qwen_prompt("default")
    assert default == json.dumps(
        {"system": system, "user": user}, ensure_ascii=False, sort_keys=True
    ).encode("utf-8")
    with tarfile.open(_PILOT, "r:gz") as archive:
        rows = [json.loads(line) for line in _read(archive, "predictions.jsonl").splitlines()]
    assert len(rows) == 300
    for row in rows:
        assert row["prompt"].encode("utf-8") == default
        assert row["prompt_sha256"] == _hash(default)

    compact_system, compact_user = _qwen_prompt("compact")
    hints, default_format = system.split("\n\nOutput ", maxsplit=1)
    assert compact_user == user
    assert compact_system.startswith(hints + "\n\nOutput ")
    assert "fenced block" in default_format
    assert "plain Python without Markdown fences" in compact_system
    assert "short intermediate assignments" in compact_system
    assert "Assign the final solid to result in the last statement." in compact_system


@pytest.mark.parametrize("arm", _QWEN_ARMS)
def test_qwen_rejects_changed_prompt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, arm: _QwenArm
) -> None:
    data = (_QWEN_PROMPTS / f"{arm}.json").read_bytes()
    (tmp_path / f"{arm}.json").write_bytes(data + b"\n")
    monkeypatch.setattr(_qwen_inputs, "_QWEN_PROMPTS", tmp_path)
    with pytest.raises(ValueError, match="prompt differs from its frozen bytes"):
        _qwen_prompt(arm)
