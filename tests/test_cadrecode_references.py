"""Offline and isolated-worker controls for the CAD-Recode capture."""

from __future__ import annotations

import gzip
import hashlib
import json
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import cadrecode_references as references
import oracle_run
from _cadrecode_capture import parse_capture, reference_spec
from _cadrecode_sampling import cloud_seed
from arris_gym.census import cadrecode
from arris_gym.fidelity import FidelityTable, OracleStatus, fidelity_table, program_sha256
from arris_gym.sandbox._exec import ExecSpec
from arris_gym.sandbox._isolate import Ending, EndKind
from arris_gym.sandbox._target import step_sha256
from arris_gym.sandbox._zygote import Outcome, Zygote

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
