"""Checked prediction meshes through the isolated CAD-Recode oracle path."""

from __future__ import annotations

import hashlib
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import cadrecode_model as model
import oracle_run
from _cadrecode_capture import (
    PredictionMeshCapture,
    ReferenceMesh,
    parse_prediction_mesh,
    prediction_mesh_spec,
)
from arris_gym.fidelity import OracleStatus, program_sha256
from arris_gym.sandbox._zygote import Zygote

_FIXTURES = Path(__file__).parent / "fixtures"
_BUNDLE = _FIXTURES / "cadrecode-references"
_C2 = _FIXTURES / "c2" / "cadrecode"
_PREDICTIONS = _FIXTURES / "cadrecode-model" / "predictions"
_COMPOUND = """
import cadquery as cq
a = cq.Workplane(obj=cq.Solid.makeBox(2, 3, 5, cq.Vector(0, 0, 0)))
b = cq.Workplane(obj=cq.Solid.makeBox(7, 11, 13, cq.Vector(17, -19, 23)))
result = a.union(b)
"""
_TIMEOUT = 2.0


@pytest.fixture(scope="module")
def prediction_worker() -> Iterator[oracle_run.OracleZygote]:
    with Zygote() as zygote, oracle_run.OracleZygote(zygote, prediction_mesh_spec()) as oracle:
        yield oracle


def _run(worker: oracle_run.OracleZygote, program: str) -> PredictionMeshCapture[ReferenceMesh]:
    return parse_prediction_mesh(worker.run(program, timeout=_TIMEOUT), program, timeout=_TIMEOUT)


@pytest.mark.oracle
def test_checked_compound_keeps_all_pieces_and_world_placement(
    prediction_worker: oracle_run.OracleZygote,
) -> None:
    result = _run(prediction_worker, _COMPOUND)
    assert result.status is OracleStatus.OK, result.message
    assert result.solids == 2
    assert result.mesh.payload is not None, result.mesh.message
    expected = [((0, 0, 0), (2, 3, 5), 30), ((17, -19, 23), (24, -8, 36), 1001)]
    for solid, (lo, hi, volume) in zip(result.mesh.payload.solids, expected, strict=True):
        assert len(solid.faces) == 6
        triangles = np.concatenate(
            [np.asarray(face.vertices)[np.asarray(face.triangles)] for face in solid.faces]
        )
        assert len(triangles) == 12
        assert tuple(triangles.min(axis=(0, 1))) == lo
        assert tuple(triangles.max(axis=(0, 1))) == hi
        a, b, c = np.moveaxis(triangles, 1, 0)
        assert np.sum(a * np.cross(b, c)) / 6 == volume
    assert _run(prediction_worker, _COMPOUND) == result


@pytest.mark.oracle
def test_oracle_retains_native_failures_and_recovers_from_worker_death(
    prediction_worker: oracle_run.OracleZygote,
) -> None:
    malformed = _run(prediction_worker, "result = (")
    assert malformed.status is OracleStatus.SYNTAX
    assert malformed.message.startswith("SyntaxError:")
    assert malformed.mesh.status == "unavailable"
    empty = _run(prediction_worker, "import cadquery as cq\nresult = cq.Compound.makeCompound([])")
    assert empty.status is OracleStatus.NO_RESULT, empty.message
    died = _run(prediction_worker, "import os\nos._exit(7)")
    assert died.status is OracleStatus.CRASH
    assert died.mesh.status == "unavailable"
    assert _run(prediction_worker, _COMPOUND).status is OracleStatus.OK


@pytest.mark.oracle
def test_brep_checker_and_tessellation_have_independent_outcomes(
    prediction_worker: oracle_run.OracleZygote,
) -> None:
    open_solid = """
import cadquery as cq
from OCP.BRep import BRep_Builder
from OCP.TopoDS import TopoDS_Shell, TopoDS_Solid

box = cq.Solid.makeBox(2, 3, 5)
builder = BRep_Builder()
shell = TopoDS_Shell()
builder.MakeShell(shell)
builder.Add(shell, box.Faces()[0].wrapped)
solid = TopoDS_Solid()
builder.MakeSolid(solid)
builder.Add(solid, shell)
result = cq.Shape.cast(solid)
"""
    invalid = _run(prediction_worker, open_solid)
    assert invalid.status is OracleStatus.INVALID, invalid.message
    assert invalid.mesh.status == "ok", invalid.mesh.message

    failed_mesh = _run(
        prediction_worker,
        _COMPOUND
        + "\ndef fail(*args): raise ValueError('injected mesh failure')\ncq.Shape.mesh = fail",
    )
    assert failed_mesh.status is OracleStatus.OK
    assert failed_mesh.mesh.status == "failed"
    assert failed_mesh.mesh.message == "ValueError: injected mesh failure"


@pytest.mark.oracle
@given(program=st.text())
@settings(max_examples=30, deadline=None)
def test_arbitrary_text_produces_a_typed_oracle_outcome(
    prediction_worker: oracle_run.OracleZygote, program: str
) -> None:
    result = _run(prediction_worker, program)
    assert result.program_sha256 == program_sha256(program)
    assert isinstance(result.status, OracleStatus)
    assert (result.mesh.status != "unavailable") is (
        result.status in (OracleStatus.OK, OracleStatus.INVALID)
    )


@pytest.mark.oracle
def test_mesh_command_freezes_checked_and_missing_predictions(tmp_path: Path) -> None:
    args = [
        "mesh",
        "--bundle",
        str(_BUNDLE),
        "--c2",
        str(_C2),
        "--predictions",
        str(_PREDICTIONS),
        "--out",
        str(tmp_path),
        "--stem",
        "900",
        "--stem",
        "103",
    ]
    assert model.main(args) == 0
    data = (tmp_path / "manifest.json").read_bytes()
    pins, _, captures, predictions = model._verified_predictions(_BUNDLE, _C2, _PREDICTIONS)
    rows = model._read_meshes(tmp_path, pins, predictions, captures, expected=("900", "103"))
    assert list(rows) == ["103", "900"]
    assert rows["103"].capture_status == "truncated"
    assert rows["103"].oracle is None
    checked = rows["900"].oracle
    assert checked is not None
    assert checked.status is OracleStatus.OK, checked.message
    assert checked.mesh.payload is not None, checked.mesh.message
    prediction_digest = hashlib.sha256((_PREDICTIONS / "manifest.json").read_bytes()).hexdigest()
    assert (
        model.MeshManifest.model_validate_json(data).prediction_manifest_sha256 == prediction_digest
    )

    grade = model.grade_mesh_row(_BUNDLE, tmp_path, captures["900"], rows["900"])
    assert grade.prediction_mesh_sha256 == checked.mesh.payload.sha256
    assert grade.reference_mesh_sha256 == rows["900"].reference_mesh_sha256
    assert grade.chamfer.status == "ok", grade.chamfer.message
    assert grade == model.grade_mesh_row(_BUNDLE, tmp_path, captures["900"], rows["900"])
    missing = model.grade_mesh_row(_BUNDLE, tmp_path, captures["103"], rows["103"])
    assert missing.iou.status == missing.chamfer.status == "unavailable"
