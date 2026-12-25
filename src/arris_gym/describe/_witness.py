"""Find a proved horizontal patch strictly between another boundary's cap heights."""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise

from ._native import (
    _array,
    _Id,
    _id,
    _Inventory,
    _oriented,
    _record,
    _require,
    _reversed,
    _Unproved,
)

type _Point2 = tuple[Fraction, Fraction]
type _Point3 = tuple[Fraction, Fraction, Fraction]

_ZERO = Fraction(0)
_ONE = Fraction(1)
_FULL_TURN = Fraction(math.tau)


def _number(value: object) -> Fraction:
    if isinstance(value, float) and math.isfinite(value):
        return Fraction(value)
    raise _Unproved


def _xy(value: object) -> _Point2:
    x, y = _array(value)
    return _number(x), _number(y)


def _xyz(value: object) -> _Point3:
    x, y, z = _array(value)
    return _number(x), _number(y), _number(z)


@dataclass(frozen=True)
class _Coedge:
    edge: _Id
    pcurve: _Id
    reversed: bool


@dataclass(frozen=True)
class _FaceOccurrence:
    shell: _Id
    face: _Id
    reversed: bool
    surface: _Id
    loops: tuple[tuple[_Coedge, ...], ...]


def _coedge(value: object) -> _Coedge:
    record = _record(value, "edge", "orientation", "pcurve")
    return _Coedge(_id(record["edge"]), _id(record["pcurve"]), _reversed(record["orientation"]))


def _occurrences(inventory: _Inventory) -> list[_FaceOccurrence]:
    body = _record(
        inventory.resolve("bodies", inventory.body),
        "kind",
        "shells",
        "free_edges",
        "free_vertices",
    )
    _require(body["kind"] == "Solid")
    occurrences = []
    for shell_value in _array(body["shells"]):
        shell, shell_reversed = _oriented(shell_value)
        shell_record = _record(inventory.resolve("shells", shell, occurrence=True), "faces")
        for face_value in _array(shell_record["faces"]):
            face, face_reversed = _oriented(face_value)
            record = _record(
                inventory.resolve("faces", face, occurrence=True), "surface", "loops", "tolerance"
            )
            loops = tuple(
                tuple(_coedge(value) for value in _array(_record(loop, "coedges")["coedges"]))
                for loop in _array(record["loops"])
            )
            occurrences.append(
                _FaceOccurrence(
                    shell,
                    face,
                    inventory.body_reversed ^ shell_reversed ^ face_reversed,
                    _id(record["surface"]),
                    loops,
                )
            )
    return occurrences


@dataclass(frozen=True)
class _Trim:
    start: _Id
    end: _Id
    low: Fraction
    high: Fraction
    spatial: object
    chart: object


def _trim(inventory: _Inventory, coedge: _Coedge) -> _Trim:
    edge = _record(inventory.resolve("edges", coedge.edge), "geometry", "start", "end", "tolerance")
    geometry = _record(edge["geometry"], "Curve")
    curve = _record(geometry["Curve"], "curve", "range")
    limits = _record(curve["range"], "lo", "hi")
    low, high = _number(limits["lo"]), _number(limits["hi"])
    _require(low < high)
    return _Trim(
        _id(edge["start"]),
        _id(edge["end"]),
        low,
        high,
        inventory.resolve("curves", _id(curve["curve"])),
        inventory.resolve("curve2s", coedge.pcurve),
    )


def _point(inventory: _Inventory, vertex: _Id) -> _Point3:
    return _xyz(_record(inventory.resolve("vertices", vertex), "point", "tolerance")["point"])


@dataclass(frozen=True)
class _HorizontalPlane:
    origin: _Point3
    normal: Fraction

    def lift(self, xy: _Point2) -> _Point3:
        x, y, z = self.origin
        return x + xy[0], y + self.normal * xy[1], z


def _plane(value: object) -> _HorizontalPlane:
    plane = _record(_record(value, "Plane")["Plane"], "frame")
    frame = _record(plane["frame"], "origin", "x", "y", "z")
    _, _, normal = _xyz(frame["z"])
    _require(
        abs(normal) == 1
        and _xyz(frame["x"]) == (_ONE, _ZERO, _ZERO)
        and _xyz(frame["y"]) == (_ZERO, normal, _ZERO)
        and _xyz(frame["z"]) == (_ZERO, _ZERO, normal)
    )
    return _HorizontalPlane(_xyz(frame["origin"]), normal)


def _disc(inventory: _Inventory, plane: _HorizontalPlane, coedge: _Coedge) -> None:
    trim = _trim(inventory, coedge)
    # The pinned native format encodes the complete turn as [0, binary64 tau].
    _require(
        not coedge.reversed
        and trim.start == trim.end
        and (trim.low, trim.high) == (_ZERO, _FULL_TURN)
    )
    circle = _record(_record(trim.spatial, "Circle")["Circle"], "frame", "radius")
    spatial = _record(circle["frame"], "origin", "x", "y", "z")
    chart_circle = _record(_record(trim.chart, "Circle")["Circle"], "frame", "radius")
    chart = _record(chart_circle["frame"], "origin", "x", "y")
    radius = _number(circle["radius"])
    _require(
        radius > 0
        and _number(chart_circle["radius"]) == radius
        and _xyz(spatial["origin"]) == plane.origin
        and _xyz(spatial["x"]) == (_ONE, _ZERO, _ZERO)
        and _xyz(spatial["y"]) == (_ZERO, plane.normal, _ZERO)
        and _xyz(spatial["z"]) == (_ZERO, _ZERO, plane.normal)
        and _xy(chart["origin"]) == (_ZERO, _ZERO)
        and _xy(chart["x"]) == (_ONE, _ZERO)
        and _xy(chart["y"]) == (_ZERO, _ONE)
        and _point(inventory, trim.start) == plane.lift((radius, _ZERO))
    )


def _rectangle(inventory: _Inventory, plane: _HorizontalPlane, loop: tuple[_Coedge, ...]) -> None:
    sides = []
    for coedge in loop:
        trim = _trim(inventory, coedge)
        line = _record(_record(trim.spatial, "Line")["Line"], "origin", "direction")
        origin, direction = _xyz(line["origin"]), _xyz(line["direction"])
        pcurve = _record(_record(trim.chart, "Line")["Line"], "origin", "direction")
        u, v = _xy(pcurve["origin"])
        du, dv = _xy(pcurve["direction"])
        _require(
            (du == 0) != (dv == 0)
            and origin == plane.lift((u, v))
            and direction == (du, plane.normal * dv, _ZERO)
        )
        start = (u + du * trim.low, v + dv * trim.low)
        end = (u + du * trim.high, v + dv * trim.high)
        _require(
            _point(inventory, trim.start) == plane.lift(start)
            and _point(inventory, trim.end) == plane.lift(end)
        )
        sides.append(
            (trim.end, trim.start, end, start)
            if coedge.reversed
            else (trim.start, trim.end, start, end)
        )
    for current, following in pairwise([*sides, sides[0]]):
        _require(current[1] == following[0] and current[3] == following[2])
    corners = {start for _, _, start, _ in sides}
    _require(
        len(corners) == 4 and len({x for x, _ in corners}) == len({y for _, y in corners}) == 2
    )
    _require(sum(a[0] * b[1] - a[1] * b[0] for _, _, a, b in sides) > 0)


def _interior_horizontal_witness(native_json: str, low: float, high: float) -> float | None:
    """Find a nonzero checked disc or rectangle between the proved plate's cap heights.

    The caller writes native JSON from a fresh body that passed Full with
    zero unchecked items. A witness resolves a reachable face and its
    oppositely directed edge uses independently of whole-body trim evidence.
    """
    try:
        inventory = _Inventory(native_json)
        occurrences = _occurrences(inventory)
    except ValueError:
        return None

    incident: dict[_Id, list[tuple[_Id, _Id, bool]]] = {}
    for occurrence in occurrences:
        for loop in occurrence.loops:
            for coedge in loop:
                incident.setdefault(coedge.edge, []).append(
                    (occurrence.shell, occurrence.face, occurrence.reversed ^ coedge.reversed)
                )

    for occurrence in occurrences:
        try:
            plane = _plane(inventory.resolve("surfaces", occurrence.surface))
            _require(low < plane.origin[2] < high and len(occurrence.loops) == 1)
            (loop,) = occurrence.loops
            _require(len(loop) in (1, 4))
            for coedge in loop:
                uses = incident[coedge.edge]
                _require(
                    len(uses) == 2
                    and any(
                        shell == occurrence.shell
                        and face != occurrence.face
                        and reversed_ != (occurrence.reversed ^ coedge.reversed)
                        for shell, face, reversed_ in uses
                    )
                )
            if len(loop) == 1:
                _disc(inventory, plane, loop[0])
            else:
                _rectangle(inventory, plane, loop)
            return float(plane.origin[2])
        except ValueError:
            continue
    return None
