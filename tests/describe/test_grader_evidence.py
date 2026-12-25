"""Check native chart records and world trim images after isolated readback."""

from __future__ import annotations

import json
import math
import sys
import time
from collections.abc import Iterable
from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest

from arris_gym import run
from arris_gym.describe._compare import compare
from arris_gym.describe._records import BoundaryGrade
from arris_gym.describe._witness import _interior_horizontal_witness
from arris_gym.sandbox import _exec, _run
from arris_gym.sandbox._comparison import ComparisonFrame
from arris_gym.sandbox._isolate import EndKind
from arris_gym.sandbox._zygote import ENVIRONMENT, JobKind, Zygote
from arris_gym.sandbox.outcome import Status

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
_RECONSTRUCTION = _FIXTURES / "reconstruction"
_REGRESSIONS = _FIXTURES / "regression"
_CAP_REGRESSION = _REGRESSIONS / "arris-bore-cap-trim-center/program.py"
_ANGULAR_REGRESSION = _REGRESSIONS / "arris-cylinder-angular-trim/program.py"
_AXIAL_REGRESSION = _REGRESSIONS / "arris-cylinder-axial-subdivision/program.py"
_PROBE = Path(__file__).with_name("readback_probe.py")
_ChartPoint = tuple[Fraction, Fraction]


@pytest.fixture(scope="module")
def readback_spec() -> _exec.ExecSpec:
    """Run the trusted evidence probe under the isolated interpreter's limits."""
    spec = _exec.interpreter_spec(sys.executable, str(_PROBE), ENVIRONMENT)
    # The exec starts a new interpreter, which discovers the adapter via the editable install.
    readable = (*spec.readable, str(_FIXTURES.parents[1] / "src"))
    return replace(spec, readable=readable)


def _checked_body(path: Path) -> bytes:
    result = run(path.read_text())
    assert result.status is Status.OK, result.message
    assert result.body is not None
    return result.body.data


def _readback(
    spec: _exec.ExecSpec, program: Path, *, interval: tuple[float, float] | None = None
) -> dict[str, Any]:
    body = _checked_body(program)
    if interval is not None:
        spec = replace(spec, argv=(*spec.argv, *map(str, interval)))
    with Zygote() as worker:
        outcome = worker.execute(
            JobKind.EXEC,
            _exec.payload(spec, body),
            deadline=time.monotonic() + _run.DEFAULT_TIMEOUT,
            memory=_run.DEFAULT_MEMORY,
        )
    assert outcome.ending is not None
    assert (outcome.ending.kind, outcome.ending.value, outcome.ending.armed) == (
        EndKind.EXITED,
        0,
        True,
    ), outcome.stderr
    record: dict[str, Any] = json.loads(outcome.data)
    assert (record["native"]["magic"], record["native"]["version"]) == ("ARRISBDY", 1)
    orientations = {
        face["id"]["index"]: face["orientation"]
        for shell in record["native"]["model"]["shells"]
        for face in shell["value"]["faces"]
    }
    for wall in record["walls"]:
        assert orientations[wall["index"]] == ("Reversed" if wall["reversed"] else "Forward")
    return record


def _edge_spans(
    native: dict[str, Any], wall_index: int
) -> list[tuple[int, str, _ChartPoint, _ChartPoint]]:
    model = native["model"]
    (loop,) = model["faces"][wall_index]["value"]["loops"]
    spans = []
    for coedge in loop["coedges"]:
        edge_index = coedge["edge"]["index"]
        limits = model["edges"][edge_index]["value"]["geometry"]["Curve"]["range"]
        line = model["curve2s"][coedge["pcurve"]["index"]]["value"]["Line"]
        u, v = map(Fraction, line["origin"])
        du, dv = map(Fraction, line["direction"])
        lo, hi = Fraction(limits["lo"]), Fraction(limits["hi"])
        if coedge["orientation"] == "Reversed":
            lo, hi = hi, lo
        spans.append(
            (
                edge_index,
                coedge["orientation"],
                (u + du * lo, v + dv * lo),
                (u + du * hi, v + dv * hi),
            )
        )
    return spans


def _wall_rect(
    native: dict[str, Any], index: int, u0: float, u1: float, v0: float, v1: float
) -> None:
    spans = _edge_spans(native, index)
    assert len(spans) == 4
    directed = {(start, end) for _, _, start, end in spans}
    low, high, bottom, top = map(Fraction, (u0, u1, v0, v1))
    corners = ((low, bottom), (high, bottom), (high, top), (low, top))
    assert directed == set(zip(corners, corners[1:] + corners[:1], strict=True))
    assert all(
        current[3] == following[2]
        for current, following in zip(spans, spans[1:] + spans[:1], strict=True)
    )


@pytest.mark.parametrize(
    ("slug", "origin", "radius", "heights", "chart_heights", "inward"),
    [
        ("cylinder-split", [0.0, 0.0, 0.0], 2.0, (0.0, 3.0), (0.0, 3.0), False),
        ("plate-split-bore", [-4.001, 0.0, -2.0], 1.0, (-1.0, 1.0), (1.0, 3.0), True),
    ],
)
def test_split_walls_keep_two_oriented_complementary_patches(
    readback_spec: _exec.ExecSpec,
    slug: str,
    origin: list[float],
    radius: float,
    heights: tuple[float, float],
    chart_heights: tuple[float, float],
    inward: bool,
) -> None:
    record = _readback(readback_spec, _RECONSTRUCTION / slug / "program.py")
    positive, negative = sorted(
        (wall for wall in record["walls"] if wall["origin"] == origin),
        key=lambda wall: wall["centroid"][1],
        reverse=True,
    )
    assert positive["centroid"][1] == pytest.approx(2 * radius / math.pi)
    assert negative["centroid"][1] == pytest.approx(-2 * radius / math.pi)
    indices = sorted((positive["index"], negative["index"]))
    assert indices[0] != indices[1]

    generators = []
    for wall, azimuths in zip((positive, negative), ((0.0, math.pi), (-math.pi, 0.0)), strict=True):
        assert wall["axis"] == [0.0, 0.0, 1.0]
        assert wall["frame_x"] == [1.0, 0.0, 0.0]
        assert wall["radius"] == radius
        assert wall["reversed"] is inward
        _wall_rect(record["native"], wall["index"], *azimuths, *chart_heights)

        arcs = sorted(
            (edge for edge in wall["edges"] if edge["kind"] == "circle"),
            key=lambda edge: edge["origin"][2],
        )
        assert len(arcs) == 2
        for arc, height in zip(arcs, heights, strict=True):
            assert arc["origin"] == [origin[0], 0.0, height]
            assert arc["axis"] == [0.0, 0.0, 1.0]
            assert arc["radius"] == radius
            # The two complementary arcs have the same endpoints and circle.
            assert arc["endpoints"] == [
                [origin[0] - radius, 0.0, height],
                [origin[0] + radius, 0.0, height],
            ]
        shared = sorted(edge["index"] for edge in wall["edges"] if edge["kind"] == "line")
        assert len(shared) == 2
        assert all(edge["incident"] == indices for edge in wall["edges"] if edge["kind"] == "line")
        generators.append(shared)
    assert generators[0] == generators[1]


def test_changed_seam_moves_the_generator_and_keeps_both_ordered_uses(
    readback_spec: _exec.ExecSpec,
) -> None:
    for slug, x_axis in (("cylinder", [1, 0, 0]), ("cylinder-turned-seam", [0, 1, 0])):
        record = _readback(readback_spec, _RECONSTRUCTION / slug / "program.py")
        (wall,) = record["walls"]
        assert wall["origin"] == [0.0, 0.0, 0.0]
        assert wall["axis"] == [0.0, 0.0, 1.0]
        assert wall["radius"] == 2.0
        assert wall["reversed"] is False
        assert wall["frame_x"] == x_axis
        (seam,) = (edge for edge in wall["edges"] if edge["kind"] == "line")
        assert seam["endpoints"] == [[2 * x_axis[0], 2 * x_axis[1], z] for z in (0, 3)]
        assert seam["incident"] == [wall["index"]]
        _wall_rect(record["native"], wall["index"], 0.0, math.tau, 0.0, 3.0)
        uses = [
            span
            for span in _edge_spans(record["native"], wall["index"])
            if span[0] == seam["index"]
        ]
        zero, height, period = map(Fraction, (0.0, 3.0, math.tau))
        assert uses == [
            (seam["index"], "Forward", (period, zero), (period, height)),
            (seam["index"], "Reversed", (zero, height), (zero, zero)),
        ]


def _generator_angles(record: dict[str, Any], endpoints: list[list[int]]) -> list[Fraction]:
    native = record["native"]
    model = native["model"]
    angles = []
    for wall in record["walls"]:
        face = model["faces"][wall["index"]]["value"]
        surface = model["surfaces"][face["surface"]["index"]]["value"]["Cylinder"]
        frame = surface["frame"]
        assert frame["origin"] == [0, 0, 0]
        assert frame["x"] == [1, 0, 0]
        assert frame["y"] == [0, 1, 0]
        assert wall["radius"] == 2
        (generator,) = (edge for edge in wall["edges"] if edge["endpoints"] == endpoints)
        for edge, _, start, end in _edge_spans(native, wall["index"]):
            if edge == generator["index"]:
                assert start[0] == end[0]
                angles.append(start[0])
    return sorted(angles)


@pytest.mark.parametrize(
    ("program", "x", "angles", "y_signs"),
    [
        (_ANGULAR_REGRESSION, -2, [-math.pi, math.pi], [-1, 1]),
        (_RECONSTRUCTION / "cylinder/program.py", 2, [0.0, math.tau], [0, -1]),
    ],
    ids=["complementary-halves", "full-turn"],
)
def test_native_generator_angles_are_rounded_radians(
    readback_spec: _exec.ExecSpec,
    program: Path,
    x: int,
    angles: list[float],
    y_signs: list[int],
) -> None:
    record = _readback(readback_spec, program)
    chart_angles = _generator_angles(record, [[x, 0, 0], [x, 0, 3]])
    assert chart_angles == list(map(Fraction, angles))
    # Evaluate the written chart formula with raw radians. The shared line has y = 0.
    raw_y = [2 * math.sin(float(angle)) for angle in chart_angles]
    assert [int(y > 0) - int(y < 0) for y in raw_y] == y_signs


def test_fused_cylinders_keep_two_axial_wall_intervals(readback_spec: _exec.ExecSpec) -> None:
    record = _readback(readback_spec, _AXIAL_REGRESSION)
    lower, upper = sorted(record["walls"], key=lambda wall: wall["origin"][2])
    wall_ids = sorted([lower["index"], upper["index"]])
    shared_rims = []
    for wall, bottom, height, orientation in (
        (lower, 0, 1, "Reversed"),
        (upper, 1, 2, "Forward"),
    ):
        assert wall["origin"] == [0, 0, bottom]
        assert wall["axis"] == [0, 0, 1]
        assert wall["frame_x"] == [1, 0, 0]
        assert wall["radius"] == 2
        assert wall["reversed"] is False
        _wall_rect(record["native"], wall["index"], 0, math.tau, 0, height)
        (rim,) = (edge for edge in wall["edges"] if edge["incident"] == wall_ids)
        assert rim["kind"] == "circle"
        assert rim["origin"] == [0, 0, 1]
        assert rim["radius"] == 2
        (use,) = (
            span for span in _edge_spans(record["native"], wall["index"]) if span[0] == rim["index"]
        )
        assert use[1] == orientation
        shared_rims.append(rim["index"])
    assert shared_rims[0] == shared_rims[1]


def _right_bore_cap_centers_x(record: dict[str, Any]) -> list[Fraction]:
    model = record["native"]["model"]
    (wall,) = (wall for wall in record["walls"] if wall["origin"][0] > 0)
    arcs = [edge for edge in wall["edges"] if edge["kind"] == "circle"]
    assert sorted(edge["origin"][2] for edge in arcs) == [-1.0, 1.0]
    centers = []
    for arc in arcs:
        (cap_index,) = (index for index in arc["incident"] if index != wall["index"])
        cap = model["faces"][cap_index]["value"]
        frame = model["surfaces"][cap["surface"]["index"]]["value"]["Plane"]["frame"]
        assert frame["origin"] == [-10.0, -10.0, arc["origin"][2]]
        assert frame["x"] == [1, 0, 0]
        assert frame["y"][0] == 0
        (use,) = (
            use
            for loop in cap["loops"]
            for use in loop["coedges"]
            if use["edge"]["index"] == arc["index"]
        )
        circle = model["curve2s"][use["pcurve"]["index"]]["value"]["Circle"]
        assert circle["radius"] == arc["radius"] == 1.0
        cap_center_x = Fraction(frame["origin"][0]) + Fraction(circle["frame"]["origin"][0])
        assert arc["origin"][0] == wall["origin"][0] == 4.001
        centers.append(cap_center_x)
    return centers


@pytest.mark.parametrize("slug", ["plate-4001", "plate-split-bore"])
def test_checked_right_bore_cap_chart_center_differs_from_its_shared_edge(
    readback_spec: _exec.ExecSpec, slug: str
) -> None:
    record = _readback(readback_spec, _RECONSTRUCTION / slug / "program.py")
    assert _right_bore_cap_centers_x(record) == [Fraction(math.nextafter(4.001, math.inf))] * 2


@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="arris 0.14.0 offsets both cap chart centers"
)
def test_single_bore_caps_have_the_exact_world_rim_center(readback_spec: _exec.ExecSpec) -> None:
    record = _readback(readback_spec, _CAP_REGRESSION)
    assert _right_bore_cap_centers_x(record) == [Fraction(4.001)] * 2


@pytest.mark.parametrize(
    ("candidate", "target", "grade"),
    [
        (_CAP_REGRESSION, _CAP_REGRESSION, BoundaryGrade.UNDECIDED),
        (
            _RECONSTRUCTION / "plate-4001/program.py",
            _RECONSTRUCTION / "plate-4001/program.py",
            BoundaryGrade.MATCH,
        ),
        (
            _RECONSTRUCTION / "plate-4002/program.py",
            _RECONSTRUCTION / "plate-4001/program.py",
            BoundaryGrade.DIFFERENT,
        ),
        (
            _RECONSTRUCTION / "plate-split-bore/program.py",
            _RECONSTRUCTION / "plate-4001/program.py",
            BoundaryGrade.MATCH,
        ),
    ],
    ids=["reproducer", "same-plate", "shifted-bores", "split-bore"],
)
def test_plate_grade_follows_the_proved_boundary(
    candidate: Path, target: Path, grade: BoundaryGrade
) -> None:
    candidate_body, target_body = _checked_body(candidate), _checked_body(target)
    with Zygote() as worker:
        expected = ComparisonFrame(grade=grade, candidate_failure=None, target_failure=None)
        assert compare(worker, candidate_body, target_body) == expected
        assert compare(worker, target_body, candidate_body) == expected


def _reverse_image(image: list[Any]) -> list[Any]:
    if image[0] == "line":
        _, start, end = image
        return ["line", end, start]
    kind, center, radius, start, end, sweep = image
    assert kind == "arc"
    return [kind, center, radius, end, start, -sweep]


def _complete_regions(record: dict[str, Any]) -> list[dict[str, Any]]:
    evidence = record["world_trims"]
    assert (evidence["complete"], evidence["entity"], evidence["reason"]) == (True, None, None)
    regions: list[dict[str, Any]] = evidence["regions"]
    native = record["native"]["model"]
    native_faces = [
        (shell_index, face_position, face["id"]["index"])
        for shell_index, shell in enumerate(native["shells"])
        for face_position, face in enumerate(shell["value"]["faces"])
    ]

    uses = {}
    for region, (shell_index, face_position, face_index) in zip(regions, native_faces, strict=True):
        assert (region["shell"], region["face"]) == (shell_index, face_index)
        face = native["faces"][face_index]["value"]
        # A trim position names the face occurrence within the shell.
        expected_positions = [
            (shell_index, face_position, loop_index, coedge_index)
            for loop_index, loop in enumerate(face["loops"])
            for coedge_index, _ in enumerate(loop["coedges"])
        ]
        region_positions = []
        for loop in region["loops"]:
            for use in loop["uses"]:
                position = tuple(use["position"])
                assert position not in uses
                uses[position] = use
                region_positions.append(position)
                _, _, loop_index, coedge_index = position
                edge = face["loops"][loop_index]["coedges"][coedge_index]["edge"]
                assert edge["index"] == use["edge"]
        assert sorted(region_positions) == expected_positions

    for position, use in uses.items():
        opposite = tuple(use["opposite"])
        assert opposite != position
        paired = uses[opposite]
        assert tuple(paired["opposite"]) == position
        assert paired["edge"] == use["edge"]
        assert paired["image"] == _reverse_image(use["image"])
    return regions


def _directed_loop(loop: dict[str, Any], role: str, expected: list[list[Any]]) -> None:
    assert loop["role"] == role
    actual = [use["image"] for use in loop["uses"]]
    assert len(actual) == len(expected)
    assert any(actual == expected[i:] + expected[:i] for i in range(len(expected))), (
        actual,
        expected,
    )


def _ray_arc(center: list[float], radius: float, start: list[float], sweep: int) -> list[Any]:
    end = [-value for value in start] if abs(sweep) == 1 else start
    return ["arc", center, radius, start, end, sweep]


def _wall_uses(
    region: dict[str, Any],
    axis: list[float],
    radius: float,
    heights: tuple[float, float],
    ray: list[float],
    sweep: int,
    *,
    side: str = "outward",
) -> list[dict[str, Any]]:
    start_z, end_z = heights
    low, high = sorted(heights)
    assert region["support"] == ["wall", axis, radius, low, high, ray, sweep, side]
    # Construct the forward chart loop before applying any face reversal.
    chart_ray = [-value for value in ray] if side == "inward" and abs(sweep) == 1 else ray
    chart_sweep = -sweep if side == "inward" else sweep
    first_arc = _ray_arc([*axis, start_z], radius, chart_ray, chart_sweep)
    end_ray = first_arc[4]
    # The fixture rays are cardinal and their spatial offsets are exact dyadics.
    start_xy = [
        coordinate + radius * direction
        for coordinate, direction in zip(axis, chart_ray, strict=True)
    ]
    end_xy = [
        coordinate + radius * direction for coordinate, direction in zip(axis, end_ray, strict=True)
    ]
    last_arc = _ray_arc([*axis, end_z], radius, end_ray, -chart_sweep)
    expected = [
        first_arc,
        ["line", [*end_xy, start_z], [*end_xy, end_z]],
        last_arc,
        ["line", [*start_xy, end_z], [*start_xy, start_z]],
    ]
    if side == "inward":
        expected = [_reverse_image(image) for image in reversed(expected)]
    (loop,) = region["loops"]
    _directed_loop(loop, "outer", expected)
    uses: list[dict[str, Any]] = loop["uses"]
    lines = [use for use in uses if use["image"][0] == "line"]
    assert (lines[0]["edge"] == lines[1]["edge"]) == (abs(sweep) == 2)
    if abs(sweep) == 2:
        assert lines[0]["opposite"] == lines[1]["position"]
    return uses


@dataclass(frozen=True)
class _Cylinder:
    axis: tuple[float, float] = (0, 0)
    radius: float = 2
    heights: tuple[float, ...] = (0, 3)  # In chart order, including any axial join.
    rays: tuple[tuple[float, float], ...] = ((1, 0),)


def _native_records(
    records: list[dict[str, Any]], references: Iterable[dict[str, Any]], count: int
) -> list[dict[str, Any]]:
    assert len(records) == count
    assert {(ref["index"], ref["generation"]) for ref in references} == {
        (index, row["generation"]) for index, row in enumerate(records)
    }
    return [row["value"] for row in records]


def _check_native_inventory(
    native: dict[str, Any], *, shells: int, faces: int, edges: int, vertices: int
) -> None:
    model = native["model"]
    assert set(model) == {
        "precision",
        "bodies",
        "shells",
        "faces",
        "edges",
        "vertices",
        "curves",
        "surfaces",
        "curve2s",
    }
    root = native["body"]
    assert root["orientation"] == "Forward"
    (body,) = _native_records(model["bodies"], [root["id"]], 1)
    assert (body["kind"], body["free_edges"], body["free_vertices"]) == ("Solid", [], [])
    assert [shell["orientation"] for shell in body["shells"]] == ["Forward"] * shells
    shell_records = _native_records(model["shells"], (s["id"] for s in body["shells"]), shells)
    face_records = _native_records(
        model["faces"], (face["id"] for shell in shell_records for face in shell["faces"]), faces
    )
    coedges = [use for face in face_records for loop in face["loops"] for use in loop["coedges"]]
    assert len(coedges) == 2 * edges
    edge_records = _native_records(model["edges"], (use["edge"] for use in coedges), edges)
    _native_records(
        model["vertices"],
        (edge[end] for edge in edge_records for end in ("start", "end")),
        vertices,
    )
    _native_records(
        model["curves"], (edge["geometry"]["Curve"]["curve"] for edge in edge_records), edges
    )
    _native_records(model["surfaces"], (face["surface"] for face in face_records), faces)
    _native_records(model["curve2s"], (use["pcurve"] for use in coedges), 2 * edges)


@pytest.mark.parametrize(
    ("program", "components"),
    [
        pytest.param(_RECONSTRUCTION / "cylinder/program.py", (_Cylinder(),), id="original"),
        pytest.param(
            _RECONSTRUCTION / "cylinder-turned-seam/program.py",
            (_Cylinder(rays=((0, 1),)),),
            id="turned-seam",
        ),
        pytest.param(
            _RECONSTRUCTION / "cylinder-reversed-axis/program.py",
            (_Cylinder(heights=(3, 0), rays=((-1, 0),)),),
            id="reversed-axis",
        ),
        pytest.param(
            _RECONSTRUCTION / "cylinder-split/program.py",
            (_Cylinder(rays=((1, 0), (-1, 0))),),
            id="split-cylinder",
        ),
        pytest.param(
            _ANGULAR_REGRESSION, (_Cylinder(rays=((1, 0), (-1, 0))),), id="angular-reproducer"
        ),
        pytest.param(_AXIAL_REGRESSION, (_Cylinder(heights=(0, 1, 3)),), id="axial-reproducer"),
        pytest.param(
            _RECONSTRUCTION / "cylinder-split-bands/program.py",
            (_Cylinder(heights=(0, 1, 3), rays=((0, 1), (0, -1))),),
            id="angular-and-axial",
        ),
        pytest.param(
            _RECONSTRUCTION / "cylinder-shifted/program.py",
            (_Cylinder(axis=(1, -2)),),
            id="shifted",
        ),
        pytest.param(
            _RECONSTRUCTION / "cylinder-shorter/program.py",
            (_Cylinder(heights=(0, 2)),),
            id="shorter",
        ),
        pytest.param(
            _RECONSTRUCTION / "cylinder-next-radius/program.py",
            (_Cylinder(radius=math.nextafter(2.0, math.inf)),),
            id="next-radius",
        ),
        pytest.param(
            _RECONSTRUCTION / "cylinder-extra-material/program.py",
            (_Cylinder(), _Cylinder(axis=(8, 0), radius=1)),
            id="extra-material",
        ),
    ],
)
def test_world_trim_images_match_directed_cylinder_construction(
    readback_spec: _exec.ExecSpec, program: Path, components: tuple[_Cylinder, ...]
) -> None:
    record = _readback(readback_spec, program)
    regions = _complete_regions(record)
    # Each ray contributes one vertex and one rim segment at each height,
    # and one generator and wall per band. Each cylinder has two caps.
    vertices = sum(len(part.rays) * len(part.heights) for part in components)
    patches = sum(len(part.rays) * (len(part.heights) - 1) for part in components)
    _check_native_inventory(
        record["native"],
        shells=len(components),
        faces=patches + 2 * len(components),
        edges=vertices + patches,
        vertices=vertices,
    )
    shells = [
        [region for region in regions if region["shell"] == index]
        for index in range(len(components))
    ]
    assert record["reconciled"] == [[region["face"] for region in shell] for shell in shells]
    assert sorted(record["cylinders"], key=lambda cylinder: cylinder["axis"]) == [
        {
            "axis": list(part.axis),
            "radius": part.radius,
            "low": min(part.heights),
            "high": max(part.heights),
        }
        for part in components
    ]
    for shell, component in zip(
        sorted(shells, key=lambda shell: min(r["support"][1][:2] for r in shell)),
        components,
        strict=True,
    ):
        _check_cylinder_shell(shell, component)


def _check_cylinder_shell(regions: list[dict[str, Any]], component: _Cylinder) -> None:
    axis = list(component.axis)
    radius = component.radius
    heights = component.heights
    rays = [list(ray) for ray in sorted(component.rays)]
    width = 2 // len(rays)
    sweep = width if heights[0] < heights[-1] else -width
    walls = [region for region in regions if region["support"][0] == "wall"]
    discs = [region for region in regions if region["support"][0] == "disc"]
    assert len(regions) == len(walls) + len(discs)
    lower_cap, upper_cap = sorted(discs, key=lambda region: region["support"][1][2])
    for region, z, sign in ((lower_cap, min(heights), -1), (upper_cap, max(heights), 1)):
        center = [*axis, z]
        assert region["support"] == ["disc", center, radius, sign]
        (loop,) = region["loops"]
        _directed_loop(
            loop, "outer", [_ray_arc(center, radius, start, sign * width) for start in rays]
        )

    uses = []
    bands = sorted(pairwise(heights), key=min)
    for wall, (band, ray) in zip(
        sorted(walls, key=lambda region: (region["support"][3], region["support"][5])),
        ((band, ray) for band in bands for ray in rays),
        strict=True,
    ):
        uses.extend(_wall_uses(wall, axis, radius, band, ray, sweep))
    for join in heights[1:-1]:
        for ray in rays:
            forward = _ray_arc([*axis, join], radius, ray, sweep)
            (incoming,) = (use for use in uses if use["image"] == forward)
            (outgoing,) = (use for use in uses if use["image"] == _reverse_image(forward))
            assert outgoing["opposite"] == incoming["position"]


@pytest.mark.parametrize(
    ("slug", "offset", "split"),
    [("plate-4001", 4.001, False), ("plate-4002", 4.002, False), ("plate-split-bore", 4.001, True)],
)
def test_world_trim_images_match_directed_plate_construction(
    readback_spec: _exec.ExecSpec, slug: str, offset: float, split: bool
) -> None:
    regions = _complete_regions(_readback(readback_spec, _RECONSTRUCTION / slug / "program.py"))
    walls = sorted(
        (region for region in regions if region["support"][0] == "wall"),
        key=lambda region: (region["support"][1], region["support"][5]),
    )
    bore_patches: list[tuple[float, list[float], int]] = (
        [(-offset, [-1, 0], -1), (-offset, [1, 0], -1)] if split else [(-offset, [1, 0], -2)]
    )
    bore_patches.append((offset, [1, 0], -2))
    for wall, (x, ray, sweep) in zip(walls, bore_patches, strict=True):
        _wall_uses(wall, [x, 0], 1, (-1, 1), ray, sweep, side="inward")

    # Traverse the plate perimeter counterclockwise as seen from +Z.
    corners = [[-10, -10], [10, -10], [10, 10], [-10, 10]]
    caps = sorted(
        (region for region in regions if region["support"][0] == "horizontal"),
        key=lambda region: region["support"][1][2],
    )
    for cap, z in zip(caps, (-1, 1), strict=True):
        assert cap["support"] == ["horizontal", [-10, -10, z], z]
        (outer,) = (loop for loop in cap["loops"] if loop["role"] == "outer")
        perimeter = corners if z > 0 else corners[::-1]
        _directed_loop(
            outer,
            "outer",
            [
                ["line", [*a, z], [*b, z]]
                for a, b in zip(perimeter, perimeter[1:] + perimeter[:1], strict=True)
            ],
        )
        holes = sorted(
            (loop for loop in cap["loops"] if loop["role"] == "inner"),
            key=lambda loop: loop["uses"][0]["image"][1],
        )
        assert len(cap["loops"]) == 3
        for hole, x in zip(holes, (-offset, offset), strict=True):
            split_hole = split and x < 0
            rays: list[list[float]] = [[1, 0], [-1, 0]] if split_hole else [[1, 0]]
            sweep = -z if split_hole else -2 * z
            _directed_loop(hole, "inner", [_ray_arc([x, 0, z], 1, ray, sweep) for ray in rays])

    sides = sorted(
        (region for region in regions if region["support"][0] == "vertical"),
        key=lambda region: region["support"][2],
    )
    assert len(regions) == len(walls) + len(caps) + len(sides)
    for region, (normal, start, end) in zip(
        sides,
        [
            ([-1, 0], corners[3], corners[0]),
            ([0, -1], corners[0], corners[1]),
            ([0, 1], corners[2], corners[3]),
            ([1, 0], corners[1], corners[2]),
        ],
        strict=True,
    ):
        assert region["support"] == ["vertical", [*start, -1], normal]
        vertices = [[*start, -1], [*end, -1], [*end, 1], [*start, 1]]
        (loop,) = region["loops"]
        _directed_loop(
            loop,
            "outer",
            [["line", a, b] for a, b in zip(vertices, vertices[1:] + vertices[:1], strict=True)],
        )


def test_world_trim_images_keep_incomplete_boundary_entity(readback_spec: _exec.ExecSpec) -> None:
    record = _readback(readback_spec, _RECONSTRUCTION / "tied-caps/program.py")
    # Two boxes, each with six faces, twelve edges and eight vertices.
    _check_native_inventory(record["native"], shells=2, faces=12, edges=24, vertices=16)
    assert record["world_trims"] == {
        "complete": False,
        "entity": ["Face", 0],
        "reason": "boundary",
        "regions": [],
    }
    assert record["reconciled"] is None


@pytest.mark.parametrize(
    ("slug", "height"),
    [("plate-blind-bore", 0), ("plate-cavity", -0.5)],
)
def test_interior_patch_witness_survives_incomplete_world_trims(
    readback_spec: _exec.ExecSpec, slug: str, height: float
) -> None:
    target = _readback(readback_spec, _RECONSTRUCTION / "plate-4001/program.py", interval=(-1, 1))
    regions = _complete_regions(target)
    # The complete boundary of the authored plate lies on the box sides, its
    # two caps and two vertical cylinders. It has no open horizontal patch
    # between those caps, even where an interior-height slice crosses its walls.
    assert sorted(
        region["support"][1][2] for region in regions if region["support"][0] == "horizontal"
    ) == [-1, 1]
    assert all(region["support"][0] in ("horizontal", "vertical", "wall") for region in regions)
    assert target["interior_horizontal"] is None

    record = _readback(readback_spec, _RECONSTRUCTION / slug / "program.py", interval=(-1, 1))
    assert record["interior_horizontal"] == height
    evidence = record["world_trims"]
    assert (evidence["complete"], evidence["reason"], evidence["regions"]) == (
        False,
        "boundary",
        [],
    )
    assert evidence["entity"][0] == "Face"


@pytest.mark.parametrize("slug", ["plate-blind-bore", "plate-cavity"])
@pytest.mark.parametrize(
    "fault",
    [
        "degenerate",
        "unreferenced",
        "missing-opposite",
        "one-step-chart",
        "one-step-vertex",
        "low-cap",
        "high-cap",
    ],
)
def test_interior_patch_rejects_counterexamples(
    readback_spec: _exec.ExecSpec, slug: str, fault: str
) -> None:
    record = _readback(readback_spec, _RECONSTRUCTION / slug / "program.py")
    native = record["native"]
    model = native["model"]
    height = 0 if slug == "plate-blind-bore" else -0.5
    (face_index,) = (
        index
        for index, row in enumerate(model["faces"])
        if (plane := model["surfaces"][row["value"]["surface"]["index"]]["value"].get("Plane"))
        and plane["frame"]["origin"][2] == height
        and abs(plane["frame"]["z"][2]) == 1
    )
    (loop,) = model["faces"][face_index]["value"]["loops"]
    coedge = loop["coedges"][0]
    edge = model["edges"][coedge["edge"]["index"]]["value"]
    # Keep the second cavity cap and both original plate caps outside the interval.
    low, high = height - 0.25, height + 0.25
    assert _interior_horizontal_witness(json.dumps(native), low, high) == height
    if fault == "degenerate":
        if slug == "plate-blind-bore":
            circle = model["curves"][edge["geometry"]["Curve"]["curve"]["index"]]["value"]["Circle"]
            circle["radius"] = 0.0
            model["curve2s"][coedge["pcurve"]["index"]]["value"]["Circle"]["radius"] = 0.0
            model["vertices"][edge["start"]["index"]]["value"]["point"] = circle["frame"]["origin"]
        else:
            limits = edge["geometry"]["Curve"]["range"]
            limits["hi"] = limits["lo"]
    elif fault == "unreferenced":
        for shell in model["shells"]:
            faces = shell["value"]["faces"]
            faces[:] = [face for face in faces if face["id"]["index"] != face_index]
    elif fault == "missing-opposite":
        for index, row in enumerate(model["faces"]):
            if index != face_index:
                for other in row["value"]["loops"]:
                    uses = other["coedges"]
                    uses[:] = [use for use in uses if use["edge"] != coedge["edge"]]
    elif fault == "one-step-chart":
        chart = model["curve2s"][coedge["pcurve"]["index"]]["value"]
        if slug == "plate-blind-bore":
            origin = chart["Circle"]["frame"]["origin"]
        else:
            origin = chart["Line"]["origin"]
        origin[0] = math.nextafter(origin[0], math.inf)
    elif fault == "one-step-vertex":
        point = model["vertices"][edge["start"]["index"]]["value"]["point"]
        point[0] = math.nextafter(point[0], math.inf)
    elif fault == "low-cap":
        low = height
    else:
        high = height
    assert _interior_horizontal_witness(json.dumps(native), low, high) is None
