"""Compound STEP controls for the pinned upstream export, render and grade."""

from __future__ import annotations

import gzip
import json
import os
import struct
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from arris_gym.sandbox._target import step_sha256
from benchcad._bundle import _ORACLE_LOCK, _UPSTREAM_COMMIT, _sha
from benchcad._compound_upstream import _MeshTrace, _ScoreTrace, _trace_render, _trace_score
from benchcad.compound_targets import (
    _BALL_KNOB,
    _C2_ORACLE,
    _CONTROLS,
    _HINGE,
)
from benchcad.vision2code import Upstream, open_upstream

_BOX_PARTS = {
    "box-small": (((0, 0, 0), (1, 1, 1)), 1.0),
    "box-large": (((4, 0, 0), (7, 2, 2)), 12.0),
    "box-occurrence": (((4, -2, 3), (7, 0, 5)), 12.0),
}
_BOX_CASES = {
    "boxes": (((0, 0, 0), (7, 2, 2)), ("box-small", "box-large")),
    "box-occurrence": (((0, -2, 0), (7, 1, 5)), ("box-small", "box-occurrence")),
    "box-small": (_BOX_PARTS["box-small"][0], ("box-small",)),
    "box-large": (_BOX_PARTS["box-large"][0], ("box-large",)),
}
_EXPECTED_GRADES = {
    "both": ("boxes", "boxes", 1.0),
    "omit-large": ("boxes", "box-small", 0.0404),
    "omit-small": ("boxes", "box-large", 0.0924),
    "placed": ("boxes", "box-occurrence", 0.1017),
    _BALL_KNOB: (_BALL_KNOB, _BALL_KNOB, 1.0),
    _HINGE: (_HINGE, _HINGE, 0.0),
}


@pytest.fixture(scope="module")
def evidence() -> dict[str, Any]:
    result = json.loads((_CONTROLS / "evidence.json").read_bytes())
    assert isinstance(result, dict)
    return result


@pytest.fixture(scope="module")
def upstream() -> Iterator[Upstream]:
    path = os.environ.get("BENCHCAD_CHECKOUT")
    if path is None:
        pytest.skip("set BENCHCAD_CHECKOUT to the pinned upstream checkout")
    with open_upstream(Path(path)) as helper:
        yield helper


def _step(stem: str) -> bytes:
    return gzip.decompress((_CONTROLS / f"{stem}.step.gz").read_bytes())


def _png_size(png: bytes) -> tuple[int, int]:
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", png[16:24])
    return width, height


def _render_mesh(evidence: dict[str, Any], stem: str) -> _MeshTrace:
    return _MeshTrace.model_validate_json(json.dumps(evidence["exports"][stem]["render_mesh"]))


def test_frozen_inputs_and_corpus_attribution(evidence: dict[str, Any]) -> None:
    assert evidence["upstream_commit"] == _UPSTREAM_COMMIT
    assert evidence["oracle_lock_sha256"] == _sha(_ORACLE_LOCK.read_bytes())
    exports = evidence["exports"]
    assert exports.keys() == _BOX_CASES.keys() | {_BALL_KNOB, _HINGE}
    for stem, export in exports.items():
        program = (_CONTROLS / f"{stem}.py").read_bytes()
        step = _step(stem)
        png = (_CONTROLS / f"{stem}.png").read_bytes()
        assert export["provenance"]["program_sha256"] == _sha(program)
        assert export["file_sha256"] == _sha(step)
        assert export["step_sha256"] == step_sha256(step.decode())
        assert export["render_sha256"] == _sha(png)
        assert _png_size(png) == (524, 524)
    # The translated large box was exported as an occurrence of a local solid.
    placed = _step("box-occurrence")
    assert b"NEXT_ASSEMBLY_USAGE_OCCURRENCE(" in placed
    assert b"CARTESIAN_POINT('',(4.,-2.,3.))" in placed

    count = 0
    with gzip.open(_C2_ORACLE, "rt", encoding="utf-8") as rows:
        for line in rows:
            row = json.loads(line)
            stem = row["stem"]
            if stem not in (_BALL_KNOB, _HINGE):
                continue
            count += 1
            provenance = exports[stem]["provenance"]
            report = row["report"]
            measures = report["measures"]
            assert provenance == {
                "family": row["family"],
                "licence": row["licence"],
                "revision": row["revision"],
                "source": "BenchCAD/BenchCAD",
                "program_sha256": report["program_sha256"],
                "oracle_step_sha256": report["step_sha256"],
                "oracle_pieces": measures["solids"],
            }
            assert provenance["oracle_step_sha256"] != exports[stem]["step_sha256"]
            mesh = _render_mesh(evidence, stem)
            assert len(mesh.pieces) == measures["solids"]
            bounds = [
                [min(piece.bounds[0][axis] for piece in mesh.pieces) for axis in range(3)],
                [max(piece.bounds[1][axis] for piece in mesh.pieces) for axis in range(3)],
            ]
            # Compare at the control record's six decimal places.
            assert bounds == [[round(x, 6) for x in corner] for corner in measures["bounds"]]
            rounding = len(mesh.pieces) * 0.5e-6
            assert sum(piece.volume for piece in mesh.pieces) == pytest.approx(
                measures["volume"], abs=rounding, rel=0
            )
    assert count == 2


def test_frozen_meshes_cover_each_piece_and_grade_omissions(evidence: dict[str, Any]) -> None:
    for stem, (bounds, parts) in _BOX_CASES.items():
        mesh = _render_mesh(evidence, stem)
        assert mesh.mesh_bounds == bounds
        assert [(part.bounds, part.volume) for part in mesh.pieces] == [
            _BOX_PARTS[name] for name in parts
        ]
        assert [piece.triangles for piece in mesh.pieces] == [12] * len(parts)

    for stem in evidence["exports"]:
        mesh = _render_mesh(evidence, stem)
        assert mesh.imported_roots == 1
        assert mesh.unmatched_triangles == 0
        assert mesh.triangles == sum(piece.triangles for piece in mesh.pieces)
        assert all(piece.triangles == piece.matched_triangles > 0 for piece in mesh.pieces)

    scores = evidence["scores"]
    assert scores.keys() == _EXPECTED_GRADES.keys()
    for case, (target, candidate, iou) in _EXPECTED_GRADES.items():
        came_from = scores[case]
        assert (came_from["target"], came_from["candidate"], came_from["iou"]) == (
            target,
            candidate,
            iou,
        )
        target_mesh, candidate_mesh = came_from["meshes"]
        assert target_mesh == evidence["exports"][target]["render_mesh"]
        assert candidate_mesh == evidence["exports"][candidate]["render_mesh"] | {
            "input": "candidate.step"
        }
        expected_failure = {"stage": "voxelization", "type": "MemoryError"}
        assert came_from["failure"] == (expected_failure if case == _HINGE else None)


@pytest.mark.oracle
@pytest.mark.external
@pytest.mark.parametrize("stem", [*_BOX_CASES, _BALL_KNOB, _HINGE])
def test_upstream_exports_and_renders_all_control_pieces(
    upstream: Upstream, evidence: dict[str, Any], stem: str
) -> None:
    program = (_CONTROLS / f"{stem}.py").read_bytes()
    fresh_step = upstream.export(program)
    assert step_sha256(fresh_step.decode()) == evidence["exports"][stem]["step_sha256"]
    mesh, png = _trace_render(upstream, _step(stem))
    assert mesh == _render_mesh(evidence, stem)
    assert _png_size(png) == (524, 524)


@pytest.mark.oracle
@pytest.mark.external
@pytest.mark.parametrize("case", list(_EXPECTED_GRADES))
def test_upstream_grades_the_frozen_step_bytes(
    upstream: Upstream, evidence: dict[str, Any], case: str
) -> None:
    score = evidence["scores"][case]
    target, candidate = _step(score["target"]), _step(score["candidate"])
    expected = _ScoreTrace.model_validate_json(
        json.dumps({key: score[key] for key in ("iou", "meshes", "failure")})
    )
    assert _trace_score(upstream, target, candidate) == expected


@pytest.mark.oracle
@pytest.mark.external
def test_ordinary_grader_reports_the_hinge_voxelization_failure(upstream: Upstream) -> None:
    frozen = _step(_HINGE)
    # The trace does not introduce the failure.
    assert upstream._call("score", **{"target.step": frozen, "candidate.step": frozen}) == b"0.0"


@pytest.mark.oracle
@pytest.mark.external
@pytest.mark.xfail(
    reason="pinned upstream voxelization of the compound hinge exceeds ADR-0032's limit",
    raises=AssertionError,
    strict=True,
)
def test_upstream_compound_hinge_identity(upstream: Upstream) -> None:
    """The reduced hinge has unit normalized voxel IoU against identical STEP bytes."""
    fixture = _CONTROLS.parents[1] / "regression" / "benchcad-voxelization-compound-hinge"
    step = upstream.export((fixture / "oracle.py").read_bytes())
    score = upstream._call("score", **{"target.step": step, "candidate.step": step})
    assert json.loads(score) == 1.0
