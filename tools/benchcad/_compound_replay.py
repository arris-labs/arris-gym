"""Replay frozen compound STEP targets and report every preflight check (ADR-0048)."""

from __future__ import annotations

import json
import platform
import sys
import time
import zlib
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Literal, Self

from pydantic import model_validator

from arris_gym.rescore import RescoreRow
from arris_gym.sandbox import Measures, Sandbox, Status, TargetResult, Versions
from arris_gym.sandbox._run import DEFAULT_TIMEOUT, check_timeout
from benchcad._bundle import UpstreamGrade, _Frozen, _json, _sha, _Sha256
from benchcad._comparison import _grade_pairs, _PairScores
from benchcad._compound_audit import _CaptureAudit, _FaceTraces, _OrdinaryGrade
from benchcad._compound_capture import (
    _CaptureFailure,
    _CompoundManifest,
    _CompoundRow,
    _Export,
    _pinned_payload,
    _program_index,
    _ProgramIndex,
    _read_export,
    _Reference,
    _Stage,
)
from benchcad._compound_upstream import _GradeFailure, _MeshTrace, _ScoreTrace

type _Check = Literal["passed", "failed", "unavailable"]
type _ExportCheck = Literal["verified", "missing", "invalid"]
type _MeshCheck = Literal["complete", "incomplete", "unavailable"]


class _TargetReplay(_Frozen):
    status: Status
    body_sha256: _Sha256 | None
    measures: Measures | None
    refusal_kind: str | None
    refusal_entities: tuple[str, ...]
    versions: Versions


class _ReplayRow(_Frozen):
    reference: _Reference
    export: _Export | None
    export_check: _ExportCheck
    target: _TargetReplay | None
    render: _Check
    mesh: _MeshCheck
    self_grade: _Check
    self_iou: float | None
    self_grade_failure: _GradeFailure | None
    capture_failures: dict[_Stage, _CaptureFailure]

    @property
    def _piece_count(self) -> _Check:
        if self.target is None or self.target.measures is None:
            return "unavailable"
        return (
            "passed"
            if self.target.measures.solids == self.reference.oracle_measures.solids
            else "failed"
        )

    @property
    def _eligible(self) -> bool:
        return (
            self.export_check == "verified"
            and self.target is not None
            and self.target.status is Status.OK
            and self._piece_count == "passed"
            and self.render == self.self_grade == "passed"
            and self.mesh == "complete"
        )


def _verify_program(ref: _Reference, index: dict[str, _ProgramIndex]) -> None:
    program = index.get(ref.record_id)
    if program is None or (
        program.source,
        program.revision,
        program.config,
        program.licence,
        program.family,
        program.program_sha256,
    ) != (ref.source, ref.revision, ref.config, ref.licence, ref.family, ref.program_sha256):
        raise ValueError(f"pinned C2 program identity differs at {ref.record_id}")


def _complete_mesh(mesh: _MeshTrace, solids: int) -> bool:
    return (
        len(mesh.pieces) == solids
        and mesh.unmatched_triangles == 0
        and sum(piece.triangles for piece in mesh.pieces) == mesh.triangles
        and all(0 < piece.triangles == piece.matched_triangles for piece in mesh.pieces)
    )


def _mesh_check(render: _MeshTrace | None, grade: _ScoreTrace | None, solids: int) -> _MeshCheck:
    if render is None or grade is None or len(grade.meshes) != 2:
        return "unavailable"
    target, candidate = grade.meshes
    if (
        render.input == "target.step"
        and target == render
        and candidate == render.model_copy(update={"input": "candidate.step"})
        and _complete_mesh(render, solids)
    ):
        return "complete"
    return "incomplete"


def _traces(
    capture: _CompoundRow, faces: _FaceTraces | None
) -> tuple[_MeshTrace | None, _ScoreTrace | None]:
    render = capture.render.mesh if capture.render else None
    grade = capture.grade
    if faces is None:
        return render, grade
    if (
        render is None
        or grade is None
        or (render.input, render.triangles, render.mesh_bounds)
        != (faces.render.input, faces.render.triangles, faces.render.mesh_bounds)
        or (grade.iou, grade.failure) != (faces.grade.iou, faces.grade.failure)
    ):
        raise ValueError(f"face traces differ from capture at {capture.reference.record_id}")
    return faces.render, faces.grade


def _target(result: TargetResult, export: _Export) -> _TargetReplay:
    if result.step_sha256 != export.step_sha256:
        raise ValueError("Gym target STEP hash differs from the verified export")
    refusal = result.refusal
    return _TargetReplay(
        status=result.status,
        body_sha256=result.body.sha256 if result.body else None,
        measures=result.measures,
        refusal_kind=refusal.kind if refusal else None,
        refusal_entities=refusal.entities if refusal else (),
        versions=result.versions,
    )


def _preflight(
    sandbox: Sandbox,
    bundle: Path,
    capture: _CompoundRow,
    faces: _FaceTraces | None,
    ordinary: _OrdinaryGrade | None,
    *,
    target_timeout: float,
) -> tuple[_ReplayRow, dict[str, str | tuple[str, ...]]]:
    record_id = capture.reference.record_id
    target = None
    export_check: _ExportCheck = "missing"
    messages: dict[str, str | tuple[str, ...]] = {}
    if capture.export is not None:
        try:
            step = _read_export(bundle, record_id, capture.export)
        except FileNotFoundError as exc:
            messages["export"] = str(exc)
        except (OSError, EOFError, ValueError, zlib.error) as exc:
            export_check = "invalid"
            messages["export"] = str(exc)
        else:
            export_check = "verified"
            result = sandbox.read_target(step.decode(), timeout=target_timeout)
            target = _target(result, capture.export)
            if result.message:
                messages["target"] = result.message
            if result.violations:
                messages["violations"] = result.violations

    render, grade = _traces(capture, faces)
    render_check: _Check = "unavailable"
    grade_check: _Check = "unavailable"
    self_iou = None
    if capture.render is not None:
        render_check = "passed"
    elif "render" in capture.failures:
        render_check = "failed"
    if grade is not None:
        grade_check = "passed" if grade.failure is None and grade.iou == 1.0 else "failed"
        self_iou = grade.iou
    elif "grade" in capture.failures:
        grade_check = "failed"
        if ordinary is not None:
            self_iou = ordinary.iou
    return _ReplayRow(
        reference=capture.reference,
        export=capture.export,
        export_check=export_check,
        target=target,
        render=render_check,
        mesh=_mesh_check(render, grade, capture.reference.oracle_measures.solids),
        self_grade=grade_check,
        self_iou=self_iou,
        self_grade_failure=grade.failure if grade else None,
        capture_failures=capture.failures,
    ), messages


class _Summary(_Frozen):
    records: int
    families: dict[str, int]
    export: dict[str, int]
    target: dict[str, int]
    target_piece_count: dict[str, int]
    render: dict[str, int]
    mesh: dict[str, int]
    upstream_self_grade: dict[str, int]
    eligible_records: int
    eligible: tuple[str, ...]
    paired_scored: _PairScores


class _Replay(_Frozen):
    version: Literal[1] = 1
    manifest_sha256: _Sha256
    audit_sha256: _Sha256 | None
    rows: tuple[_ReplayRow, ...]
    summary: _Summary


class _ReplayRecord(_Replay):
    digest: _Sha256

    @model_validator(mode="after")
    def _checked_record(self) -> Self:
        payload = self.model_dump(mode="json", exclude={"digest"})
        if self.digest != _sha(_json(payload).encode("utf-8")):
            raise ValueError("compound replay digest differs")
        ids = [row.reference.record_id for row in self.rows]
        if not ids or ids != sorted(set(ids)) or self.summary != _summary(self.rows):
            raise ValueError("compound replay IDs or totals differ")
        return self


def _summary(
    rows: Sequence[_ReplayRow], *, model_grades: Sequence[tuple[UpstreamGrade, RescoreRow]] = ()
) -> _Summary:
    eligible = [row.reference.record_id for row in rows if row._eligible]
    dispatchable = set(eligible)
    return _Summary(
        records=len(rows),
        families=Counter(row.reference.family for row in rows),
        export=Counter(row.export_check for row in rows),
        target=Counter(row.target.status.value if row.target else "unavailable" for row in rows),
        target_piece_count=Counter(row._piece_count for row in rows),
        render=Counter(row.render for row in rows),
        mesh=Counter(row.mesh for row in rows),
        upstream_self_grade=Counter(row.self_grade for row in rows),
        eligible_records=len(eligible),
        eligible=tuple(eligible),
        # The offline replay reads targets and frozen checks. Model results are absent.
        paired_scored=_grade_pairs(
            [(upstream, gym) for upstream, gym in model_grades if gym.name in dispatchable]
        ),
    )


def _replay_compounds(
    bundle: Path,
    out: Path,
    c2: Path,
    stems: list[str] | None = None,
    *,
    target_timeout: float = DEFAULT_TIMEOUT,
) -> None:
    """Check all selected frozen IDs with one worker and write preflight and timing records."""
    check_timeout(target_timeout)
    raw = (bundle / "manifest.json").read_bytes()
    manifest = _CompoundManifest.model_validate_json(raw)
    manifest_sha256 = _sha(raw)
    index = _program_index(_pinned_payload(c2 / "programs.jsonl.gz", manifest.program_index_sha256))
    try:
        audit_bytes = (bundle / "capture-audit.json").read_bytes()
    except FileNotFoundError:
        audit_bytes = None
    audit = _CaptureAudit.model_validate_json(audit_bytes) if audit_bytes is not None else None
    ids = {row.reference.record_id for row in manifest.rows}
    if audit and (
        audit.manifest_sha256 != manifest_sha256
        or audit.ordinary_jobs.keys() - ids
        or audit.existing_face_traces.keys() - ids
    ):
        raise ValueError("the mesh audit differs from the manifest")
    selected = ids if stems is None else set(stems)
    if stems is not None and (len(stems) != len(selected) or selected - ids):
        raise ValueError("each --stem must identify a distinct manifest ID")
    captures = [row for row in manifest.rows if row.reference.record_id in selected]
    for capture in captures:
        _verify_program(capture.reference, index)

    out.mkdir(parents=True, exist_ok=False)
    rows = []
    diagnostics = {}
    with Sandbox() as sandbox:
        for capture in captures:
            stem = capture.reference.record_id
            started = time.monotonic()
            row, messages = _preflight(
                sandbox,
                bundle,
                capture,
                audit.existing_face_traces.get(stem) if audit else None,
                audit.ordinary_jobs.get(stem) if audit else None,
                target_timeout=target_timeout,
            )
            diagnostics[stem] = {"seconds": time.monotonic() - started, "messages": messages}
            rows.append(row)
            if len(rows) % 25 == 0 or len(rows) == len(captures):
                print(
                    f"replayed {len(rows)}/{len(captures)} compound IDs",
                    file=sys.stderr,
                    flush=True,
                )

    payload = _Replay(
        manifest_sha256=manifest_sha256,
        audit_sha256=_sha(audit_bytes) if audit_bytes is not None else None,
        rows=tuple(rows),
        summary=_summary(rows),
    ).model_dump(mode="json")
    digest = _sha(_json(payload).encode("utf-8"))
    (out / "replay.json").write_text(
        json.dumps({**payload, "digest": digest}, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    (out / "diagnostics.json").write_text(
        json.dumps(
            {
                "machine": platform.machine(),
                "workers": 1,
                "target_timeout": target_timeout,
                "jobs": diagnostics,
            },
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"{len(rows)} records, replay digest {digest}")
