"""Verify the frozen 827-target capture against C2 and its mesh evidence."""

from __future__ import annotations

import gzip
import json
import os
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

import pytest

from arris_gym.fidelity import FidelityTable, OracleStatus
from benchcad._bundle import _sha
from benchcad._compound_audit import _CaptureAudit
from benchcad._compound_capture import (
    _FIDELITY_DIGEST,
    _ORACLE_REPORTS_SHA256,
    _PROGRAM_INDEX_SHA256,
    _CompoundManifest,
    _OracleEntry,
    _pinned_payload,
    _program_index,
    _read_export,
)
from benchcad._compound_upstream import _MeshTrace
from benchcad.compound_targets import _C2_ORACLE, _CONTROLS
from benchcad.vision2code import Upstream, _JobError, open_upstream

_BUNDLE = _CONTROLS.parent
_MISSING_TRACES = {
    "torsion_spring_006056_s20260505",
    "torsion_spring_006241_s20260505",
    "torsion_spring_010743_s20260505",
    "torsion_spring_013294_s20260505",
    "torsion_spring_015351_s20260505",
    "torsion_spring_018707_s20260505",
    "worm_screw_014874_s20260505",
}
_REUSED_FACES = {
    "worm_screw_012486_s20260505": (5614, 592),
    "worm_screw_016605_s20260505": (6284, 524),
}
_MISSING_FACE_CONTROLS = [
    "torsion_spring_015351_s20260505",
    "worm_screw_014874_s20260505",
]


@pytest.fixture(scope="module")
def manifest() -> _CompoundManifest:
    return _CompoundManifest.model_validate_json((_BUNDLE / "manifest.json").read_bytes())


@pytest.fixture(scope="module")
def audit() -> _CaptureAudit:
    return _CaptureAudit.model_validate_json((_BUNDLE / "capture-audit.json").read_bytes())


def test_frozen_c2_compound_join(manifest: _CompoundManifest) -> None:
    table = FidelityTable.from_json(
        gzip.decompress(_C2_ORACLE.with_name("fidelity.json.gz").read_bytes()).decode()
    )
    assert manifest.fidelity_digest == _FIDELITY_DIGEST
    assert table.digest == "555e8ec415fea99cc1e9d6a3cd8521fe095fd2a153fbf8764aca273bc9ca2ec8"
    fidelity = {entry.name: entry.row for entry in table.entries}
    metadata = _program_index(
        _pinned_payload(_C2_ORACLE.with_name("programs.jsonl.gz"), _PROGRAM_INDEX_SHA256)
    )
    reports = [
        _OracleEntry.model_validate_json(line)
        for line in _pinned_payload(_C2_ORACLE, _ORACLE_REPORTS_SHA256).splitlines()
    ]
    assert len(reports) == len(metadata) == table.programs == manifest.corpus_programs == 17_900
    successful = [item for item in reports if item.report.status is OracleStatus.OK]
    assert len(successful) == manifest.oracle_successes == 17_568
    compounds = {
        row.stem: row
        for row in successful
        if row.report.measures and row.report.measures.solids > 1
    }
    assert [row.reference.record_id for row in manifest.rows] == sorted(compounds)
    assert len(compounds) == 827
    assert Counter(row.reference.family for row in manifest.rows) == {
        "ball_knob": 231,
        "bucket": 58,
        "dog_bone": 2,
        "flat_link": 4,
        "gridfinity_bin": 1,
        "hinge": 220,
        "hollow_tube": 6,
        "impeller": 74,
        "knob": 11,
        "spur_gear": 9,
        "torsion_spring": 125,
        "torus_link": 80,
        "worm_screw": 6,
    }
    assert Counter(row.reference.fidelity_outcome for row in manifest.rows) == {
        "agree": 674,
        "disagree": 153,
    }
    for row in manifest.rows:
        ref = row.reference
        stem = ref.record_id
        oracle = compounds[stem]
        assert ref.family == metadata[stem].family == oracle.family
        assert ref.program_sha256 == metadata[stem].program_sha256 == oracle.report.program_sha256
        assert ref.program_sha256 == fidelity[stem].program_sha256
        assert ref.oracle_step_sha256 == oracle.report.step_sha256
        assert ref.oracle_measures == oracle.report.measures
        assert ref.fidelity_outcome == fidelity[stem].outcome.value


def _check_mesh(mesh: _MeshTrace, solid_count: int) -> None:
    assert len(mesh.pieces) == solid_count
    assert mesh.unmatched_triangles == 0
    assert sum(piece.triangles for piece in mesh.pieces) == mesh.triangles
    assert all(0 < piece.triangles == piece.matched_triangles for piece in mesh.pieces)


def test_frozen_exports_preserve_mesh_inputs_and_keep_failures(
    manifest: _CompoundManifest, audit: _CaptureAudit
) -> None:
    assert audit.manifest_sha256 == _sha((_BUNDLE / "manifest.json").read_bytes())
    assert set(audit.ordinary_jobs) == _MISSING_TRACES
    assert set(audit.existing_face_traces) == set(_REUSED_FACES)
    seen = set()
    outcomes: Counter[str] = Counter()
    for row in manifest.rows:
        ref = row.reference
        stem = ref.record_id
        assert row.export is not None
        assert _read_export(_BUNDLE, stem, row.export)
        seen.add(f"{stem}.step.gz")
        if stem in _MISSING_TRACES:
            assert row.failures == {"render": "crash", "grade": "crash"}
            assert row.grade is None
            assert row.render is None
            ordinary = audit.ordinary_jobs[stem]
            assert len(ordinary.transferred_pieces) == ref.oracle_measures.solids
            assert ordinary.render_exit == "crash"
            assert ordinary.trace_grade_exit == "crash"
            assert ordinary.iou == 0
            outcomes["mesh_evidence_missing"] += 1
            continue
        assert not row.failures
        assert row.render is not None
        assert row.grade is not None
        mesh = row.render.mesh
        target, candidate = row.grade.meshes
        assert mesh == target
        assert target.model_copy(update={"input": "candidate.step"}) == candidate
        if stem in _REUSED_FACES:
            assert mesh.unmatched_triangles > 0
            faces = audit.existing_face_traces[stem]
            mesh = faces.render
            assert mesh == faces.grade.meshes[0]
            assert mesh.model_copy(update={"input": "candidate.step"}) == faces.grade.meshes[1]
            assert mesh.mesh_bounds == row.render.mesh.mesh_bounds
            assert mesh.triangles == row.render.mesh.triangles
            assert tuple(piece.triangles for piece in mesh.pieces) == _REUSED_FACES[stem]
            assert faces.grade.failure == row.grade.failure
            assert faces.grade.iou == row.grade.iou
        _check_mesh(mesh, ref.oracle_measures.solids)
        if row.grade.failure is None:
            assert row.grade.iou == 1
            outcomes["self_iou_1"] += 1
        else:
            assert row.grade.failure.stage == "voxelization"
            assert row.grade.failure.type == "MemoryError"
            assert row.grade.iou == 0
            outcomes["voxelization_memory_error"] += 1
    assert outcomes == {
        "mesh_evidence_missing": 7,
        "self_iou_1": 643,
        "voxelization_memory_error": 177,
    }
    assert seen == {path.name for path in (_BUNDLE / "exports").iterdir()}


@pytest.fixture(scope="module")
def upstream() -> Iterator[Upstream]:
    checkout = os.environ.get("BENCHCAD_CHECKOUT")
    if checkout is None:
        pytest.skip("set BENCHCAD_CHECKOUT to the pinned upstream checkout")
    with open_upstream(Path(checkout)) as helper:
        yield helper


@pytest.mark.oracle
@pytest.mark.external
@pytest.mark.parametrize("stem", _MISSING_FACE_CONTROLS)
@pytest.mark.xfail(
    reason="CadQuery has no triangulation for a face of the exported solid",
    raises=_JobError,
    strict=True,
)
def test_upstream_renders_the_complete_transferred_shape(
    upstream: Upstream, manifest: _CompoundManifest, stem: str
) -> None:
    """Every face in the transferred compound can be tessellated for the render."""
    row = next(item for item in manifest.rows if item.reference.record_id == stem)
    assert row.export is not None
    assert upstream.render(_read_export(_BUNDLE, stem, row.export)).startswith(b"\x89PNG\r\n\x1a\n")


@pytest.mark.oracle
@pytest.mark.external
@pytest.mark.parametrize("stem", _MISSING_FACE_CONTROLS)
@pytest.mark.xfail(
    reason="the pinned grader returns zero when CadQuery cannot triangulate a face",
    raises=AssertionError,
    strict=True,
)
def test_upstream_scores_the_complete_transferred_shape(
    upstream: Upstream, manifest: _CompoundManifest, stem: str
) -> None:
    """An identical frozen target and candidate give unit normalized voxel IoU."""
    row = next(item for item in manifest.rows if item.reference.record_id == stem)
    assert row.export is not None
    step = _read_export(_BUNDLE, stem, row.export)
    assert json.loads(upstream._call("score", **{"target.step": step, "candidate.step": step})) == 1
