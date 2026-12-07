"""Standalone polygon wires and placed solids in the CadQuery program worker."""

import doctest
import hashlib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from arris_gym import ExecResult, Status, run
from arris_gym.cq import _wire
from arris_gym.fidelity import OracleReport
from arris_gym.fidelity._agreement import figures_agree
from arris_gym.fidelity._oracle import OracleMeasures

_FIXTURES = Path(__file__).parent / "fixtures" / "cq-wire"
_RECTANGLE = [(0, 5, 0), (3, 5, 0), (3, 5, 4), (0, 5, 4)]


def _probe(name: str) -> dict[str, object]:
    return next(
        row
        for line in (_FIXTURES / "boundaries.jsonl").read_text().splitlines()
        if (row := json.loads(line))["probe"] == name
    )


def _wire_program(points: Sequence[tuple[float, float, float]], closes: bool = True) -> str:
    vertices = [*points, points[0]] if closes else list(points)
    return f"""import cadquery as cq
nan, inf = float('nan'), float('inf')
vertices = [cq.Vector(*point) for point in {vertices!r}]
wire = cq.Wire.makePolygon(vertices)
"""


@given(
    x=st.integers(-100, 100),
    y=st.integers(-100, 100),
    z=st.integers(-100, 100),
    reverse=st.booleans(),
)
@settings(max_examples=30, deadline=None)
def test_polygon_snapshots_translated_and_reversed_vertices(
    x: int, y: int, z: int, reverse: bool
) -> None:
    points: list[tuple[float, float, float]] = [(a + x, b + y, c + z) for a, b, c in _RECTANGLE]
    if reverse:
        points.reverse()
    suffix = f"""expected = {tuple(points)!r}
vertices.clear()
assert isinstance(wire, cq.Wire)
assert wire._corners == expected
vertices.append(cq.Vector(1, 2, 3))
assert wire._corners == expected
result = cq.Workplane('XY').box(1, 1, 1)
"""
    result = run(_wire_program(points) + suffix, dialect="cq")
    assert result.status is Status.OK, result.message
    open_result = run(_wire_program(points, closes=False) + suffix, dialect="cq")
    assert open_result.status is Status.RUNTIME
    assert "explicit closing vertex" in open_result.message


@pytest.mark.parametrize(
    ("points", "message"),
    [
        (_RECTANGLE[:1], "three corners"),
        (_RECTANGLE[:2], "three corners"),
        ([_RECTANGLE[0], *_RECTANGLE], "corners must be distinct"),
        ([*_RECTANGLE, _RECTANGLE[1]], "corners must be distinct"),
        ([(0, 5, 0), (1, 5, 0), (3, 5, 0)], "nonzero area"),
        ([(0, 5, 0), (3, 5, 4), (0, 5, 4), (2, 5, 0)], "crosses or touches itself"),
        ([(0, 5, 0), (3, 5, 4), (0, 5, 4), (3, 5, 0)], "nonzero area"),
        ([(0, 5, 0), (3, 5, 0), (1, 5, 0), (0, 5, 4)], "overlapping edges"),
        ([*_RECTANGLE, (1, 5, 0)], "crosses or touches itself"),
        ([*_RECTANGLE, (0, 6, 2)], "share a Y coordinate"),
        ([*_RECTANGLE, (float("nan"), 5, 2)], "vertices must be finite"),
        ([*_RECTANGLE, (float("inf"), 5, 2)], "vertices must be finite"),
    ],
)
def test_invalid_polygons_fail_before_a_solid_is_requested(
    points: list[tuple[float, float, float]], message: str
) -> None:
    result = run(_wire_program(points) + "result = cq.Workplane('XY').box(1, 1, 1)", dialect="cq")
    assert result.status is Status.RUNTIME
    assert "Wire.makePolygon" in result.message
    assert message in result.message


def test_a_bare_wire_uses_the_non_solid_result_path() -> None:
    fixture = _FIXTURES / "bare-wire"
    expected = json.loads((fixture / "expected.json").read_text())
    result = run((fixture / "program.py").read_text(), dialect=expected["dialect"])
    assert (result.status.value, result.message) == (expected["status"], expected["message"])


@pytest.mark.parametrize(
    ("suffix", "message"),
    [
        ("cq.Wire()", "cq.Wire"),
        ("cq.Wire.makePolygon(tuple(vertices))", "cq.Wire.makePolygon(tuple)"),
        ("cq.Wire.makePolygon()", "cq.Wire.makePolygon()"),
        (
            "cq.Wire.makePolygon(listOfVertices=vertices)",
            "cq.Wire.makePolygon(listOfVertices=list)",
        ),
        ("cq.Wire.makePolygon([(0, 0, 0)])", "Wire.makePolygon requires a list of Vector vertices"),
        ("wire._corners = ()", "Wire._corners"),
        ("del wire._corners", "Wire._corners"),
        ("wire.makePolygon(vertices)", "Wire.makePolygon"),
        ("cq.Wire.makeHelix(2, 10, 3)", "Wire.makeHelix"),
        ("from cadquery import Wire as Path\nPath.makeHelix(2, 10, 3)", "Wire.makeHelix"),
    ],
)
def test_other_wire_forms_are_named(suffix: str, message: str) -> None:
    result = run(_wire_program(_RECTANGLE) + suffix, dialect="cq")
    assert (result.status, result.message) == (Status.UNSUPPORTED_API, message)


def test_the_wire_doctest_runs() -> None:
    assert doctest.testmod(_wire).failed == 0


def _check_measures(result: ExecResult, expected: OracleMeasures) -> None:
    assert result.status is Status.OK, result.message
    assert result.measures is not None
    assert figures_agree(result.measures, expected), (result.measures, expected)
    assert result.measures.faces == expected.faces
    assert result.measures.solids == expected.solids


def _prism_program(points: Sequence[tuple[float, float, float]], dy: float) -> str:
    extrusion = f"result = cq.Solid.extrudeLinear(wire, [], cq.Vector(0, {dy!r}, 0))"
    return _wire_program(points) + extrusion


@given(
    x=st.integers(-20, 20),
    y=st.integers(-20, 20),
    z=st.integers(-20, 20),
    width=st.integers(1, 12),
    height=st.integers(1, 12),
    dy=st.sampled_from([value for value in range(-10, 11) if value]),
)
@settings(max_examples=30, deadline=None)
def test_prism_measures_from_either_winding(
    x: int, y: int, z: int, width: int, height: int, dy: int
) -> None:
    points = [(x, y, z), (x + width, y, z), (x + width, y, z + height), (x, y, z + height)]
    frame_bounds = ((x, min(y, y + dy), z), (x + width, max(y, y + dy), z + height))
    expectation = OracleMeasures(
        volume=width * height * abs(dy),
        area=2 * (width * height + (width + height) * abs(dy)),
        centroid=(x + width / 2, y + dy / 2, z + height / 2),
        bounds=frame_bounds,
        faces=6,
        solids=1,
    )
    for winding in (points, list(reversed(points))):
        _check_measures(run(_prism_program(winding, dy), dialect="cq"), expectation)


@pytest.mark.parametrize("slug", ["rectangle-prism", "concave-prism"])
def test_checked_prism_fixture(slug: str) -> None:
    fixture = _FIXTURES / slug
    expected = json.loads((fixture / "expected.json").read_text())
    result = run((fixture / "program.py").read_text(), dialect=expected["dialect"])
    assert result.status.value == expected["status"]
    _check_measures(result, OracleMeasures.model_validate(expected["measures"]))


@pytest.mark.parametrize(
    ("call", "status", "message"),
    [
        ("(wire, [wire], cq.Vector(0, 2, 0))", Status.UNSUPPORTED_API, "empty inner-wire list"),
        ("(wire, [], cq.Vector(0, 2, 0), taper=3)", Status.UNSUPPORTED_API, "taper=num"),
        ("(wire, [], cq.Vector(0, 2, 0), 3)", Status.UNSUPPORTED_API, "cq.Solid.extrudeLinear("),
        ("(wire, (), cq.Vector(0, 2, 0))", Status.UNSUPPORTED_API, "cq.Solid.extrudeLinear("),
        ("(vertices, [], cq.Vector(0, 2, 0))", Status.UNSUPPORTED_API, "cq.Solid.extrudeLinear("),
        (
            "(type('Wire', (), {})(), [], cq.Vector(0, 2, 0))",
            Status.UNSUPPORTED_API,
            "requires a Wire and a Vector",
        ),
        ("(wire, [], cq.Workplane('XY'))", Status.UNSUPPORTED_API, "cq.Solid.extrudeLinear("),
        ("(wire, [], cq.Vector(1, 2, 0))", Status.UNSUPPORTED_API, "world Y displacement"),
        ("(wire, [], cq.Vector(0, 0, 1))", Status.UNSUPPORTED_API, "world Y displacement"),
        ("(wire, [], cq.Vector(0, 0, 0))", Status.RUNTIME, "displacement must be nonzero"),
        ("(wire, [], cq.Vector(0, nan, 0))", Status.RUNTIME, "displacement must be finite"),
        ("(wire, [], cq.Vector(0, inf, 0))", Status.RUNTIME, "displacement must be finite"),
        ("(wire, [], cq.Vector(inf, 2, 0))", Status.RUNTIME, "displacement must be finite"),
    ],
)
def test_extrusion_refuses_other_forms_before_a_solid_is_requested(
    call: str, status: Status, message: str
) -> None:
    program = _wire_program(_RECTANGLE) + f"cq.Solid.extrudeLinear{call}\n"
    result = run(program + "result = cq.Workplane('XY').box(1, 1, 1)", dialect="cq")
    assert result.status is status
    assert message in result.message


def test_a_short_extrusion_keeps_the_native_refusal() -> None:
    row = _probe("short-normal.native-extrude")
    result = run(_prism_program(_RECTANGLE, 1e-7), dialect="cq")
    assert result.status is Status.ARRIS_REFUSAL
    native = row["gym"]
    assert isinstance(native, Mapping)
    assert result.message == native["message"]
    assert result.refusal is not None
    assert result.refusal.model_dump(mode="json") == native["refusal"]


@pytest.mark.parametrize(
    ("model", "record_id", "marker", "result_expression", "next_call"),
    [
        ("gpt-6.2-astra", "phone_stand_000985_s20260505", "slot = ", "part", "Solid.makeBox"),
        (
            "gpt-6-luna",
            "phone_stand_007788_s20260505",
            "# Panels are angled",
            "make_panel(left_panel, (0, thickness, 0))",
            "Solid.rotate",
        ),
    ],
)
def test_frozen_original_prism_reaches_the_next_call(
    model: str, record_id: str, marker: str, result_expression: str, next_call: str
) -> None:
    archive = _FIXTURES.parent / "benchcad-vision2code" / "matched" / model
    prediction = next(
        row
        for line in (archive / "predictions.jsonl").read_text().splitlines()
        if (row := json.loads(line))["record_id"] == record_id
    )
    reports = {
        row["stage"]: OracleReport.model_validate(row["oracle"])
        for line in (_FIXTURES / "stages.jsonl").read_text().splitlines()
        if (row := json.loads(line))["record_id"] == record_id and row["model"] == model
    }
    source: str = prediction["program"]
    assert hashlib.sha256(source.encode()).hexdigest() == prediction["program_sha256"]
    assert prediction["program_sha256"] == reports["original"].program_sha256
    prefix, found, _ = source.partition(marker)
    assert found
    assert prefix.endswith("\n")
    prism = prefix + f"result = {result_expression}\n"
    assert hashlib.sha256(prism.encode()).hexdigest() == reports["prism"].program_sha256
    expected = reports["prism"].measures
    assert expected is not None
    _check_measures(run(prism, dialect="cq"), expected)
    result = run(source, dialect="cq")
    assert (result.status, result.message) == (Status.UNSUPPORTED_API, next_call)
