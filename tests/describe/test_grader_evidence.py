"""Check which analytic trim evidence survives isolated readback in arris 0.14.0."""

from __future__ import annotations

import json
import math
import sys
import time
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from arris_gym import run
from arris_gym.describe._compare import compare
from arris_gym.describe._records import BoundaryGrade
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
    return _exec.interpreter_spec(sys.executable, str(_PROBE), ENVIRONMENT)


def _checked_body(path: Path) -> bytes:
    result = run(path.read_text())
    assert result.status is Status.OK, result.message
    assert result.body is not None
    return result.body.data


def _readback(spec: _exec.ExecSpec, program: Path) -> dict[str, Any]:
    body = _checked_body(program)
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
    (shell,) = record["native"]["model"]["shells"]
    orientations = {face["id"]["index"]: face["orientation"] for face in shell["value"]["faces"]}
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
    ("candidate", "target"),
    [
        (_CAP_REGRESSION, _CAP_REGRESSION),
        (_RECONSTRUCTION / "plate-4001/program.py", _RECONSTRUCTION / "plate-4001/program.py"),
        (_RECONSTRUCTION / "plate-4002/program.py", _RECONSTRUCTION / "plate-4001/program.py"),
        (
            _RECONSTRUCTION / "plate-split-bore/program.py",
            _RECONSTRUCTION / "plate-4001/program.py",
        ),
    ],
    ids=["reproducer", "same-plate", "shifted-bores", "split-bore"],
)
def test_unproved_plate_boundaries_receive_undecided(candidate: Path, target: Path) -> None:
    candidate_body, target_body = _checked_body(candidate), _checked_body(target)
    with Zygote() as worker:
        assert compare(worker, candidate_body, target_body) == ComparisonFrame(
            grade=BoundaryGrade.UNDECIDED, candidate_failure=None, target_failure=None
        )
