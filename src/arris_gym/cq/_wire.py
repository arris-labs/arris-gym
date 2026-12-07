"""CadQuery's standalone polygon wire. Publicly available as `arris_gym.cq.Wire`."""

from __future__ import annotations

import math
from fractions import Fraction
from typing import NoReturn, cast

from arris_gym.cq._forms import census_form
from arris_gym.cq._unsupported import UnsupportedApi, is_python_name
from arris_gym.cq._vector import Vector

type _Point = tuple[Fraction, Fraction]


def _turn(a: _Point, b: _Point, c: _Point) -> Fraction:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _between(a: _Point, b: _Point, c: _Point) -> bool:
    return all(min(lo, hi) <= value <= max(lo, hi) for lo, value, hi in zip(a, b, c, strict=True))


def _intersects(a: _Point, b: _Point, c: _Point, d: _Point) -> bool:
    if any(
        max(p, q) < min(r, s) or max(r, s) < min(p, q)
        for p, q, r, s in zip(a, b, c, d, strict=True)
    ):
        return False
    abc, abd = _turn(a, b, c), _turn(a, b, d)
    cda, cdb = _turn(c, d, a), _turn(c, d, b)
    return min(abc, abd) <= 0 <= max(abc, abd) and min(cda, cdb) <= 0 <= max(cda, cdb)


def _check_outline(corners: tuple[tuple[float, float, float], ...]) -> None:
    # Use the exact values of the supplied coordinates for all geometric predicates.
    points = tuple((Fraction(x), Fraction(z)) for x, _, z in corners)
    edges = tuple(zip(points, points[1:] + points[:1], strict=True))
    if sum(_turn(points[0], a, b) for a, b in edges) == 0:
        raise ValueError("Wire.makePolygon outline must enclose nonzero area")
    for i, (a, b) in enumerate(edges):
        c = edges[(i + 1) % len(edges)][1]
        if _turn(a, b, c) == 0 and not _between(a, b, c):
            raise ValueError("Wire.makePolygon outline has overlapping edges")
        for c, d in edges[i + 2 : -1 if i == 0 else None]:
            if _intersects(a, b, c, d):
                raise ValueError("Wire.makePolygon outline crosses or touches itself")


class _WireType(type):
    @census_form("cq.Wire.makePolygon", [("list",)])
    def makePolygon(cls, listOfVertices: list[Vector], /) -> Wire:
        """Snapshot a simple closed polygon in a world XZ plane.

        Pass a list of vectors at one Y coordinate, with the first corner
        repeated at the end. At least three distinct corners, no other
        repetitions and nonzero area are required. Invalid polygon data
        raises `ValueError`. Other argument forms raise `UnsupportedApi`.

        >>> import arris_gym.cq as cq
        >>> vertices = [cq.Vector(0, 5, 0), cq.Vector(3, 5, 0), cq.Vector(0, 5, 4)]
        >>> isinstance(cq.Wire.makePolygon(vertices + vertices[:1]), cq.Wire)
        True
        """
        wrong_form = "Wire.makePolygon requires a list of Vector vertices"
        if not issubclass(type(listOfVertices), list):
            raise UnsupportedApi(wrong_form)
        stored_vertices = tuple(list.__iter__(listOfVertices))
        if not all(issubclass(type(vertex), Vector) for vertex in stored_vertices):
            raise UnsupportedApi(wrong_form)
        vertices = tuple((vertex.x, vertex.y, vertex.z) for vertex in stored_vertices)
        if not all(math.isfinite(coord) for vertex in vertices for coord in vertex):
            raise ValueError("Wire.makePolygon vertices must be finite")
        if len(vertices) < 4 or vertices[0] != vertices[-1]:
            raise ValueError("Wire.makePolygon needs three corners and an explicit closing vertex")
        corners = vertices[:-1]
        if any(vertex[1] != corners[0][1] for vertex in corners):
            raise ValueError("Wire.makePolygon vertices must share a Y coordinate")
        if len(set(corners)) != len(corners):
            raise ValueError("Wire.makePolygon corners must be distinct")
        _check_outline(corners)
        value = object.__new__(cast("type[Wire]", cls))
        object.__setattr__(value, "_corners", corners)
        return value

    def __getattr__(cls, name: str) -> NoReturn:
        if is_python_name(name):
            raise AttributeError(name)
        raise UnsupportedApi(f"Wire.{name}")


class Wire(metaclass=_WireType):
    """An immutable standalone wire from `Wire.makePolygon`.

    Direct construction, attribute changes and unsupported methods raise
    `UnsupportedApi`. A standalone wire adds nothing to a Workplane stack.
    """

    __slots__ = ("_corners",)
    _corners: tuple[tuple[float, float, float], ...]

    def __new__(cls, *args: object, **kwargs: object) -> Wire:
        raise UnsupportedApi("cq.Wire")

    def __getattr__(self, name: str) -> NoReturn:
        if is_python_name(name):
            raise AttributeError(name)
        raise UnsupportedApi(f"Wire.{name}")

    def __setattr__(self, name: str, value: object) -> NoReturn:
        raise UnsupportedApi(f"Wire.{name}")

    def __delattr__(self, name: str) -> NoReturn:
        raise UnsupportedApi(f"Wire.{name}")
