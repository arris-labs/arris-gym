"""Exact trim proofs for closed vertical cylinders in native body JSON."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations, pairwise
from typing import NamedTuple

from arris_gym.describe import _native as n
from arris_gym.describe._records import BoundaryGrade

# The pinned native chart encodes cardinal angles as multiples of π/2.
_QUARTER_TURN = Fraction(math.pi / 2)
_CARDINAL = tuple((Fraction(x), Fraction(y)) for x, y in ((1, 0), (0, 1), (-1, 0), (0, -1)))
_FULL_TURN = len(_CARDINAL)


def _quarter_turns(angle: Fraction) -> int:
    turns = angle / _QUARTER_TURN
    n.require(turns.denominator == 1)
    return turns.numerator


@dataclass(frozen=True)
class _Frame:
    origin: n.Point3
    x: n.Point3
    y: n.Point3
    sign: int

    @property
    def x_azimuth(self) -> int:
        return _CARDINAL.index(self.x[:2])

    def plane_point(self, u: Fraction, v: Fraction) -> n.Point3:
        x, y, z = self.origin
        return x + u * self.x[0] + v * self.y[0], y + u * self.x[1] + v * self.y[1], z

    def azimuth(self, angle: int) -> int:
        return (self.x_azimuth + self.sign * angle) % _FULL_TURN

    def radial_point(self, radius: Fraction, angle: int, height: Fraction) -> n.Point3:
        dx, dy = _CARDINAL[self.azimuth(angle)]
        return self.origin[0] + radius * dx, self.origin[1] + radius * dy, height


def _frame(value: object) -> _Frame:
    record = n.record(value, "origin", "x", "y", "z")
    x, y, z = (n.point3(record[key]) for key in ("x", "y", "z"))
    n.require(z[0] == z[1] == 0 and z[2] in (-1, 1))
    sign = int(z[2])
    n.require(x[2] == y[2] == 0 and x[:2] in _CARDINAL and y[:2] == (-sign * x[1], sign * x[0]))
    return _Frame(n.point3(record["origin"]), x, y, sign)


class Cylinder(NamedTuple):
    """The defining coordinates of a proved closed outward cylinder."""

    x: Fraction
    y: Fraction
    radius: Fraction
    bottom: Fraction
    top: Fraction

    def apart(self, other: Cylinder) -> bool:
        """Prove strict separation axially or between the disks in XY."""
        return (
            self.top < other.bottom
            or other.top < self.bottom
            or (self.x - other.x) ** 2 + (self.y - other.y) ** 2 > (self.radius + other.radius) ** 2
        )


@dataclass(frozen=True)
class _Use:
    edge: n.Handle
    direction: int
    vertices: tuple[n.Handle, n.Handle]
    points: tuple[n.Point3, n.Point3]
    curve: object
    pcurve: object
    lo: Fraction
    hi: Fraction


def _use(body: n.NativeBody, value: object) -> _Use:
    fields = n.record(value, "edge", "orientation", "pcurve")
    edge = n.handle(fields["edge"])
    direction = n.sense(fields["orientation"])
    pcurve = body.get("curve2s", n.handle(fields["pcurve"]))
    entity = n.record(body.get("edges", edge), "geometry", "start", "end", "tolerance")
    geometry = n.record(n.record(entity["geometry"], "Curve")["Curve"], "curve", "range")
    limits = n.record(geometry["range"], "lo", "hi")
    lo, hi = n.real(limits["lo"]), n.real(limits["hi"])
    n.require(lo < hi)
    start, end = n.handle(entity["start"]), n.handle(entity["end"])

    def vertex(ref: n.Handle) -> n.Point3:
        return n.point3(n.record(body.get("vertices", ref), "point", "tolerance")["point"])

    return _Use(
        edge,
        direction,
        (start, end),
        (vertex(start), vertex(end)),
        body.get("curves", n.handle(geometry["curve"])),
        pcurve,
        lo,
        hi,
    )


@dataclass(frozen=True)
class _Face:
    side: int
    frame: _Frame
    uses: tuple[_Use, ...]
    radius: Fraction | None


def _face(body: n.NativeBody, ref: object) -> _Face:
    handle, side = n.oriented(ref)
    face = n.record(body.get("faces", handle, unique=True), "surface", "loops", "tolerance")
    loops = n.array(face["loops"])
    n.require(len(loops) == 1)
    uses = tuple(_use(body, v) for v in n.array(n.record(loops[0], "coedges")["coedges"]))
    n.require(bool(uses))
    directed = [use.vertices if use.direction == 1 else use.vertices[::-1] for use in uses]
    n.require(all(end == following for (_, end), (following, _) in _closed_pairs(directed)))
    surface = body.get("surfaces", n.handle(face["surface"]))
    if isinstance(surface, dict) and "Cylinder" in surface:
        cylinder = n.record(n.record(surface, "Cylinder")["Cylinder"], "frame", "radius")
        radius = n.real(cylinder["radius"])
        n.require(side == 1 and radius > 0)
        return _Face(side, _frame(cylinder["frame"]), uses, radius)
    plane = n.record(n.record(surface, "Plane")["Plane"], "frame")
    return _Face(side, _frame(plane["frame"]), uses, None)


def _closed_pairs[T](items: list[T] | tuple[T, ...]) -> tuple[tuple[T, T], ...]:
    return tuple(pairwise((*items, items[0])))


def _circle(use: _Use, cylinder: Cylinder, height: Fraction) -> tuple[_Frame, int, int]:
    data = n.record(n.record(use.curve, "Circle")["Circle"], "frame", "radius")
    frame = _frame(data["frame"])
    n.require(frame.origin == (cylinder.x, cylinder.y, height))
    n.require(n.real(data["radius"]) == cylinder.radius)
    start, end = _quarter_turns(use.lo), _quarter_turns(use.hi)
    n.require(0 < end - start <= _FULL_TURN)
    n.require(
        use.points
        == (
            frame.radial_point(cylinder.radius, start, height),
            frame.radial_point(cylinder.radius, end, height),
        )
    )
    return frame, start, end


def _quarters(frame: _Frame, start: int, end: int) -> list[int]:
    """Use world +Z ordering to label the open sectors between cardinal rays."""
    offset = 0 if frame.sign == 1 else -1
    return [(frame.azimuth(turn) + offset) % _FULL_TURN for turn in range(start, end)]


def _full_turn(quarters: list[int]) -> None:
    n.require(sorted(quarters) == list(range(_FULL_TURN)))


def _cap(cap: _Face, cylinder: Cylinder, outward: int) -> None:
    frame = cap.frame
    height = frame.origin[2]
    n.require(cap.side * frame.sign == outward)
    sectors = []
    for use in cap.uses:
        circle, start, end = _circle(use, cylinder, height)
        n.require(use.direction * circle.sign == frame.sign)
        pcurve = n.record(n.record(use.pcurve, "Circle")["Circle"], "frame", "radius")
        chart = n.record(pcurve["frame"], "origin", "x", "y")
        origin, x, y = (n.point2(chart[key]) for key in ("origin", "x", "y"))
        n.require(n.real(pcurve["radius"]) == cylinder.radius)
        n.require(frame.plane_point(*origin) == circle.origin)
        # An affine image of the chart circle agrees when its center and both basis vectors agree.
        for vector, world in ((x, circle.x), (y, circle.y)):
            u, v = vector
            n.require(
                (u * frame.x[0] + v * frame.y[0], u * frame.x[1] + v * frame.y[1]) == world[:2]
            )
        sectors.extend(_quarters(circle, start, end))
    _full_turn(sectors)


def _wall_use(use: _Use, frame: _Frame, cylinder: Cylinder) -> tuple[n.Point2, n.Point2, str]:
    line = n.record(n.record(use.pcurve, "Line")["Line"], "origin", "direction")
    u, v = n.point2(line["origin"])
    du, dv = n.point2(line["direction"])
    u0, v0 = u + du * use.lo, v + dv * use.lo
    u1, v1 = u + du * use.hi, v + dv * use.hi
    turn0, turn1 = _quarter_turns(u0), _quarter_turns(u1)
    z0, z1 = frame.origin[2] + frame.sign * v0, frame.origin[2] + frame.sign * v1
    if du == 0 and dv != 0:
        generator = n.record(n.record(use.curve, "Line")["Line"], "origin", "direction")
        origin, direction = (n.point3(generator[key]) for key in ("origin", "direction"))
        for parameter, vertex, height in zip((use.lo, use.hi), use.points, (z0, z1), strict=True):
            point = tuple(a + b * parameter for a, b in zip(origin, direction, strict=True))
            n.require(point == vertex == frame.radial_point(cylinder.radius, turn0, height))
        role = "generator"
    else:
        n.require(dv == 0 and abs(du) == 1 and z0 in (cylinder.bottom, cylinder.top))
        circle, start, end = _circle(use, cylinder, z0)
        # The angle at the range start and the direction of travel fix the arc image.
        n.require(du * frame.sign == circle.sign)
        n.require(frame.azimuth(turn0) == circle.azimuth(start))
        n.require(turn1 - turn0 == du * (end - start))
        role = "rim"
    start_point, end_point = (u0, v0), (u1, v1)
    if use.direction == -1:
        start_point, end_point = end_point, start_point
    return start_point, end_point, role


def _wall(
    face: _Face, cylinder: Cylinder, incidence: dict[n.Handle, list[tuple[str, int]]]
) -> list[int]:
    frame = face.frame
    n.require(frame.origin[:2] == cylinder[:2] and face.radius == cylinder.radius)
    spans = []
    for use in face.uses:
        start, end, role = _wall_use(use, frame, cylinder)
        incidence[use.edge].append((role, use.direction))
        spans.append((start, end))
    n.require(len(spans) == 4)
    n.require(all(end == following for (_, end), (following, _) in _closed_pairs(spans)))
    low = min(start[0] for start, _ in spans)
    high = max(start[0] for start, _ in spans)
    bottom, top = sorted((z - frame.origin[2]) * frame.sign for z in cylinder[3:])
    corners = ((low, bottom), (high, bottom), (high, top), (low, top))
    n.require(set(spans) == set(_closed_pairs(corners)))
    start_turn, end_turn = _quarter_turns(low), _quarter_turns(high)
    n.require(0 < end_turn - start_turn <= _FULL_TURN)
    return _quarters(frame, start_turn, end_turn)


def _shell(body: n.NativeBody, ref: object) -> Cylinder:
    handle, side = n.oriented(ref)
    n.require(side == 1)
    shell = n.record(body.get("shells", handle, unique=True), "faces")
    faces = [_face(body, face) for face in n.array(shell["faces"])]
    caps = sorted((face for face in faces if face.radius is None), key=lambda f: f.frame.origin[2])
    walls = [face for face in faces if face.radius is not None]
    n.require(len(caps) == 2 and bool(walls))
    bottom, top = (cap.frame.origin[2] for cap in caps)
    n.require(bottom < top)
    wall = walls[0]
    radius = wall.radius
    if radius is None:
        raise n.Unproved
    cylinder = Cylinder(*wall.frame.origin[:2], radius, bottom, top)
    incidence: dict[n.Handle, list[tuple[str, int]]] = defaultdict(list)
    for cap, outward in zip(caps, (-1, 1), strict=True):
        _cap(cap, cylinder, outward)
        for use in cap.uses:
            incidence[use.edge].append(("cap", use.direction * cap.side))
    _full_turn([sector for face in walls for sector in _wall(face, cylinder, incidence)])
    for uses in incidence.values():
        roles = Counter(role for role, _ in uses)
        n.require(roles == {"cap": 1, "rim": 1} or roles == {"generator": 2})
        n.require(sum(direction for _, direction in uses) == 0)
    return cylinder


def cylinders(data: str) -> tuple[Cylinder, ...] | None:
    """Prove all material components are disjoint, closed cylinders or return no proof."""
    try:
        native = n.NativeBody(data)
        body = n.record(
            native.get("bodies", native.body), "kind", "shells", "free_edges", "free_vertices"
        )
        n.require(
            body["kind"] == "Solid"
            and n.array(body["free_edges"]) == ()
            and n.array(body["free_vertices"]) == ()
        )
        result = tuple(sorted(_shell(native, ref) for ref in n.array(body["shells"])))
        n.require(bool(result) and all(a.apart(b) for a, b in combinations(result, 2)))
        native.complete()
    except n.Unproved:
        return None
    return result


def grade_cylinders(candidate: str, target: str) -> BoundaryGrade:
    """Compare exact defining coordinates after proving both cylinder boundaries."""
    candidate_proof = cylinders(candidate)
    if candidate_proof is None:
        return BoundaryGrade.UNDECIDED
    target_proof = cylinders(target)
    if target_proof is None:
        return BoundaryGrade.UNDECIDED
    return BoundaryGrade.MATCH if candidate_proof == target_proof else BoundaryGrade.DIFFERENT
