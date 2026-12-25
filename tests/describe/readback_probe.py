"""Report trim evidence from fresh checked readback in an isolated exec job."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict

import arris

from arris_gym.describe._cylinder import prove_cylinder_shell
from arris_gym.describe._native import reconcile_cylinder_regions
from arris_gym.describe._witness import _interior_horizontal_witness


def _position(position: arris.TrimPosition) -> tuple[int, int, int, int]:
    return position.shell, position.face, position.loop_index, position.coedge


def _trim_image(image: arris.TrimLine | arris.TrimArc) -> tuple[object, ...]:
    if isinstance(image, arris.TrimLine):
        return ("line", image.start, image.end)
    return ("arc", image.center, image.radius, image.start, image.end, image.sweep)


def _trim_support(
    kind: arris.TrimDisc | arris.TrimWall | arris.TrimPlanar | arris.TrimVerticalPlanar,
) -> tuple[object, ...]:
    if isinstance(kind, arris.TrimWall):
        return (
            "wall",
            kind.axis,
            kind.radius,
            kind.low,
            kind.high,
            kind.start,
            kind.sweep,
            kind.side,
        )
    if isinstance(kind, arris.TrimDisc):
        return ("disc", kind.center, kind.radius, kind.normal_z)
    if isinstance(kind, arris.TrimPlanar):
        return ("horizontal", kind.origin, kind.normal_z)
    return ("vertical", kind.origin, kind.normal_xy)


def _world_trims(evidence: arris.TrimEvidence) -> dict[str, object]:
    return {
        "complete": evidence.complete,
        "entity": (
            [type(evidence.entity).__name__, evidence.entity.index]
            if evidence.entity is not None
            else None
        ),
        "reason": evidence.reason,
        "regions": [
            {
                "shell": region.shell.index,
                "face": region.face.index,
                "support": _trim_support(region.kind),
                "loops": [
                    {
                        "role": loop.role,
                        "uses": [
                            {
                                "position": _position(use.position),
                                "edge": use.edge.index,
                                "image": _trim_image(use.image),
                                "opposite": _position(use.opposite),
                            }
                            for use in loop.uses
                        ],
                    }
                    for loop in region.loops
                ],
            }
            for region in evidence.regions
        ],
    }


def _probe(payload_fd: int, result_fd: int, interval: tuple[float, float] | None) -> None:
    with os.fdopen(payload_fd, "rb") as payload:
        data = payload.read()
    model = arris.Model()
    body = model.read_body(data).body
    report = model.check(body, "full")
    assert report.ok, tuple(str(violation) for violation in report.violations)
    assert not report.unchecked, report.unchecked

    walls = []
    for face in model.faces(body):
        surface = model.surface(face)
        if surface.kind != "cylinder":
            continue
        assert surface.frame is not None
        edges = []
        for edge in model.edges_of(face):
            curve = model.curve(edge)
            edges.append(
                {
                    "index": edge.index,
                    "kind": curve.kind,
                    "endpoints": sorted((curve.start, curve.end)),
                    "origin": curve.origin,
                    "axis": curve.axis,
                    "radius": curve.radius,
                    "incident": sorted(item.index for item in model.faces_of(body, edge)),
                }
            )
        walls.append(
            {
                "index": face.index,
                "reversed": face.reversed,
                "origin": surface.origin,
                "axis": surface.axis,
                "radius": surface.radius,
                "frame_x": surface.frame.x,
                "centroid": model.surface_properties(face).centroid,
                "edges": edges,
            }
        )
    native = model.write_body_json(body)
    evidence = model.world_trim_images(body)
    reconciled = reconcile_cylinder_regions(model, body, native, evidence)
    cylinders = [prove_cylinder_shell(shell) for shell in reconciled] if reconciled else []
    with os.fdopen(result_fd, "w", encoding="utf-8") as result:
        json.dump(
            {
                "walls": walls,
                "native": json.loads(native),
                "world_trims": _world_trims(evidence),
                "reconciled": (
                    [[region.face.index for region in shell] for shell in reconciled]
                    if reconciled is not None
                    else None
                ),
                "cylinders": [asdict(cylinder) if cylinder else None for cylinder in cylinders],
                "interior_horizontal": (
                    _interior_horizontal_witness(native, *interval) if interval else None
                ),
            },
            result,
        )


if __name__ == "__main__":
    interval = None
    if len(sys.argv) == 5:
        low, high = map(float, sys.argv[1:-2])
        interval = low, high
    _probe(int(sys.argv[-2]), int(sys.argv[-1]), interval)
