"""Worker for the pinned BenchCAD helpers. Start via tools/benchcad/vision2code.py."""

from __future__ import annotations

import json
import os
import shutil
import sys
from collections import Counter
from contextlib import nullcontext
from importlib.metadata import distributions
from pathlib import Path
from types import SimpleNamespace

_INPUT = Path("/inputs")
_TARGET = _INPUT / "target.step"
_CANDIDATE = _INPUT / "candidate.step"
# Precision of regrade_codegen's per-record IoU at the pinned upstream commit.
_IOU_DIGITS = 4
# Store controls to six decimal places after matching the full coordinates.
_CONTROL_DIGITS = 6


def _coordinates(values):
    return [round(float(value), _CONTROL_DIGITS) or 0.0 for value in values]


def _triangle_counts(vertices, faces):
    points = [tuple(vertex.toTuple()) for vertex in vertices]
    return Counter(tuple(sorted(points[index] for index in face)) for face in faces)


def _step_pieces(imported):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    parts = []
    for solid in imported.solids().vals():
        bounds = Bnd_Box()
        BRepBndLib.AddOptimal_s(solid.wrapped, bounds, False, False)
        parts.append((bounds.Get(), solid.Volume(), solid))
    return sorted(parts, key=lambda part: part[:2])


def _trace_mesh(path, imported, raw, tessellate):
    import numpy as np

    vertices, triangles, args, kwargs = raw
    points = np.array([vertex.toTuple() for vertex in vertices])
    remaining = _triangle_counts(vertices, triangles)
    # Include every transferred solid, even if the helper selected only one root.
    pieces = []
    for bounds, volume, solid in _step_pieces(imported):
        piece_vertices, piece_triangles = tessellate(solid, *args, **kwargs)
        expected = _triangle_counts(piece_vertices, piece_triangles)
        matched = sum((remaining & expected).values())
        remaining -= expected
        pieces.append(
            {
                "bounds": [_coordinates(bounds[:3]), _coordinates(bounds[3:])],
                "volume": round(volume, _CONTROL_DIGITS),
                "triangles": len(piece_triangles),
                "matched_triangles": matched,
            }
        )
    return {
        "input": path.name,
        "imported_roots": len(imported.vals()),
        "mesh_bounds": [_coordinates(points.min(axis=0)), _coordinates(points.max(axis=0))],
        "triangles": len(triangles),
        "unmatched_triangles": remaining.total(),
        "pieces": pieces,
    }


def _trace_step(operation, helpers, *, reuse_faces=False):
    from unittest.mock import patch

    import cadquery as cq
    import trimesh

    imports = []
    meshes = []
    grade_failure = None
    import_step = cq.importers.importStep
    tessellate = cq.Shape.tessellate
    voxelized = trimesh.Trimesh.voxelized

    def observe_import(filename):
        workplane = import_step(filename)
        imports.append((Path(filename), workplane))
        return workplane

    def observe_tessellation(solid, *args, **kwargs):
        vertices, triangles = tessellate(solid, *args, **kwargs)
        meshes.append((vertices, triangles, args, kwargs))
        return vertices, triangles

    def observe_voxelization(mesh, *args, **kwargs):
        nonlocal grade_failure
        try:
            return voxelized(mesh, *args, **kwargs)
        except MemoryError as exc:
            grade_failure = {"stage": "voxelization", "type": type(exc).__name__}
            raise

    # Observe the actual pinned tessellations. Check piece membership after
    # rendering or scoring, so the observer cannot change the meshed shape.
    with (
        patch.object(cq.importers, "importStep", observe_import),
        patch.object(cq.Shape, "tessellate", observe_tessellation),
        patch.object(trimesh.Trimesh, "voxelized", observe_voxelization),
    ):
        if operation == "trace-render":
            png = helpers.views().composite_for_step(_TARGET, Path("/tmp/target.png"))
        else:
            iou = helpers.iou().iou_step_vs_step(_TARGET, _CANDIDATE)
    # CadQuery's per-piece tessellation can remesh with a different scale
    # from that of the whole shape. This diagnostic reads only the existing
    # face triangulations, after the upstream helper has returned.
    with (
        patch.object(cq.Shape, "mesh", lambda *_args, **_kwargs: None)
        if reuse_faces
        else nullcontext()
    ):
        traces = [
            _trace_mesh(path, workplane, mesh, tessellate)
            for (path, workplane), mesh in zip(imports, meshes, strict=True)
        ]
    if operation == "trace-render":
        return json.dumps(traces, allow_nan=False).encode() + b"\n" + png.read_bytes()
    return json.dumps(
        {"iou": round(iou, _IOU_DIGITS), "meshes": traces, "failure": grade_failure},
        allow_nan=False,
    ).encode()


def _regrade(regrade, exec_cq, raw: str, code: str | None) -> float:
    """Run the pinned regrader on the exact two STEP files from separate jobs."""
    exports = iter((_TARGET, _CANDIDATE))
    extracted = []

    def extract_code(response: str) -> str:
        text = exec_cq.extract_code(response)
        extracted.append(text)
        return text

    def execute_cq_to_step(text: str, path: Path) -> None:
        source = next(exports)
        if source == _CANDIDATE and (not text.strip() or not source.is_file()):
            raise RuntimeError("no candidate STEP")
        shutil.copyfile(source, path)

    regrade._taskmods.exec_cq = lambda: SimpleNamespace(
        extract_code=extract_code, execute_cq_to_step=execute_cq_to_step
    )
    pred = [] if code is None else [{"record_id": "part", "prediction": raw}]
    row = regrade.regrade_codegen([{"record_id": "part", "gt_code": ""}], pred)
    if extracted != ([] if code is None else [code]):
        raise RuntimeError("the regrader extracted different program text")
    return row["per_record"][0]["iou"]


def _run(operation: str) -> bytes:
    if operation == "compile":
        text = (_INPUT / "program.py").read_bytes().decode("utf-8")
        try:
            compile(text, "program.py", "exec", dont_inherit=True)
        except SyntaxError:
            return b"syntax"
        return b"ok"
    sys.path.insert(0, "/upstream/tools")
    import _taskmods

    match operation:
        case "versions":
            versions = {d.metadata["Name"]: d.version for d in distributions()}
            return json.dumps({"python": sys.version.split()[0], "packages": versions}).encode()
        case "extract":
            raw = (_INPUT / "raw.txt").read_bytes().decode("utf-8")
            return _taskmods.exec_cq().extract_code(raw).encode("utf-8")
        case "export":
            code = (_INPUT / "program.py").read_bytes().decode("utf-8")
            step = Path("/tmp/export.step")
            _taskmods.exec_cq().execute_cq_to_step(code, step)
            return step.read_bytes()
        case "score":
            iou = _taskmods.iou().iou_step_vs_step(_TARGET, _CANDIDATE)
            return json.dumps(round(iou, _IOU_DIGITS)).encode()
        case "regrade":
            import regrade

            raw = (_INPUT / "raw.txt").read_bytes().decode("utf-8")
            program = _INPUT / "program.py"
            code = program.read_bytes().decode("utf-8") if program.exists() else None
            return json.dumps(_regrade(regrade, _taskmods.exec_cq(), raw, code)).encode()
        case "render":
            png = _taskmods.views().composite_for_step(_TARGET, Path("/tmp/target.png"))
            return png.read_bytes()
        case "trace-render" | "trace-score":
            return _trace_step(operation, _taskmods)
        case "trace-render-faces" | "trace-score-faces":
            return _trace_step(operation.removesuffix("-faces"), _taskmods, reuse_faces=True)
        case "trace-transfer":
            import cadquery as cq

            _taskmods.iou()._ocp_hashcode_fix()
            imported = cq.importers.importStep(str(_TARGET))
            return json.dumps(
                [
                    {
                        "bounds": [_coordinates(b[:3]), _coordinates(b[3:])],
                        "volume": round(v, _CONTROL_DIGITS),
                    }
                    for b, v, _ in _step_pieces(imported)
                ],
                allow_nan=False,
            ).encode()
        case "prompt":
            sys.path.insert(0, "/upstream")
            from Vision2Code.pipeline.prompt import build

            # Give the pinned builder its cached composite so it uses the
            # frozen PNG. The older STEP timestamp makes the cache hit explicit.
            step = Path("/tmp/target.step")
            png = step.with_suffix(".png")
            shutil.copyfile(_TARGET, step)
            os.utime(step, (0, 0))
            shutil.copyfile(_INPUT / "render.png", png)
            system, user, images = build({"step_path": step.name}, step.parent)
            if images != [png] or png.read_bytes() != (_INPUT / "render.png").read_bytes():
                raise RuntimeError("the BenchCAD prompt did not use the frozen render")
            return json.dumps([system, user]).encode("utf-8")
        case _:
            raise ValueError(f"unknown BenchCAD worker operation {operation!r}")


if __name__ == "__main__":
    # Native library diagnostics also go to stderr. Python's non-inheritable
    # duplicate carries the one frame and is closed in the program child.
    with os.fdopen(os.dup(sys.stdout.fileno()), "wb") as result:
        os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
        try:
            output = _run(sys.argv[1])
        except (OSError, RuntimeError, UnicodeError) as exc:
            result.write(b"E" + str(exc).encode("utf-8", "replace"))
        else:
            result.write(b"K" + output)
