"""Challenge cylinder inventory reconciliation with independently altered records."""

from __future__ import annotations

import json
import math
from typing import Any
from unittest.mock import Mock

import arris
import pytest

from arris_gym.describe._native import reconcile_cylinder_regions


@pytest.fixture
def cylinder() -> tuple[arris.Model, arris.Body, dict[str, Any], arris.TrimEvidence]:
    """Provide one checked cylinder with source handles that the writer compacts."""
    model = arris.Model()
    model.primitive_cylinder((10, 0, 0), (0, 0, 1), 1, 1)
    body, _ = model.primitive_cylinder((0, 0, 0), (0, 0, 1), 2, 3)
    check = model.check(body, "full")
    assert check.ok
    assert not check.unchecked
    data = json.loads(model.write_body_json(body))
    assert body.index != data["body"]["id"]["index"]
    evidence = model.world_trim_images(body)
    assert reconcile_cylinder_regions(model, body, json.dumps(data), evidence) == (
        evidence.regions,
    )
    return model, body, data, evidence


@pytest.mark.parametrize(
    "path",
    [
        ("model", "bodies", 0, "value", "shells"),
        ("model", "shells", 0, "value", "faces"),
    ],
    ids=["repeated-shell", "repeated-face"],
)
def test_refuse_duplicate_native_occurrences(
    cylinder: tuple[arris.Model, arris.Body, dict[str, Any], arris.TrimEvidence],
    path: tuple[str | int, ...],
) -> None:
    model, body, data, evidence = cylinder
    occurrences: Any = data
    for key in path:
        occurrences = occurrences[key]
    occurrences.append(occurrences[0])
    assert reconcile_cylinder_regions(model, body, json.dumps(data), evidence) is None


@pytest.mark.parametrize(
    "table", ["vertices", "edges", "faces", "shells", "surfaces", "curves", "curve2s"]
)
def test_refuse_unused_native_records(
    cylinder: tuple[arris.Model, arris.Body, dict[str, Any], arris.TrimEvidence], table: str
) -> None:
    model, body, data, evidence = cylinder
    rows = data["model"][table]
    index = len(rows)
    rows.append(rows[0])
    # Give the extra row a writer map entry. No reference in the body reaches it.
    data["map"][table].append([{"index": 100, "generation": 0}, {"index": index, "generation": 0}])
    assert reconcile_cylinder_regions(model, body, json.dumps(data), evidence) is None


@pytest.mark.parametrize(
    ("field", "extra"),
    [
        ("free_edges", {"id": {"index": 0, "generation": 0}, "orientation": "Forward"}),
        ("free_vertices", {"index": 0, "generation": 0}),
    ],
)
def test_refuse_free_entities_even_if_also_referenced_by_a_shell(
    cylinder: tuple[arris.Model, arris.Body, dict[str, Any], arris.TrimEvidence],
    field: str,
    extra: dict[str, object],
) -> None:
    model, body, data, evidence = cylinder
    data["model"]["bodies"][0]["value"][field].append(extra)
    assert reconcile_cylinder_regions(model, body, json.dumps(data), evidence) is None


@pytest.mark.parametrize(
    ("path", "replacement"),
    [
        (("version",), 2),
        (("model", "faces", 1, "value", "surface", "generation"), 1),
        (("model", "faces", 1, "value", "loops", 0, "coedges", 1, "pcurve", "index"), 100),
        (("model", "edges", 0, "value", "start", "index"), -1),
        (("model", "curves", 1, "value"), {"Unknown": {}}),
        (("model", "faces", 1, "value", "loops", 0, "coedges", 0, "orientation"), "Unknown"),
    ],
    ids=[
        "version",
        "generation",
        "missing-pcurve",
        "invalid-index",
        "unknown-curve",
        "orientation",
    ],
)
def test_refuse_unknown_records_and_unresolved_references(
    cylinder: tuple[arris.Model, arris.Body, dict[str, Any], arris.TrimEvidence],
    path: tuple[str | int, ...],
    replacement: object,
) -> None:
    model, body, data, evidence = cylinder
    parent: Any = data
    for key in path[:-1]:
        parent = parent[key]
    parent[path[-1]] = replacement
    assert reconcile_cylinder_regions(model, body, json.dumps(data), evidence) is None


@pytest.mark.parametrize("fault", ["open-loop", "swapped-vertices", "swapped-vertex-map"])
def test_refuse_native_endpoints_that_disagree_with_trim_edge_handles(
    cylinder: tuple[arris.Model, arris.Body, dict[str, Any], arris.TrimEvidence], fault: str
) -> None:
    model, body, data, evidence = cylinder
    edges = [row["value"] for row in data["model"]["edges"]]
    lower_rim, _, upper_rim = edges
    assert lower_rim["start"] == lower_rim["end"]
    assert upper_rim["start"] == upper_rim["end"]
    assert lower_rim["end"] != upper_rim["end"]
    if fault == "open-loop":
        lower_rim["end"] = upper_rim["end"]
    elif fault == "swapped-vertices":
        low, high = lower_rim["end"], upper_rim["end"]
        for edge in edges:
            for endpoint in ("start", "end"):
                edge[endpoint] = high if edge[endpoint] == low else low
    else:
        first, second = data["map"]["vertices"]
        first[0], second[0] = second[0], first[0]
    # All references remain resolved. Both swaps preserve loop closure.
    assert reconcile_cylinder_regions(model, body, json.dumps(data), evidence) is None


def test_one_step_seam_column_cannot_be_decoded_as_a_cardinal_ray(
    cylinder: tuple[arris.Model, arris.Body, dict[str, Any], arris.TrimEvidence],
) -> None:
    _, _, data, _ = cylinder
    (seam,) = (
        row["value"]["Line"]
        for row in data["model"]["curve2s"]
        if "Line" in row["value"]
        and row["value"]["Line"]["origin"] == [math.tau, 0]
        and row["value"]["Line"]["direction"] == [0, 1]
    )
    seam["origin"][0] = math.nextafter(math.tau, math.inf)
    model = arris.Model()
    body = model.read_body_json(json.dumps(data)).body
    report = model.check(body, "full")
    assert report.ok
    assert not report.unchecked
    evidence = model.world_trim_images(body)
    assert not evidence.complete
    assert evidence.reason == "chart"
    assert reconcile_cylinder_regions(model, body, model.write_body_json(body), evidence) is None


@pytest.mark.parametrize(
    "fault",
    [
        "missing-seam",
        "duplicate-seam",
        "loop-role",
        "wrong-position",
        "wrong-edge",
        "wrong-opposite",
        "same-line-direction",
        "same-arc-direction",
        "shifted-arc-center",
        "changed-arc-radius",
    ],
)
def test_refuse_trim_uses_that_do_not_account_for_the_complete_native_boundary(
    cylinder: tuple[arris.Model, arris.Body, dict[str, Any], arris.TrimEvidence], fault: str
) -> None:
    model, body, data, evidence = cylinder
    lower, wall, upper = evidence.regions
    (loop,) = wall.loops
    rim, seam, top, opposite = loop.uses
    assert seam.edge.index == opposite.edge.index
    bad_loop = Mock(spec=arris.TrimLoop, role="outer", uses=loop.uses)
    if fault == "missing-seam":
        bad_loop.uses = rim, seam, top
    elif fault == "duplicate-seam":
        bad_loop.uses = rim, seam, top, seam
    elif fault == "loop-role":
        bad_loop.role = "inner"
    else:
        bad = Mock(
            spec=arris.TrimUse,
            position=seam.position,
            edge=seam.edge,
            opposite=seam.opposite,
            image=seam.image,
        )
        bad_loop.uses = rim, bad, top, opposite
        if fault == "wrong-position":
            bad.position = opposite.position
        elif fault == "wrong-edge":
            bad.edge = rim.edge
        elif fault == "wrong-opposite":
            bad.opposite = top.position
        elif fault == "same-line-direction":
            bad.image = opposite.image
        else:
            bad.position, bad.edge, bad.opposite = rim.position, rim.edge, rim.opposite
            arc = rim.image
            assert isinstance(arc, arris.TrimArc)
            bad.image = Mock(
                spec=arris.TrimArc,
                start=arc.start,
                end=arc.end,
                sweep=arc.sweep,
                center=arc.center,
                radius=arc.radius,
            )
            bad_loop.uses = bad, seam, top, opposite
            if fault == "same-arc-direction":
                bad.image.sweep = -arc.sweep
            elif fault == "shifted-arc-center":
                bad.image.center = (1, 0, 0)
            else:
                bad.image.radius = 3
    bad_wall = Mock(
        spec=arris.TrimRegion, shell=wall.shell, face=wall.face, kind=wall.kind, loops=(bad_loop,)
    )
    bad_evidence: arris.TrimEvidence = Mock(
        spec=arris.TrimEvidence,
        complete=True,
        reason=None,
        entity=None,
        regions=(lower, bad_wall, upper),
    )
    assert reconcile_cylinder_regions(model, body, json.dumps(data), bad_evidence) is None
