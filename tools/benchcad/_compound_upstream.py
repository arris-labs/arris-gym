"""Observe the pinned BenchCAD render and grade inputs in isolated jobs."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, TypeAdapter

from benchcad._bundle import _Frozen
from benchcad.vision2code import Upstream

type _Point = tuple[float, float, float]
type _Bounds = tuple[_Point, _Point]


class _PieceTrace(_Frozen):
    bounds: _Bounds
    volume: float
    triangles: int = Field(ge=0)
    matched_triangles: int = Field(ge=0)


class _MeshTrace(_Frozen):
    input: Literal["target.step", "candidate.step"]
    imported_roots: int = Field(ge=1)
    mesh_bounds: _Bounds
    triangles: int = Field(gt=0)
    unmatched_triangles: int = Field(ge=0)
    pieces: tuple[_PieceTrace, ...]


class _GradeFailure(_Frozen):
    stage: Literal["voxelization"]
    type: str


class _ScoreTrace(_Frozen):
    iou: float = Field(ge=0, le=1)
    meshes: tuple[_MeshTrace, ...]
    failure: _GradeFailure | None


_RENDER_MESH = TypeAdapter(tuple[_MeshTrace])


def _trace_render(upstream: Upstream, step: bytes) -> tuple[_MeshTrace, bytes]:
    trace, _, png = upstream._call("trace-render", **{"target.step": step}).partition(b"\n")
    (mesh,) = _RENDER_MESH.validate_json(trace)
    return mesh, png


def _trace_score(upstream: Upstream, target: bytes, candidate: bytes) -> _ScoreTrace:
    payload = upstream._call("trace-score", **{"target.step": target, "candidate.step": candidate})
    return _ScoreTrace.model_validate_json(payload)
