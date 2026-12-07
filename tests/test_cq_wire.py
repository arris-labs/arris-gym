"""Standalone polygon wires and placed solids in the CadQuery program worker."""

import doctest
import json
from collections.abc import Sequence
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from arris_gym import Status, run
from arris_gym.cq import _wire

_FIXTURES = Path(__file__).parent / "fixtures" / "cq-wire"
_RECTANGLE = [(0, 5, 0), (3, 5, 0), (3, 5, 4), (0, 5, 4)]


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
    result = run(_wire_program(points) + "result = cq.Workplane().box(1, 1, 1)", dialect="cq")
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
