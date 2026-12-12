"""Recheck unexplained capture traces from the frozen upstream STEP bytes."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import Field, TypeAdapter

from benchcad._bundle import _Frozen, _sha
from benchcad._compound_capture import _CompoundManifest, _read_export
from benchcad._compound_upstream import (
    _Bounds,
    _MeshTrace,
    _ScoreTrace,
    _trace_render,
    _trace_score,
)
from benchcad.vision2code import _IOU, Upstream, _Failure, _JobError


class _TransferredPiece(_Frozen):
    bounds: _Bounds
    volume: float


_TRANSFERRED = TypeAdapter(tuple[_TransferredPiece, ...])


class _OrdinaryGrade(_Frozen):
    transferred_pieces: tuple[_TransferredPiece, ...]
    render_exit: _Failure
    render_message: str
    iou: float = Field(ge=0, le=1)
    trace_grade_exit: _Failure
    trace_grade_message: str


class _FaceTraces(_Frozen):
    render: _MeshTrace
    grade: _ScoreTrace


class _CaptureAudit(_Frozen):
    manifest_sha256: str
    ordinary_jobs: dict[str, _OrdinaryGrade]
    existing_face_traces: dict[str, _FaceTraces]


def _ordinary_jobs(upstream: Upstream, step: bytes) -> _OrdinaryGrade:
    transfer = _TRANSFERRED.validate_json(upstream._call("trace-transfer", **{"target.step": step}))
    try:
        upstream.render(step)
    except _JobError as exc:
        error, message = exc.outcome, str(exc)
    else:
        raise ValueError("the ordinary upstream render unexpectedly succeeded")
    score = upstream._call("score", **{"target.step": step, "candidate.step": step})
    try:
        _trace_score(upstream, step, step)
    except _JobError as exc:
        return _OrdinaryGrade(
            transferred_pieces=transfer,
            render_exit=error,
            render_message=message,
            iou=_IOU.validate_json(score),
            trace_grade_exit=exc.outcome,
            trace_grade_message=str(exc),
        )
    raise ValueError("the upstream grade trace unexpectedly succeeded")


def _audit_capture(upstream: Upstream, bundle: Path, out: Path) -> None:
    data = (bundle / "manifest.json").read_bytes()
    manifest = _CompoundManifest.model_validate_json(data)
    ordinary = {}
    faces = {}
    for row in manifest.rows:
        if row.export is None:
            continue
        stem = row.reference.record_id
        if row.failures:
            step = _read_export(bundle, stem, row.export)
            ordinary[stem] = _ordinary_jobs(upstream, step)
        elif row.render is not None and row.render.mesh.unmatched_triangles:
            step = _read_export(bundle, stem, row.export)
            render, _ = _trace_render(upstream, step, reuse_faces=True)
            grade = _trace_score(upstream, step, step, reuse_faces=True)
            faces[stem] = _FaceTraces(render=render, grade=grade)

    evidence = _CaptureAudit(
        manifest_sha256=_sha(data), ordinary_jobs=ordinary, existing_face_traces=faces
    )
    out.write_text(
        json.dumps(evidence.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
