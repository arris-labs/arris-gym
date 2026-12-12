"""Measure the compound STEP controls in fresh isolated workers."""

from __future__ import annotations

import gzip
import hashlib
import json
import math
import os
import re
import sys
import tempfile
import time
from itertools import combinations
from pathlib import Path
from typing import Any

import arris

from arris_gym.sandbox import _body, _isolate, _run
from arris_gym.sandbox._frame import BodyFrame
from arris_gym.sandbox._program import refusal_of
from arris_gym.sandbox._step import _solid_refusal
from arris_gym.sandbox._target import step_sha256
from arris_gym.sandbox._zygote import JobKind, Zygote
from arris_gym.sandbox.outcome import Measures

# Evidence display resolution, not an admission tolerance. Preserve the
# smaller changes separately as ceilings in units of _RESIDUAL_UNIT.
_DECIMAL_PLACES = 9
_RESIDUAL_UNIT = 1e-12
_LOCAL = {"source": "arris-gym", "licence": "MIT OR Apache-2.0"}
_NATIVE = ("two-cubes", "touching", "overlap", "duplicate", "bounds-overlap", "sealed-cavity")
_COHORT_CASES = {"gridfinity_bin_003403_s20260505", "hollow_tube_013566_s20260505"}


def _native_step(case: str) -> str:
    model = arris.Model()
    unit, _ = model.primitive_box((0, 0, 0), (1, 1, 1))
    match case:
        case "two-cubes":
            other, _ = model.primitive_box((3, 0, 0), (4, 1, 1))
        case "touching":
            other, _ = model.primitive_box((1, 0, 0), (2, 1, 1))
        case "overlap":
            other, _ = model.primitive_box((0.5, 0, 0), (1.5, 1, 1))
        case "duplicate":
            other = unit
        case "bounds-overlap":
            stock, _ = model.primitive_box((0, 0, 0), (4, 4, 1))
            cutter, _ = model.primitive_box((1, 1, -1), (5, 5, 2))
            unit, _ = model.cut(stock, cutter)
            other, _ = model.primitive_box((2, 2, 0), (3, 3, 1))
        case "sealed-cavity":
            stock, _ = model.primitive_box((0, 0, 0), (4, 4, 4))
            cutter, _ = model.primitive_box((1, 1, 1), (3, 3, 3))
            unit, _ = model.cut(stock, cutter)
            other, _ = model.primitive_box((6, 0, 0), (9, 2, 2))
        case _:
            raise ValueError(f"unknown native control {case}")
    return model.write_step([unit, other])


def _replace(step: str, old: str, new: str) -> str:
    if step.count(old) != 1:
        raise ValueError(f"the frozen STEP lacks a unique control record {old}")
    return step.replace(old, new)


def _edits(boxes: str, nested: str) -> dict[str, str]:
    # Exchange the B-Rep instance numbers without exchanging the products.
    instance_ids = {"#37": "#386", "#386": "#37"}
    reordered = re.sub(r"#(?:37|386)\b", lambda match: instance_ids[match[0]], boxes)
    # The second branch instantiates the same small leaf at its own placement.
    reused = re.sub(r"#423 = .*?(?=#767 = )", "", nested, flags=re.DOTALL)
    reused = _replace(reused, "#431,#408", "#59,#408")
    reused = _replace(reused, ",#403,#426,$);", ",#403,#54,$);")
    return {
        "boxes-reordered": reordered,
        "reuse": reused,
        "refused-placement": _replace(
            nested,
            "#420 = ITEM_DEFINED_TRANSFORMATION('','',#11,#19);",
            "#420 = ITEM_DEFINED_TRANSFORMATION('','',#11,#20);",
        ),
        "mixed-placement": _replace(
            boxes, "REPRESENTATION_RELATIONSHIP_WITH_TRANSFORMATION(#723)", ""
        ),
        "missing-placement": re.sub(r"#722 = .*?(?=#723 = )", "", boxes, flags=re.DOTALL),
    }


def _refusal(refusal: arris.Refusal | None) -> dict[str, Any] | None:
    return None if refusal is None else _solid_refusal(refusal).model_dump(mode="json")


def _product(occurrence: arris.Occurrence) -> dict[str, Any]:
    return {
        "product": occurrence.product,
        "name": occurrence.name,
        "placement": occurrence.placement,
        "placement_refusal": _refusal(occurrence.placement_refusal),
        "solids": occurrence.solids,
        "children": [_product(child) for child in occurrence.children],
    }


def _measure(model: arris.Model, body: arris.Body) -> dict[str, Any]:
    report = model.check(body, "full")
    return {
        "measures": _body._measures(model, body, report, tight_bounds=False).model_dump()
        if report.ok
        else None,
        "tight_bounds": model.tight_bounds(body),
        "violations": _body._violations(report),
    }


def _interference(model: arris.Model, a: arris.Body, b: arris.Body) -> dict[str, Any]:
    try:
        found = model.interference(a, b)
    except arris.ArrisError as error:
        return {"refusal": refusal_of(error).model_dump(mode="json")}
    return {
        "kind": found.kind,
        "distance": None if found.distance is None else found.distance.distance,
        "contact": found.contact,
        "volume": found.volume,
        "a_in_b": found.a_in_b,
        "b_in_a": found.b_in_a,
    }


def _observe(case: str, step: str | None, output_fd: int) -> None:
    if step is None:
        step = _native_step(case)
    model = arris.Model()
    read = model.read_step(step)
    bodies = [solid.body for solid in read.solids if solid.body is not None]
    solids = [
        {
            "file_id": solid.file_id,
            "instance": solid.instance,
            "refusal": _refusal(solid.refusal),
            "geometry": None if solid.body is None else _measure(model, solid.body),
        }
        for solid in read.solids
    ]
    pairs: list[dict[str, Any]] = []
    combined = None
    data = b""
    if len(bodies) == len(solids):
        pairs = [
            {"operands": (i, j), **_interference(model, bodies[i], bodies[j])}
            for i, j in combinations(range(len(bodies)), 2)
        ]
        if pairs and all(pair.get("kind") == "apart" for pair in pairs):
            try:
                fused, _ = model.fuse_many(bodies)
                combined = _measure(model, fused)
                data = model.write_body(fused)
            except arris.ArrisError as error:
                combined = {"refusal": refusal_of(error).model_dump(mode="json")}
    observation = {
        "model_tolerance": model.tolerance,
        "step_sha256": step_sha256(step),
        "products": [_product(occurrence) for occurrence in read.products],
        "solids": solids,
        "pairs": pairs,
        "combined": combined,
    }
    with os.fdopen(os.dup(output_fd), "wb") as output:
        output.write(json.dumps(observation, allow_nan=False).encode() + b"\n")
        output.write(data)


def _preservation(row: dict[str, Any], combined: Measures) -> dict[str, int]:
    components = [Measures.model_validate(solid["geometry"]["measures"]) for solid in row["solids"]]
    volume = math.fsum(component.volume for component in components)
    area = math.fsum(component.area for component in components)
    centroid = [
        math.fsum(component.volume * component.centroid[i] for component in components) / volume
        for i in range(3)
    ]
    bounds = [
        [extreme(component.bounds[corner][i] for component in components) for i in range(3)]
        for corner, extreme in enumerate((min, max))
    ]
    errors = {
        "volume": abs(volume - combined.volume),
        "area": abs(area - combined.area),
        "centroid": max(abs(value - combined.centroid[i]) for i, value in enumerate(centroid)),
        "bounds": max(
            abs(value - combined.bounds[corner][i])
            for corner, point in enumerate(bounds)
            for i, value in enumerate(point)
        ),
    }
    return {measure: max(1, math.ceil(error / _RESIDUAL_UNIT)) for measure, error in errors.items()}


def _round(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, _DECIMAL_PLACES) or 0.0
    if isinstance(value, (list, tuple)):
        return [_round(item) for item in value]
    if isinstance(value, dict):
        return {key: _round(item) for key, item in value.items()}
    return value


def _case(zygote: Zygote, case: str, step: str | None) -> dict[str, Any]:
    deadline = time.monotonic() + _run.DEFAULT_TIMEOUT
    with tempfile.TemporaryFile() as output:
        fd = output.fileno()
        ending = _isolate.run(
            lambda: _observe(case, step, fd),
            timeout=deadline - time.monotonic(),
            limits=_isolate.Limits(_run.DEFAULT_MEMORY, _isolate.readable_roots()),
            keep_fds=(fd,),
            stderr_fd=2,
        )
        if ending != _isolate.Ending(_isolate.EndKind.EXITED, 0, True):
            raise RuntimeError(f"geometry worker for {case} ended as {ending}")
        output.seek(0)
        row: dict[str, Any] = json.loads(output.readline())
        data = output.read()

    if step is not None:
        row["file_sha256"] = hashlib.sha256(step.encode("utf-8")).hexdigest()
    if data:
        outcome = zygote.execute(JobKind.BODY, data, deadline=deadline, memory=_run.DEFAULT_MEMORY)
        if outcome.ending != _isolate.Ending(_isolate.EndKind.EXITED, 0, True) or outcome.overflow:
            raise RuntimeError(f"body worker for {case} ended as {outcome.ending}")
        readback = BodyFrame.model_validate_json(outcome.data)
        row["body_worker"] = readback.model_dump(mode="json")
        if readback.measures is not None:
            measured = Measures.model_validate(row["combined"]["measures"])
            row["readback_equal"] = readback.measures == measured
            row["residual_ceiling_units"] = _preservation(row, readback.measures)
    return row


def _frozen(path: Path) -> str:
    return gzip.decompress(path.read_bytes()).decode("utf-8")


def _capture(root: Path, output: Path) -> None:
    controls = root / "controls"
    exports = json.loads((controls / "evidence.json").read_bytes())["exports"]
    steps = {case: _frozen(controls / f"{case}.step.gz") for case in exports}
    edited = _edits(steps["boxes"], steps["box-occurrence"])
    regression = root.parent / "regression"
    sphere = regression / "step-sphere-vertex-loop"
    hinge = regression / "step-hinge-tangency"
    rows = {}
    zygote = Zygote()
    try:
        for case, step in steps.items():
            row = _case(zygote, case, step)
            rows[case] = row | {"provenance": exports[case]["provenance"]}
        for case, step in edited.items():
            rows[case] = _case(zygote, case, step) | {"provenance": _LOCAL}
        for case in _NATIVE:
            rows[case] = _case(zygote, case, None) | {"provenance": _LOCAL}
        rows["sphere-vertex-loop"] = _case(
            zygote, "sphere-vertex-loop", _frozen(sphere / "part.step.gz")
        ) | {
            "provenance": _LOCAL,
        }
        parent = "hinge_000013_s20260506"
        origin = exports[parent]["provenance"]
        derivation = {
            "source": origin["source"],
            "revision": origin["revision"],
            "licence": origin["licence"],
            "derived_from": parent,
        }
        for name in ("middle", "end"):
            case = f"hinge-{name}-tangency"
            rows[case] = _case(zygote, case, _frozen(hinge / f"{name}.step.gz")) | {
                "provenance": derivation,
            }
        manifest = json.loads((root / "manifest.json").read_bytes())
        for entry in manifest["rows"]:
            reference = entry["reference"]
            case = reference["record_id"]
            if case not in _COHORT_CASES:
                continue
            row = _case(zygote, case, _frozen(root / "exports" / f"{case}.step.gz"))
            if any(row[key] != entry["export"][key] for key in ("file_sha256", "step_sha256")):
                raise ValueError(f"{case} STEP hashes disagree with the manifest")
            provenance = {
                key: reference[key] for key in ("source", "revision", "licence", "program_sha256")
            }
            rows[case] = row | {"provenance": provenance}
        if missing := _COHORT_CASES.difference(rows):
            raise ValueError(f"the manifest lacks the geometry controls {sorted(missing)}")
    finally:
        zygote.close()
    report = {
        "arris": arris.__version__,
        "decimal_places": _DECIMAL_PLACES,
        "residual_unit": _RESIDUAL_UNIT,
        "cases": _round(rows),
    }
    output.write_text(json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    _capture(Path(sys.argv[1]), Path(sys.argv[2]))
