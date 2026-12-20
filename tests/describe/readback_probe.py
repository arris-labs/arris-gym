"""Report trim evidence from fresh checked readback in an isolated exec job."""

from __future__ import annotations

import json
import os
import sys

import arris


def _probe(payload_fd: int, result_fd: int) -> None:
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
    with os.fdopen(result_fd, "w", encoding="utf-8") as result:
        json.dump({"walls": walls, "native": json.loads(model.write_body_json(body))}, result)


if __name__ == "__main__":
    _probe(*(int(value) for value in sys.argv[-2:]))
