"""Offline and isolated-worker controls for the CAD-Recode capture."""

from __future__ import annotations

import gzip
import hashlib
import json
import math
import shutil
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from arris.build import Solid
from hypothesis import given, settings
from hypothesis import strategies as st

import cadrecode_references as references
import oracle_run
from _cadrecode_capture import Stage, parse_capture, reference_spec
from _cadrecode_sampling import CloudRecipe, cloud_seed
from arris_gym.census import cadrecode
from arris_gym.fidelity import (
    AREA_REL,
    BOUNDS_ABS,
    CENTROID_DIAG,
    VOLUME_REL,
    FidelityTable,
    OracleStatus,
    Verdict,
    fidelity_table,
    program_sha256,
)
from arris_gym.sandbox import Measures, Sandbox, Status, TargetResult, Versions, _run
from arris_gym.sandbox._exec import ExecSpec
from arris_gym.sandbox._isolate import Ending, EndKind
from arris_gym.sandbox._target import step_sha256
from arris_gym.sandbox._zygote import Outcome, Zygote
from arris_gym.sandbox.outcome import BodyRef
from benchcad._compound_geometry import _native_step

C2 = Path(__file__).parent / "fixtures" / "c2" / "cadrecode"
STEP = "ISO-10303-21;\nDATA;\nENDSEC;\nEND-ISO-10303-21;\n"
BOXES = """
import cadquery as cq
a = cq.Solid.makeBox(2, 3, 5)
b = cq.Solid.makeBox(7, 11, 13).translate((17, -19, 23))
result = cq.Compound.makeCompound([a, b])
"""
TIMEOUT = 2.0
LOOP_TIMEOUT = 0.1
LOOP_BOUND = 2.0
EXITED = Ending(EndKind.EXITED, 0, True)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _frame(program: str, *, step: str = STEP) -> dict[str, Any]:
    mesh = {
        "solids": [
            {
                "face_count": 1,
                "faces": [
                    {
                        "triangle_count": 2,
                        "vertices": [[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]],
                        "triangles": [[0, 1, 2], [1, 3, 2]],
                    }
                ],
            }
        ]
    }
    return {
        "status": "ok",
        "message": "",
        "solids": 1,
        "program_sha256": program_sha256(program),
        "versions": {"cadquery": "2.3.0", "ocp": "7.9.3.0", "python": "3.12.3"},
        "export": {
            "message": "",
            "payload": {
                "text": step,
                "sha256": _sha(step.encode("ascii")),
                "data_sha256": step_sha256(step),
            },
        },
        "mesh": {"message": "", "payload": mesh},
    }


def _outcome(frame: dict[str, Any]) -> Outcome:
    return Outcome(EXITED, json.dumps(frame).encode("ascii"), overflow=False)


@pytest.mark.parametrize("lost", ["triangle", "face", "solid"])
def test_lost_mesh_geometry_does_not_discard_successful_export(lost: str) -> None:
    program = "result = None"
    frame = _frame(program)
    solid = frame["mesh"]["payload"]["solids"][0]
    if lost == "triangle":
        solid["faces"][0]["triangles"].pop()
    elif lost == "face":
        solid["face_count"] += 1
    else:
        frame["solids"] += 1
    captured = parse_capture(_outcome(frame), program, timeout=TIMEOUT)
    assert captured.export.status == "ok"
    assert captured.mesh.status == "failed"
    assert f"lost {lost}s" in captured.mesh.message


@pytest.mark.parametrize("hash_field", ["sha256", "data_sha256"])
def test_step_hash_error_does_not_discard_mesh(hash_field: str) -> None:
    program = "result = None"
    frame = _frame(program)
    frame["export"]["payload"][hash_field] = "0" * 64
    captured = parse_capture(_outcome(frame), program, timeout=TIMEOUT)
    assert captured.export.status == "failed"
    assert captured.mesh.status == "ok"


@given(st.text(), st.binary())
def test_unanswered_or_invalid_worker_frames_give_one_outcome(program: str, data: bytes) -> None:
    timeout = Outcome(Ending(EndKind.TIMED_OUT, 0, True), data, overflow=False)
    crash = Outcome(EXITED, b"\x00" + data, overflow=False)
    for frame, expected in ((timeout, OracleStatus.TIMEOUT), (crash, OracleStatus.CRASH)):
        result = parse_capture(frame, program, timeout=TIMEOUT)
        assert result.status is expected
        assert result.program_sha256 == program_sha256(program)
        assert result.mesh.status == result.export.status == "unavailable"


def test_read_all_committed_c2_references() -> None:
    rows = references.read_c2(C2)
    assert len(rows) == 968
    assert sum(row.verdict is not None for row in rows.values()) == 22
    assert [rows[stem].oracle.measures.solids for stem in ("0", "152", "166")] == [2, 1, 2]  # type: ignore[union-attr]


def _write_lines(path: Path, rows: list[dict[str, Any]]) -> bytes:
    payload = "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows).encode("ascii")
    path.write_bytes(gzip.compress(payload, mtime=0))
    return payload


@pytest.fixture
def complete_inputs(tmp_path: Path) -> tuple[Path, Path, list[str]]:
    """Construct full sources against a C2 table with the same verdict structure."""
    c2 = tmp_path / "c2"
    source = tmp_path / "programs"
    c2.mkdir()
    source.mkdir()
    programs = [
        json.loads(row)
        for row in gzip.decompress((C2 / "programs.jsonl.gz").read_bytes()).splitlines()
    ]
    oracle = {
        row["stem"]: row
        for line in gzip.decompress((C2 / "oracle.jsonl.gz").read_bytes()).splitlines()
        if (row := json.loads(line))
    }
    stems = []
    for row in programs:
        stem = row["census"]["stem"]
        pc = "r = None  # " + stem
        (source / f"{stem}.py").write_text(pc, encoding="utf-8")
        sha = program_sha256(pc)
        row["program_sha256"] = sha
        oracle[stem]["report"]["program_sha256"] = sha
        oracle[stem]["report"]["step_sha256"] = step_sha256(STEP)
        stems.append(stem)
    payload = _write_lines(c2 / "programs.jsonl.gz", programs)
    _write_lines(c2 / "oracle.jsonl.gz", list(oracle.values()))
    (c2 / "manifest.json").write_text(json.dumps({"programs_sha256": _sha(payload)}))
    table = FidelityTable.from_json(
        gzip.decompress((C2 / "fidelity.json.gz").read_bytes()).decode()
    )
    rebuilt = fidelity_table(
        entry.model_copy(
            update={
                "row": entry.row.model_copy(
                    update={"program_sha256": oracle[entry.name]["report"]["program_sha256"]}
                )
            }
        )
        for entry in table.entries
    )
    (c2 / "fidelity.json.gz").write_bytes(gzip.compress(rebuilt.to_json().encode("ascii"), mtime=0))
    (c2 / "verdicts.json").write_bytes((C2 / "verdicts.json").read_bytes())
    return c2, source, stems


def test_select_one_after_joining_all_programs_and_verdicts(
    complete_inputs: tuple[Path, Path, list[str]], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    c2, source, _ = complete_inputs
    calls: list[str] = []

    def run(_oracle: oracle_run.OracleZygote, program: str, *, timeout: float) -> Outcome:
        assert timeout == oracle_run.DEFAULT_TIMEOUT
        calls.append(program)
        frame = _frame(program)
        frame["solids"] = 2
        solids = frame["mesh"]["payload"]["solids"]
        solids.extend(solids[:])
        return _outcome(frame)

    monkeypatch.setattr(references, "reference_spec", lambda: ExecSpec(("/unused",), (), (), ()))
    monkeypatch.setattr(oracle_run.OracleZygote, "run", run)
    out = tmp_path / "capture"
    result = references.capture(c2, out, program_dir=source, stems=("0",))
    assert calls == ["r = None  # 0"]
    assert result.corpus_programs == 968
    (row,) = result.rows
    assert row.stem == "0"
    assert references.read_c2(c2)["166"].verdict is not None
    assert row.mesh.payload is not None
    assert row.export.payload is not None
    assert row.cloud.payload is not None
    assert row.cloud.payload.seed == cloud_seed("0")
    assert row.quarantine is None
    for artifact in (row.mesh.payload, row.export.payload, row.cloud.payload.artifact):
        payload = gzip.decompress((out / artifact.path).read_bytes())
        assert _sha(payload) == artifact.sha256
        assert artifact.licence == cadrecode.LICENCE

    # A consistently hashed but different DATA section preserves the mesh and quarantines STEP.
    frame_step = STEP.replace("ENDSEC;", "#1=TEST();\nENDSEC;")

    def changed(_oracle: oracle_run.OracleZygote, program: str, *, timeout: float) -> Outcome:
        return _outcome(_frame(program, step=frame_step))

    monkeypatch.setattr(oracle_run.OracleZygote, "run", changed)
    result = references.capture(c2, tmp_path / "quarantine", program_dir=source, stems=("152",))
    (quarantined,) = result.rows
    assert quarantined.mesh.payload is not None
    assert quarantined.export.payload is None
    assert quarantined.cloud.payload is not None
    assert quarantined.quarantine is not None
    assert gzip.decompress(
        (tmp_path / "quarantine" / quarantined.quarantine.path).read_bytes()
    ) == frame_step.encode("ascii")


@pytest.mark.parametrize("lost_face", [False, True])
def test_cloud_failure_keeps_export_and_tracks_mesh(
    complete_inputs: tuple[Path, Path, list[str]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    lost_face: bool,
) -> None:
    c2, source, _ = complete_inputs

    def run(_oracle: oracle_run.OracleZygote, program: str, *, timeout: float) -> Outcome:
        frame = _frame(program)
        solid = frame["mesh"]["payload"]["solids"][0]
        if lost_face:
            solid["face_count"] += 1
        else:
            solid["faces"][0]["vertices"] = [[i, 0, 0] for i in range(4)]
        return _outcome(frame)

    monkeypatch.setattr(references, "reference_spec", lambda: ExecSpec(("/unused",), (), (), ()))
    monkeypatch.setattr(oracle_run.OracleZygote, "run", run)
    result = references.capture(c2, tmp_path / "probe", program_dir=source, stems=("152",))
    (row,) = result.rows
    assert row.export.status == "ok"
    assert row.mesh.status == ("failed" if lost_face else "ok")
    assert row.cloud.status == ("unavailable" if lost_face else "failed")
    assert row.cloud.payload is None


@pytest.mark.parametrize(
    "problem",
    [
        "source_hash",
        "verdict_missing",
        "verdict_extra",
        "verdict_duplicate",
        "verdict_changed",
        "oracle_extra",
        "oracle_revision",
        "oracle_licence",
        "oracle_hash",
    ],
)
def test_unselected_input_errors_precede_processing(
    problem: str, complete_inputs: tuple[Path, Path, list[str]], tmp_path: Path
) -> None:
    c2, source, _ = complete_inputs
    stem = "166"
    match = "166"
    if problem == "source_hash":
        (source / f"{stem}.py").write_text("r = 'changed'")
    elif problem.startswith("verdict_"):
        path = c2 / "verdicts.json"
        data = json.loads(path.read_bytes())
        if problem == "verdict_duplicate":
            path.write_text('{"166": {}, ' + path.read_text()[1:])
        else:
            if problem == "verdict_missing":
                del data[stem]
            elif problem == "verdict_extra":
                data["99999"] = data[stem]
                match = "99999"
            else:
                data[stem]["evidence"]["volume"] += 1
            path.write_text(json.dumps(data))
    else:
        path = c2 / "oracle.jsonl.gz"
        rows = [json.loads(line) for line in gzip.decompress(path.read_bytes()).splitlines()]
        row = next(r for r in rows if r["stem"] == stem)
        if problem == "oracle_extra":
            rows.append({**row, "stem": "99999"})
            match = "99999"
        elif problem == "oracle_revision":
            row["revision"] = "changed"
        elif problem == "oracle_licence":
            row["licence"] = "changed"
        else:
            row["report"]["program_sha256"] = "0" * 64
        _write_lines(path, rows)

    with pytest.raises(ValueError, match=match):
        references.capture(c2, tmp_path / "capture", program_dir=source, stems=("0",))
    assert not (tmp_path / "capture").exists()


def _write_replay_manifest(bundle: Path, rows: list[references.CaptureRecord]) -> None:
    manifest = references.CaptureManifest(
        corpus_programs=968, cloud_recipe=CloudRecipe(), rows=tuple(rows)
    )
    bundle.mkdir(exist_ok=True)
    (bundle / "manifest.json").write_text(manifest.model_dump_json())


def _replay_control(
    tmp_path: Path,
    steps: dict[str, str],
    evidence: dict[str, dict[str, Any]],
    cloud_stems: set[str],
) -> tuple[Path, Path, list[references.CaptureRecord]]:
    c2 = tmp_path / "c2"
    bundle = tmp_path / "bundle"
    shutil.copytree(C2, c2)
    oracle_path = c2 / "oracle.jsonl.gz"
    reports = [json.loads(line) for line in gzip.decompress(oracle_path.read_bytes()).splitlines()]
    for row in reports:
        if row["stem"] in steps:
            row["report"]["step_sha256"] = step_sha256(steps[row["stem"]])
    _write_lines(oracle_path, reports)
    if evidence:
        verdict_path = c2 / "verdicts.json"
        verdicts = json.loads(verdict_path.read_bytes())
        for stem, figures in evidence.items():
            verdicts[stem]["evidence"].update(figures)
        verdict_path.write_text(json.dumps(verdicts))
        fidelity_path = c2 / "fidelity.json.gz"
        table = FidelityTable.from_json(gzip.decompress(fidelity_path.read_bytes()).decode())
        entries = [
            entry.model_copy(
                update={
                    "row": entry.row.model_copy(
                        update={"verdict": Verdict.model_validate(verdicts[entry.name])}
                    )
                }
            )
            if entry.name in evidence
            else entry
            for entry in table.entries
        ]
        fidelity_path.write_bytes(
            gzip.compress(fidelity_table(entries).to_json().encode(), mtime=0)
        )
    frozen = []
    for stem, ref in references.read_c2(c2).items():
        sha = ref.oracle.program_sha256
        pinned_step_hash = ref.oracle.step_sha256
        assert pinned_step_hash is not None
        if stem not in steps and stem not in cloud_stems:
            frozen.append(
                references.CaptureRecord(
                    stem=stem,
                    program_sha256=sha,
                    status=OracleStatus.RUNTIME,
                    message="fixture program failed",
                    versions=ref.oracle.versions,
                    solids=None,
                    c2_step_data_sha256=pinned_step_hash,
                    export=Stage(status="unavailable", message="runtime"),
                    mesh=Stage(status="unavailable", message="runtime"),
                    cloud=Stage(status="unavailable", message="mesh unavailable"),
                )
            )
            continue
        assert ref.oracle.measures is not None
        solids = ref.oracle.measures.solids
        if stem in steps:
            step = references._artifact(bundle, "exports", stem, "step", steps[stem].encode())
            export: Stage[references.Artifact] = Stage(status="ok", payload=step)
        else:
            export = Stage(status="failed", message="fixture STEP export failed")
        if stem in cloud_stems:
            frame = _frame("r = None")
            geometry = frame["mesh"]["payload"]["solids"]
            geometry.extend(geometry * (solids - 1))
            frame["solids"] = solids
            parsed = parse_capture(_outcome(frame), "r = None", timeout=TIMEOUT)
            mesh = references._mesh_artifact(bundle, stem, parsed.mesh)
            cloud = references._cloud_artifact(bundle, stem, parsed.mesh)
        else:
            mesh = Stage(status="failed", message="fixture mesh export failed")
            cloud = Stage(status="unavailable", message="mesh failed")
        frozen.append(
            references.CaptureRecord(
                stem=stem,
                program_sha256=sha,
                status=OracleStatus.OK,
                message="",
                versions=ref.oracle.versions,
                solids=solids,
                c2_step_data_sha256=pinned_step_hash,
                step_data_sha256=pinned_step_hash if stem in steps else None,
                export=export,
                mesh=mesh,
                cloud=cloud,
            )
        )
    _write_replay_manifest(bundle, frozen)
    return bundle, c2, frozen


def _unit_step() -> str:
    box = Solid.box((0, 0, 0), (1, 1, 1))
    return box.model.write_step([box.body])


def test_replay_reads_verified_step_and_refuses_a_lost_piece(tmp_path: Path) -> None:
    unit = _unit_step()
    bundle, c2, _ = _replay_control(
        tmp_path, {"0": unit, "1": _native_step("two-cubes")}, {}, {"0"}
    )
    lost, kept = references.replay(bundle, c2, tmp_path / "replay", stems=("1", "0"))
    assert [row.capture.stem for row in (lost, kept)] == ["0", "1"]
    assert lost.target is not None
    assert lost.target.status is Status.OK
    assert lost.target.measures is not None
    assert lost.target.measures.solids == 1
    assert lost.expected_solids == 2
    assert lost.piece_count == "failed"
    assert lost.capture.cloud.status == "ok"
    assert not lost.admitted
    assert kept.target is not None
    assert kept.target.measures is not None
    assert kept.target.measures.solids == kept.expected_solids == 2
    assert kept.target.measures.volume == pytest.approx(2)
    assert kept.target.body_sha256
    assert kept.admitted
    assert kept.capture.cloud.status == "unavailable"
    diagnostics = json.loads((tmp_path / "replay/diagnostics.json").read_bytes())
    manifest = json.loads((bundle / "manifest.json").read_bytes())
    for field in ("licence", "licence_url", "attribution", "source", "config", "revision"):
        assert diagnostics[field] == manifest[field]
    assert diagnostics["versions"] == kept.target.versions.model_dump(mode="json")
    assert diagnostics["workers"] == 1
    assert diagnostics["jobs"]["0"]["target_seconds"] > 0


def test_unselected_capture_identity_is_checked_before_payloads(tmp_path: Path) -> None:
    bundle, c2, rows = _replay_control(tmp_path, {"0": _unit_step()}, {}, set())
    export = rows[0].export.payload
    assert export is not None
    (bundle / export.path).unlink()
    rows[-1] = rows[-1].model_copy(update={"revision": "different corpus revision"})
    _write_replay_manifest(bundle, rows)
    with pytest.raises(ValueError, match=f"{rows[-1].stem}: capture identity differs from C2"):
        references.replay(bundle, c2, tmp_path / "replay", stems=("0",))


@pytest.fixture(scope="module")
def provenance_control(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    path = tmp_path_factory.mktemp("provenance")
    bundle, c2, _ = _replay_control(path, {"1": _native_step("two-cubes")}, {}, {"1"})
    return bundle, c2


@pytest.mark.parametrize(
    ("location", "field"),
    [
        ("manifest", "version"),
        ("manifest", "source"),
        ("manifest", "config"),
        ("manifest", "revision"),
        ("manifest", "licence"),
        ("manifest", "licence_url"),
        ("manifest", "attribution"),
        ("recipe", "demo_revision"),
        ("recipe", "demo_sha256"),
        ("recipe", "numpy_version"),
        ("row", "source"),
        ("row", "config"),
        ("row", "revision"),
        ("row", "licence"),
        ("export", "licence"),
        ("mesh", "licence"),
        ("cloud", "licence"),
        ("quarantine", "licence"),
    ],
)
def test_replay_requires_explicit_capture_provenance(
    provenance_control: tuple[Path, Path], tmp_path: Path, location: str, field: str
) -> None:
    original, c2 = provenance_control
    raw = json.loads((original / "manifest.json").read_bytes())
    row = next(item for item in raw["rows"] if item["stem"] == "1")
    if location == "quarantine":
        row["quarantine"] = row["export"]["payload"]
        row["export"] = {
            "status": "failed",
            "message": "the STEP DATA hash differs from C2",
        }
        row["step_data_sha256"] = "0" * 64
    locations = {
        "manifest": raw,
        "recipe": raw["cloud_recipe"],
        "row": row,
        "export": row["export"].get("payload"),
        "mesh": row["mesh"]["payload"],
        "cloud": row["cloud"]["payload"]["artifact"],
        "quarantine": row["quarantine"],
    }
    del locations[location][field]
    (tmp_path / "manifest.json").write_text(json.dumps(raw))
    out = tmp_path / "replay"
    with pytest.raises(ValueError, match=rf"missing.*\b{field}\b"):
        references.replay(tmp_path, c2, out, stems=("0",))
    assert not out.exists()


@pytest.mark.parametrize(
    ("filename", "key"),
    [
        ("manifest.json", "programs_sha256"),
        ("programs.jsonl.gz", "revision"),
        ("oracle.jsonl.gz", "licence"),
        ("fidelity.json.gz", "source"),
    ],
)
def test_replay_refuses_duplicate_c2_provenance_keys(
    provenance_control: tuple[Path, Path], tmp_path: Path, filename: str, key: str
) -> None:
    bundle, original = provenance_control
    c2 = tmp_path / "c2"
    shutil.copytree(original, c2)
    path = c2 / filename
    compressed = path.suffix == ".gz"
    raw = gzip.decompress(path.read_bytes()) if compressed else path.read_bytes()
    field = f'"{key}":'.encode()
    assert field in raw
    # Keep the correct value last so a reader that accepts duplicates sees the pin.
    raw = raw.replace(field, field + b'"ambiguous", ' + field, 1)
    path.write_bytes(gzip.compress(raw, mtime=0) if compressed else raw)
    if filename == "programs.jsonl.gz":
        manifest_path = c2 / "manifest.json"
        manifest = json.loads(manifest_path.read_bytes())
        manifest["programs_sha256"] = _sha(raw)
        manifest_path.write_text(json.dumps(manifest))

    out = tmp_path / "replay"
    with pytest.raises(ValueError, match=f"duplicate JSON key {key}"):
        references.replay(bundle, c2, out, stems=("0",))
    assert not out.exists()


@pytest.mark.parametrize("problem", ["sample", "seed", "transform", "full STEP", "DATA", "pieces"])
def test_replay_refuses_changed_frozen_evidence(tmp_path: Path, problem: str) -> None:
    bundle, c2, rows = _replay_control(tmp_path, {"0": _unit_step()}, {}, {"0"})
    row = rows[0]
    assert row.stem == "0"
    raw = row.model_dump(mode="json")
    if problem == "full STEP":
        path = bundle / raw["export"]["payload"]["path"]
        path.write_bytes(gzip.compress(b"changed STEP"))
        match = "full hash"
    elif problem == "DATA":
        artifact = references._artifact(bundle, "exports", "0", "step", STEP.encode())
        raw["export"]["payload"] = artifact.model_dump(mode="json")
        match = "DATA hash"
    elif problem == "pieces":
        path = bundle / raw["mesh"]["payload"]["path"]
        mesh = json.loads(gzip.decompress(path.read_bytes()))
        mesh["solids"].pop()
        artifact = references._artifact(bundle, "meshes", "0", "json", json.dumps(mesh).encode())
        raw["mesh"]["payload"] = artifact.model_dump(mode="json")
        match = "piece count"
    else:
        cloud = raw["cloud"]["payload"]
        if problem == "sample":
            path = bundle / cloud["artifact"]["path"]
            payload = gzip.decompress(path.read_bytes())
            artifact = references._artifact(bundle, "clouds", "0", "f32", payload[:-1])
            cloud["artifact"] = artifact.model_dump(mode="json")
            match = "seeded sample"
        else:
            if problem == "seed":
                cloud["seed"] += 1
            else:
                cloud["transform"]["center_mm"][0] += 1
            match = "seed or transform"
    rows[0] = references.CaptureRecord.model_validate(raw)
    _write_replay_manifest(bundle, rows)
    with pytest.raises(ValueError, match=match):
        references.replay(bundle, c2, tmp_path / "replay", stems=("0",))


@pytest.fixture(scope="module")
def disputed_replay(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    path = tmp_path_factory.mktemp("disputed")
    single = {
        "volume": 1.0,
        "area": 6.0,
        "centroid": (0.5, 0.5, 0.5),
        "bounds": ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0)),
    }
    double = {
        "volume": 2.0,
        "area": 12.0,
        "centroid": (2.0, 0.5, 0.5),
        "bounds": ((0.0, 0.0, 0.0), (4.0, 1.0, 1.0)),
    }
    bundle, c2, _ = _replay_control(
        path,
        {"152": _unit_step(), "166": _native_step("two-cubes")},
        {"152": single, "166": double},
        set(),
    )
    return bundle, c2


def test_disputed_step_bodies_match_independent_box_figures(
    disputed_replay: tuple[Path, Path], tmp_path: Path
) -> None:
    bundle, c2 = disputed_replay
    rows = references.replay(bundle, c2, tmp_path / "replay", stems=("152", "166"))
    assert [row.expected_solids for row in rows] == [1, 2]
    assert [row.dispute.check for row in rows] == ["passed", "passed"]
    assert all(row.admitted for row in rows)


@pytest.mark.parametrize("stem", ["152", "166"])
@pytest.mark.parametrize("figure", ["volume", "area", "centroid", "bounds"])
@pytest.mark.parametrize("within", [True, False])
def test_disputed_whole_body_measures_at_adr_0005_boundaries(
    disputed_replay: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    stem: str,
    figure: str,
    within: bool,
) -> None:
    bundle, c2 = disputed_replay
    count = 1 if stem == "152" else 2
    volume = float(count)
    area = 6.0 * count
    length = 1.0 if count == 1 else 4.0
    centroid = (length / 2.0, 0.5, 0.5)
    bounds = ((0.0, 0.0, 0.0), (length, 1.0, 1.0))
    # Stay a few representable values either side after relative arithmetic.
    # For absolute bounds, hit the exact boundary and its next float.
    factor = 0.99999 if within else 1.00001
    if figure == "volume":
        volume *= 1 - factor * VOLUME_REL
    elif figure == "area":
        area *= 1 - factor * AREA_REL
    elif figure == "centroid":
        shift = math.sqrt(length * length + 2.0) * CENTROID_DIAG * factor
        centroid = (centroid[0] + shift, 0.5, 0.5)
    else:
        shift = BOUNDS_ABS if within else math.nextafter(BOUNDS_ABS, math.inf)
        bounds = ((shift, 0.0, 0.0), bounds[1])

    def measured(_sandbox: Sandbox, step: str, *, timeout: float) -> TargetResult:
        assert timeout == TIMEOUT
        return TargetResult(
            status=Status.OK,
            message="",
            refusal=None,
            body=BodyRef.of(b"fixture checked body"),
            measures=Measures(
                volume=volume,
                area=area,
                centroid=centroid,
                bounds=bounds,
                faces=6 * count,
                shells=count,
                solids=count,
                genus=0,
                face_kinds=(("plane", 6 * count),),
            ),
            violations=(),
            step_sha256=step_sha256(step),
            versions=Versions(arris="fixture", numpy="fixture", arris_gym="fixture"),
        )

    monkeypatch.setattr(Sandbox, "read_target", measured)
    (row,) = references.replay(
        bundle, c2, tmp_path / "replay", stems=(stem,), target_timeout=TIMEOUT
    )
    assert row.piece_count == "passed"
    assert row.dispute.check == ("passed" if within else "failed")
    assert row.admitted is within
    assert row.dispute.deltas is not None
    assert getattr(row.dispute.deltas, figure) > 0


def test_replay_counts_every_input_and_target_combination(tmp_path: Path) -> None:
    bundle, c2, captures = _replay_control(
        tmp_path, {"0": _native_step("two-cubes"), "1": _native_step("two-cubes")}, {}, {"0", "10"}
    )
    one, two = tmp_path / "replay-one", tmp_path / "replay-two"
    stems = ("0", "1", "10", "100")
    assert (
        references.main(
            [
                "replay",
                "--bundle",
                str(bundle),
                "--c2",
                str(c2),
                "--out",
                str(one),
                "--stem",
                "10",
                "--stem",
                "100",
                "--stem",
                "0",
                "--stem",
                "1",
            ]
        )
        == 0
    )
    _write_replay_manifest(bundle, captures[::-1])
    references.replay(bundle, c2, two, stems=stems[::-1])
    for filename in ("rows.jsonl", "summary.json"):
        assert (one / filename).read_bytes() == (two / filename).read_bytes()

    encoded_rows = (one / "rows.jsonl").read_bytes()
    rows = [json.loads(line) for line in encoded_rows.splitlines()]
    assert [row["capture"]["stem"] for row in rows] == list(stems)
    assert [(row["input_usable"], row["target_admitted"]) for row in rows] == [
        (True, True),
        (False, True),
        (True, False),
        (False, False),
    ]
    summary = json.loads((one / "summary.json").read_bytes())
    assert summary["admitted_targets"] == summary["usable_inputs"] == 2
    assert summary["both"] == summary["neither"] == 1
    assert summary["records"] == 4
    assert summary["corpus_programs"] == 968
    assert summary["export"] == {"ok": 2, "failed": 1, "unavailable": 1}
    assert summary["mesh"] == {"ok": 2, "failed": 1, "unavailable": 1}
    assert summary["cloud"] == {"ok": 2, "unavailable": 2}
    assert summary["target"] == {"ok": 2, "unavailable": 2}
    assert summary["piece_count"] == {"passed": 2, "unavailable": 2}
    assert summary["dispute"] == {"not_applicable": 4}
    assert summary["rows_sha256"] == _sha(encoded_rows)
    digest = summary.pop("digest")
    assert digest == _sha(
        json.dumps(summary, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    )
    assert all(row["capture"]["licence"] == cadrecode.LICENCE for row in rows)
    assert all(len(row["target"]["body_sha256"]) == 64 for row in rows[:2])


@pytest.mark.parametrize("filename", ["rows.jsonl", "summary.json"])
def test_replay_canonical_files_exclude_the_gym_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, filename: str
) -> None:
    bundle, c2, _ = _replay_control(tmp_path, {"0": _native_step("two-cubes")}, {}, set())
    one, two = tmp_path / "replay-one", tmp_path / "replay-two"
    versions = Versions(arris="arris-pin", numpy="numpy-pin", arris_gym="gym-dev")
    monkeypatch.setattr(references, "current_versions", lambda: versions)
    monkeypatch.setattr(_run, "current_versions", lambda: versions)
    references.replay(bundle, c2, one, stems=("0",))
    versions = versions.model_copy(update={"arris_gym": "gym-release"})
    references.replay(bundle, c2, two, stems=("0",))

    for output, gym in ((one, "gym-dev"), (two, "gym-release")):
        diagnostics = json.loads((output / "diagnostics.json").read_bytes())
        assert diagnostics["versions"]["arris_gym"] == gym
    assert (one / filename).read_bytes() == (two / filename).read_bytes()
    row = json.loads((two / "rows.jsonl").read_bytes())
    summary = json.loads((two / "summary.json").read_bytes())
    assert (
        row["target"]["versions"]
        == summary["versions"]
        == {
            "arris": "arris-pin",
            "numpy": "numpy-pin",
        }
    )


def test_pinned_replay_covers_every_frozen_reference() -> None:
    bundle = C2.parents[1] / "cadrecode-references"
    profile = json.loads((bundle / "local-profile.json").read_bytes())
    manifest_bytes = (bundle / "manifest.json").read_bytes()
    row_bytes = (bundle / "replay/rows.jsonl").read_bytes()
    summary_bytes = (bundle / "replay/summary.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    rows = [json.loads(line) for line in row_bytes.splitlines()]
    summary = json.loads(summary_bytes)

    for field in ("licence", "licence_url", "attribution", "source", "config", "revision"):
        assert profile[field] == manifest[field]
    profile_versions = Versions.model_validate(profile["versions"])
    assert profile_versions.model_dump(exclude={"arris_gym"}) == summary["versions"]
    assert _sha(manifest_bytes) == profile["manifest_sha256"]
    assert _sha(row_bytes) == summary["rows_sha256"] == profile["rows_sha256"]
    assert _sha(summary_bytes) == profile["summary_sha256"]
    assert summary["digest"] == profile["replay_digest"]
    assert len(rows) == summary["records"] == manifest["corpus_programs"] == 968
    assert [row["capture"] for row in rows] == manifest["rows"]
    assert summary["target"].get(Status.TIMEOUT.value, 0) == 0
    assert all(
        row["target"] is None or row["target"]["status"] != Status.TIMEOUT.value for row in rows
    )


@pytest.mark.parametrize(
    "problem", ["missing", "extra", "duplicate", "corrupt", "duplicate key", "prerequisite"]
)
def test_replay_rejects_bad_unselected_capture_records(tmp_path: Path, problem: str) -> None:
    bundle, c2, captures = _replay_control(tmp_path, {}, {}, set())
    path = bundle / "manifest.json"
    raw = json.loads(path.read_bytes())
    extra = {**raw["rows"][-1], "stem": "99999"}
    if problem == "missing":
        raw["rows"].pop()
    elif problem == "extra":
        raw["rows"].append(extra)
    elif problem == "duplicate":
        raw["rows"].append(raw["rows"][-1])
    elif problem == "corrupt":
        raw["rows"][-1]["cloud"]["status"] = "ok"
    elif problem == "prerequisite":
        raw["rows"][-1]["cloud"]["status"] = "failed"
    captured_json = json.dumps(raw)
    if problem == "duplicate key":
        captured_json = '{"version": 2,' + captured_json[1:]
    path.write_text(captured_json)
    out = tmp_path / "replay"
    messages = {
        "corrupt": "only a successful stage has a payload",
        "duplicate key": "duplicate JSON key version",
        "prerequisite": "cloud sampling requires a complete mesh",
    }
    match = messages.get(problem, problem)
    with pytest.raises(ValueError, match=match):
        references.replay(bundle, c2, out, stems=(captures[0].stem,))
    assert not out.exists()


@pytest.fixture(scope="module")
def paired_worker() -> Iterator[oracle_run.OracleZygote]:
    with Zygote() as zygote, oracle_run.OracleZygote(zygote, reference_spec()) as oracle:
        # Start once so the timing property measures the child, not the import.
        oracle.run("", timeout=TIMEOUT)
        yield oracle


@pytest.mark.oracle
def test_translated_solids_keep_all_world_triangles_and_outward_normals(
    paired_worker: oracle_run.OracleZygote,
) -> None:
    result = parse_capture(paired_worker.run(BOXES, timeout=TIMEOUT), BOXES, timeout=TIMEOUT)
    assert result.export.payload is not None
    assert result.mesh.payload is not None, result.mesh.message
    assert result.solids == 2
    expected = [((0, 0, 0), (2, 3, 5), 30), ((17, -19, 23), (24, -8, 36), 1001)]
    for solid, (lo, hi, volume) in zip(result.mesh.payload.solids, expected, strict=True):
        assert len(solid.faces) == 6
        assert sum(len(face.triangles) for face in solid.faces) == 12
        vertices = np.concatenate([np.asarray(face.vertices) for face in solid.faces])
        assert tuple(vertices.min(axis=0)) == lo
        assert tuple(vertices.max(axis=0)) == hi
        center = (np.array(lo) + hi) / 2
        signed_volume = 0.0
        for face in solid.faces:
            a, b, c = np.asarray(face.vertices)[np.asarray(face.triangles)].transpose(1, 0, 2)
            normals = np.cross(b - a, c - a)
            assert np.all(np.sum(normals * (a - center), axis=1) > 0)
            signed_volume += float(np.sum(a * np.cross(b, c)) / 6)
        assert signed_volume == volume


@pytest.mark.oracle
@pytest.mark.parametrize(
    ("command", "failed", "passes"),
    [
        (
            "from OCP.STEPControl import STEPControl_Writer\nSTEPControl_Writer.WriteStream = fail",
            "export",
            "mesh",
        ),
        ("cq.Shape.mesh = fail", "mesh", "export"),
    ],
)
def test_one_native_export_error_leaves_the_other_payload(
    paired_worker: oracle_run.OracleZygote,
    command: str,
    failed: str,
    passes: str,
) -> None:
    program = BOXES + "def fail(*args): raise ValueError('injected capture failure')\n" + command
    result = parse_capture(paired_worker.run(program, timeout=TIMEOUT), program, timeout=TIMEOUT)
    assert result.status is OracleStatus.OK, result.message
    assert getattr(result, failed).message == "ValueError: injected capture failure"
    assert getattr(result, failed).payload is None
    assert getattr(result, passes).status == "ok"


@pytest.mark.oracle
@given(program=st.one_of(st.text(), st.just("while True: pass"), st.just(BOXES)))
@settings(max_examples=30, deadline=None)
def test_arbitrary_text_gets_one_bounded_worker_outcome(
    paired_worker: oracle_run.OracleZygote,
    program: str,
) -> None:
    timeout = LOOP_TIMEOUT if program == "while True: pass" else TIMEOUT
    start = time.monotonic()
    outcome = paired_worker.run(program, timeout=timeout)
    result = parse_capture(outcome, program, timeout=timeout)
    assert time.monotonic() - start < timeout + LOOP_BOUND
    assert result.program_sha256 == program_sha256(program)
    assert outcome.ending is not None
    if program == "while True: pass":
        assert result.status is OracleStatus.TIMEOUT
    elif program == BOXES:
        assert result.status is OracleStatus.OK
    else:
        assert result.status in (
            OracleStatus.SYNTAX,
            OracleStatus.RUNTIME,
            OracleStatus.NO_RESULT,
            OracleStatus.OK,
        )
