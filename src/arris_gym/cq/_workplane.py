"""`Workplane`: a plane, a stack of objects and the workplane it came from.

ADR-0007. Every call returns a new `Workplane`; none changes one in place.
Private: `arris_gym.cq` exports `Workplane`.
"""

from __future__ import annotations

import functools
import math
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import combinations
from typing import Concatenate, NoReturn, cast, overload

import arris
import arris.build

from arris_gym.cq._draft import disc_draft, rect_draft
from arris_gym.cq._forms import census_form, kind_of, numbers_of, shape_of
from arris_gym.cq._plane import Plane
from arris_gym.cq._profile_limits import CLOSE_GAP, MAX_CURVED_SIDES
from arris_gym.cq._selector import (
    AXIS_SELECTORS,
    NO_FACES,
    NO_SUITABLE_EDGES,
    SELECTORS,
    Edges,
    Faces,
    RevolveSeams,
    Seam,
    edges_of_faces,
    edges_of_solid,
    edges_of_unified_solid,
    plane_on_faces,
    seams_of,
    select_edges,
    select_faces,
)
from arris_gym.cq._sketch import Sketch
from arris_gym.cq._solid import Solid
from arris_gym.cq._unsupported import UnsupportedApi, is_python_name
from arris_gym.cq._vector import Vector, cross, dot, sub

__all__ = ["Workplane", "is_python_name"]

# The default named plane; the constructor admits the measured corpus planes.
_XY = "XY"


def _zx() -> arris.build.Workplane:
    """CadQuery's `ZX` plane: local x along world +z, y along +x, normal +y."""
    return arris.build.Workplane((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))


# CadQuery 2.3.0's named planes the subset admits, each an `arris.build`
# workplane with the same frame (`Plane.named`, PROVENANCE.md).
_NAMED_PLANES: dict[str, Callable[[], arris.build.Workplane]] = {
    _XY: arris.build.Workplane.XY,
    "YZ": arris.build.Workplane.YZ,
    "XZ": arris.build.Workplane.XZ,
    "ZX": _zx,
}
# CadQuery's degrees-to-radians factor, applied as it applies it (one
# multiplication by pi / 180): not a tolerance.
_RADIANS_PER_DEGREE = math.pi / 180.0
# The factor CadQuery's `Solid.revolve` turns degrees into radians by,
# `2 * pi / 360.0` (`occ_impl/shapes.py`), kept apart from `transformed`'s
# so each call rounds as CadQuery's does: not a tolerance.
_REVOLVE_RADIANS_PER_DEGREE = 2 * math.pi / 360.0
# One whole turn in radians, the angle `sphere`'s half disc and `cskHole`'s
# cone's triangle are revolved by: not a tolerance.
_FULL_TURN = 2 * math.pi
# `cskHole`'s angle, in degrees, both ends included. Its half runs from -90 to
# 180, across the pole of CadQuery's `tan(angle / 2)` at a half of 90: the cone
# has a positive height only from 0 to `_CSK_NO_HEIGHT`, and a negative one at
# both ends, as the oracle reads them (`runtime-csk-angle-minus-180` and
# `runtime-csk-angle-360`).
# Outside the range the tangent repeats and the oracle builds the cone of the
# angle 360 degrees nearer, which no program asks for (`unsupported-csk-*`;
# ADR-0018 rule 4 and its amendment).
_CSK_ANGLES = (-180.0, 360.0)
# From this angle up, to the top of `_CSK_ANGLES`, the cone's height is
# negative, as it is below zero (the oracle's "negative or null height").
_CSK_NO_HEIGHT = 180.0
# Effective CadQuery 2.3.0 / OCCT 7.9.3 endpoint gap for mirrorY's
# line wires in plane units (ADR-0028, mirror-y-join-limit).
_MIRROR_JOIN_GAP = 1e-7
# `arris`'s `bounds` is a conservative box, wider than the body by this much on
# every side (measured on boxes of 1 to 40,000 and a cylinder: 2e-7, absolute).
# CadQuery's `largestDimension` is the diagonal of the tight box, so `hole`
# takes the padding off before it measures one: a bore that ends inside the
# part is as long as CadQuery's (`ok-push-points-3-tuple-above`).
_BOUNDS_PAD = 2e-7
# CadQuery's `polarArray` takes the angle for a full turn when it is within this
# many degrees of a multiple of 360 (its `TOL`, `cq.py`, read in ADR-0019).
_FULL_TURN_TOLERANCE = 1e-6
_ZERO = Vector(0, 0, 0)
_SKETCH_TO_VECTOR = "Cannot convert object type '<class 'cadquery.sketch.Sketch'>' to vector"
_WIRE_TO_VECTOR = "Cannot convert object type '<class 'cadquery.occ_impl.shapes.Wire'>' to vector"

_NO_SOLID = "Cannot find a solid on the stack or in the parent chain"
_NO_WIRES = "No pending wires present"
_Bounds = tuple[tuple[float, float, float], tuple[float, float, float]]
_UV = tuple[float, float]
_XYZ = tuple[float, float, float]


def _loses_bounds_pad(value: float) -> bool:
    """Whether rounding at this scale can lose the kernel's bounds padding."""
    return math.isfinite(value) and math.ulp(value) > _BOUNDS_PAD


@dataclass(frozen=True)
class _Segment:
    """One drawn segment of a pending path, in plane coordinates.

    A straight line to `to` when `via` is `None`, else a circular arc to
    `to` through `via` (`threePointArc`'s middle point).
    """

    to: tuple[float, float]
    via: tuple[float, float] | None = None

    def ending_at(self, to: tuple[float, float]) -> _Segment:
        """This segment of the same kind, ending at `to` instead."""
        return _Segment(to, self.via)

    def built(self) -> arris.Segment:
        """The kernel's segment: `Segment.arc` takes the end first, then the middle point."""
        if self.via is None:
            return arris.Segment.line(self.to)
        return arris.Segment.arc(self.to, self.via)


@dataclass(frozen=True)
class _Disc(arris.build.Sketch):
    """The sketch of one `circle`: a `Sketch` that also knows its centre and radius.

    A second `circle` on a stack holding one is CadQuery's `eachpoint` over
    the first wire, whose `Center()` is this centre: a concentric circle, and
    `extrude` builds both pending wires as a ring.
    """

    center: tuple[float, float] = (0.0, 0.0)
    radius: float = 0.0


@dataclass(frozen=True)
class _Rect(arris.build.Sketch):
    """One rectangle and the dimensions needed to test a concentric wire."""

    center: tuple[float, float] = (0.0, 0.0)
    width: float = 0.0
    height: float = 0.0

    @classmethod
    def draw(
        cls,
        plane: arris.build.Workplane,
        width: float,
        height: float,
        centre: tuple[float, float],
    ) -> _Rect:
        """Draw a rectangle and retain its placement for later consumers."""
        sketch = plane.rect(width, height, center=centre)
        return cls(sketch.plane, sketch.outer, sketch.holes, centre, width, height)


def _strictly_contains(outer: _Disc | _Rect, inner: _Disc | _Rect) -> bool:
    """Containment for positive, concentric profiles in the same plane frame."""
    if isinstance(inner, _Disc):
        return isinstance(outer, _Rect) and 0 < inner.radius < min(outer.width, outer.height) / 2
    if min(inner.width, inner.height) <= 0:
        return False
    if isinstance(outer, _Disc):
        return math.hypot(inner.width / 2, inner.height / 2) < outer.radius
    return inner.width < outer.width and inner.height < outer.height


def _nested_section(first: _Disc | _Rect, second: _Disc | _Rect) -> arris.build.Sketch:
    """Make the inner profile a hole in the outer, regardless of drawing order."""
    if _strictly_contains(first, second):
        outer, inner = first, second
    elif _strictly_contains(second, first):
        outer, inner = second, first
    else:
        raise UnsupportedApi("Workplane profiles without strict containment")
    return _NestedRect(outer.plane, outer.outer, (inner.outer,))


@dataclass(frozen=True)
class _NestedRect(arris.build.Sketch):
    """Nested profiles with at least one rectangle (ADR-0024)."""


@dataclass(frozen=True)
class _Slot(arris.build.Sketch):
    """A slot wire whose revolution with existing stock is outside the subset."""

    @classmethod
    def draw(
        cls,
        plane: arris.build.Workplane,
        length: float,
        diameter: float,
        angle: float,
        centre: _UV = (0.0, 0.0),
    ) -> _Slot:
        sketch = plane.slot(length, diameter, center=centre, angle=angle)
        return cls(sketch.plane, sketch.outer, sketch.holes)


@dataclass(frozen=True, kw_only=True)
class _Polygon(arris.build.Sketch):
    """A polygon with its vertices in drawing order for loft correspondence."""

    vertices: tuple[_UV, ...]


def _slot_centerline(u: float, v: float, aim: float, half_run: float) -> tuple[_UV, _UV]:
    du, dv = half_run * math.cos(aim), half_run * math.sin(aim)
    return (u - du, v - dv), (u + du, v + dv)


def _side(a: _UV, b: _UV, p: _UV) -> float:
    """The signed determinant of p relative to the directed line from a to b."""
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def _within_segment_distance(p: _UV, a: _UV, b: _UV, distance: float) -> bool:
    """Whether p is within distance of the finite segment from a to b."""
    du, dv = b[0] - a[0], b[1] - a[1]
    span = math.hypot(du, dv)
    if span == 0:
        return math.dist(p, a) <= distance
    ux, uy = du / span, dv / span
    along = (p[0] - a[0]) * ux + (p[1] - a[1]) * uy
    if along <= 0:
        return math.dist(p, a) <= distance
    if along >= span:
        return math.dist(p, b) <= distance
    return abs((p[1] - a[1]) * ux - (p[0] - a[0]) * uy) <= distance


def _slots_touch(first: tuple[_UV, _UV], second: tuple[_UV, _UV], diameter: float) -> bool:
    """Equal-width slots touch when their centerlines approach within one diameter."""
    a, b = first
    c, d = second
    # A closest pair includes an endpoint unless the segments cross.
    c_side, d_side = sorted((_side(a, b, c), _side(a, b, d)))
    a_side, b_side = sorted((_side(c, d, a), _side(c, d, b)))
    if c_side < 0 < d_side and a_side < 0 < b_side:
        return True
    return any(
        _within_segment_distance(p, start, end, diameter)
        for p, start, end in ((a, c, d), (b, c, d), (c, a, b), (d, a, b))
    )


@dataclass(frozen=True)
class _Points:
    """A stack of points `pushPoints`, `rarray` or `polarArray` put on the plane.

    The points are in its local coordinates.

    Each is `(u, v, w)`: x and y in the plane's own axes, `w` the offset along
    its normal (0 when the program gave two numbers). Never empty: CadQuery's
    `pushPoints([])` is an empty stack, which `eachpoint` treats as the plane's
    origin, so `pushPoints` leaves a stack with no object for it.
    """

    points: tuple[tuple[float, float, float], ...]
    angles: tuple[float, ...] = ()  # Radians, empty for unrotated points.


@dataclass(frozen=True)
class _PlacedProfiles:
    """Ordered profiles drawn at a stack of points for extrusion or cutting."""

    sketches: tuple[arris.build.Sketch, ...]
    kind: str
    # Rectangles and slots translate the sketch frame to each point.
    points: tuple[_UV, ...] = ()


@dataclass(frozen=True)
class _PendingWire:
    """A placed sketch, its carry context and a reference for distant through-cuts."""

    sketch: arris.build.Sketch
    through_origin: _XYZ | None
    across_plane: bool = False

    @property
    def through_plane(self) -> arris.build.Workplane:
        plane = self.sketch.plane
        if self.through_origin is None:
            return plane
        return arris.build.Workplane(self.through_origin, plane.x, plane.y, plane.z)


@dataclass(frozen=True)
class _TranslatedRectangle:
    """The visible rectangle and its separate wire pending at the drawing placement."""

    visible: arris.build.Sketch
    pending: _PendingWire


@dataclass(frozen=True)
class _Path:
    """A pending path in plane coordinates: its start and the segments drawn from it.

    A path with no segment is a `moveTo` point with nothing drawn yet
    (`polyline` refuses a list of one, so only `moveTo` makes it). `close`
    turns it into an `arris.build.Sketch`.
    """

    start: tuple[float, float]
    segments: tuple[_Segment, ...] = ()

    @property
    def end(self) -> tuple[float, float]:
        """Where the next segment starts: the last segment's end, else the start."""
        return self.segments[-1].to if self.segments else self.start

    def to(self, x: float, y: float) -> _Path:
        """This path with a straight segment on to `(x, y)`."""
        return _Path(self.start, (*self.segments, _Segment((float(x), float(y)))))

    def arc(self, via: tuple[float, float], to: tuple[float, float]) -> _Path:
        """This path with a circular arc on to `to` through `via`."""
        return _Path(self.start, (*self.segments, _Segment(to, via)))


class _CenterPoint(_Path):
    """The origin point left by center, with no pending path."""


@dataclass(frozen=True, kw_only=True)
class _ClosedPath(arris.build.Sketch):
    """A drawn loop with its control points' range along the workplane's x direction."""

    u_range: tuple[float, float]
    vertices: tuple[_UV, ...] | None


class _MirroredPath(_ClosedPath):
    """A joined profile whose straight seams are simplified for sweeping."""


def _polygon_vertices(sketch: arris.build.Sketch) -> tuple[_UV, ...] | None:
    """The start of each straight edge in drawing order, for a loft section."""
    if isinstance(sketch, _Rect):
        u, v = sketch.center
        a, b = sketch.width / 2, sketch.height / 2
        return ((u - a, v - b), (u + a, v - b), (u + a, v + b), (u - a, v + b))
    if isinstance(sketch, _Polygon | _ClosedPath):
        return sketch.vertices
    return None


def _wire_centroid(points: tuple[_XYZ, ...]) -> _XYZ:
    """The centre of mass of the wire, weighting edge midpoints by length."""
    ends = points[1:] + points[:1]
    lengths = [math.dist(a, b) for a, b in zip(points, ends, strict=True)]
    perimeter = math.fsum(lengths)
    if perimeter == 0:
        return points[0]
    x, y, z = (
        math.fsum(
            length * ((a[i] + b[i]) / 2) for a, b, length in zip(points, ends, lengths, strict=True)
        )
        / perimeter
        for i in range(3)
    )
    return (x, y, z)


def _paired_polygon(
    first: arris.build.Sketch,
    first_vertices: tuple[_UV, ...],
    second: arris.build.Sketch,
    second_vertices: tuple[_UV, ...],
) -> arris.build.Sketch:
    """Pair polygon vertices by wire-centred distances, as measured in ADR-0026."""
    a = tuple(first.plane.point(*p) for p in first_vertices)
    b = tuple(second.plane.point(*p) for p in second_vertices)
    delta = sub(_wire_centroid(a), _wire_centroid(b))
    normal = first.plane.z
    along = dot(normal, delta)
    dx, dy, dz = (d - n * along for d, n in zip(delta, normal, strict=True))
    shifted = tuple((x + dx, y + dy, z + dz) for x, y, z in b)
    count = len(b)

    def cost(order: tuple[int, int]) -> float:
        start, direction = order
        return sum(
            math.dist(point, shifted[(start + i * direction) % count]) for i, point in enumerate(a)
        )

    # Visit starts in drawing order, forward then backward, keeping the first
    # minimum. Move the seam and winding only, leaving the section in place.
    start, direction = min(((i, sign) for i in range(count) for sign in (1, -1)), key=cost)
    if (start, direction) == (0, 1):
        return second
    return second.plane.polygon(
        tuple(second_vertices[(start + i * direction) % count] for i in range(count))
    )


def _loft_sections(
    first: arris.build.Sketch, second: arris.build.Sketch
) -> tuple[arris.build.Sketch, arris.build.Sketch]:
    """Align the two verified section kinds for the pinned smooth loft."""
    if isinstance(first, _MirroredPath):
        # The oracle loft retains the axis vertices of the joined wire.
        # See loft-after-mirror in mirrors/contexts.json.
        raise UnsupportedApi("Workplane.loft on a mirrored path")
    if isinstance(first, _Disc) and isinstance(second, _Disc):
        model = arris.build.default_model()
        delta = sub(second.plane.point(*second.center), first.plane.point(*first.center))
        if (
            math.dist(first.plane.z, second.plane.z) > model.angular_tolerance
            or math.hypot(*cross(delta, first.plane.z)) > model.tolerance
        ):
            raise UnsupportedApi("Workplane.loft on circles without a common directed axis")
        if first.plane.x == second.plane.x:
            return first, second
        # Match the circle starts so an in-plane turn of the frame leaves a
        # cone or cylinder. The second circle's centre and plane stay fixed.
        plane = arris.build.Workplane.of(
            second.plane.point(*second.center), second.plane.z, first.plane.x
        )
        return first, plane.circle(second.radius)
    a, b = _polygon_vertices(first), _polygon_vertices(second)
    if a is None or b is None or len(a) != len(b):
        raise UnsupportedApi(
            "Workplane.loft requires coaxial circles or straight-sided polygons "
            "with matching edge counts"
        )
    return first, _paired_polygon(first, a, second, b)


def _revolve_seams(
    solid: arris.build.Solid,
    sketch: arris.build.Sketch,
    plane: arris.build.Workplane,
    start_at: _XYZ,
    end_at: _XYZ,
    start: _XYZ,
) -> RevolveSeams | None:
    """Place seams on the drawing side for the verified cylinder and rivet profiles."""
    if (
        not isinstance(sketch, _ClosedPath)
        or sketch.plane != plane
        or start_at[0] != end_at[0]
        or start_at[2] != 0.0
        or end_at[2] != 0.0
        or any(v not in (-1.0, 0.0, 1.0) for v in (*plane.x, *plane.y))
    ):
        return None
    lo, hi = sketch.u_range
    if lo == start_at[0] < hi:
        sign = 1.0
    elif lo < start_at[0] == hi:
        sign = -1.0
    else:
        return None
    model = solid.model
    kinds = sorted(model.surface(face).kind for face in model.faces(solid.body))
    if kinds not in (
        ["cylinder", "plane", "plane"],
        ["cylinder", "plane", "plane", "sphere"],
        ["cylinder", "plane", "plane", "torus"],
    ):
        return None
    # A cylinder has two rims and a line seam. The head adds a rim and an arc seam.
    if len(edges_of_solid(solid)) != (3 if len(kinds) == 3 else 5):
        return None
    axial = next(k for k, v in enumerate(plane.y) if abs(v) == 1.0)
    x, y, z = plane.x
    return RevolveSeams(solid, start, axial, (sign * x, sign * y, sign * z))


def _what(selected: Faces | Edges) -> str:
    """`faces` or `edges`: what a stack of selected objects holds, for a message."""
    return "faces" if isinstance(selected, Faces) else "edges"


def _sharp_inward_shell(solid: arris.build.Solid, openings: Sequence[arris.Face]) -> bool:
    """Certify the stock shapes whose inward arc joins stay sharp (ADR-0029)."""
    model, body = solid.model, solid.body
    faces = model.faces(body)
    surfaces = [model.surface(face) for face in faces]
    curves = [model.curve(edge) for edge in model.edges(body)]
    if all(curve.kind == "line" for curve in curves):
        points = [model.point(vertex) for vertex in model.vertices(body)]
        # Each plane must support the whole stock on its inward side.
        for surface in surfaces:
            origin, normal = surface.origin, surface.normal
            if surface.kind != "plane" or origin is None or normal is None:
                return False
            if any(dot(sub(point, origin), normal) > model.tolerance for point in points):
                return False
        return True
    # A full cylinder with one flat end selected. A partial cylinder, a
    # developable wall trimmed at an angle, and a ring need separate evidence.
    if len(openings) != 1 or len(faces) != 3 or len(curves) != 3:
        return False
    caps = [face for face, surface in zip(faces, surfaces, strict=True) if surface.kind == "plane"]
    if len(caps) != 2 or openings[0] not in caps:
        return False
    side, surface = next(
        (face, surface) for face, surface in zip(faces, surfaces, strict=True) if face not in caps
    )
    axis = surface.axis
    if surface.kind != "cylinder" or side.reversed or axis is None:
        return False
    rims = [curve for curve in curves if curve.kind == "circle" and curve.start == curve.end]
    return len(rims) == 2 and all(
        rim.axis is not None and math.hypot(*cross(rim.axis, axis)) <= model.angular_tolerance
        for rim in rims
    )


def _uv(point: object, refusal: str) -> tuple[float, float]:
    """A drawn point as plane coordinates: two numbers, else outside the subset.

    CadQuery also takes three (the third along the normal) and a `Vector`;
    a path that leaves its plane is not one the subset draws. `refusal` is
    the `UnsupportedApi` message, `{}` standing for what the point is.
    """
    pair = numbers_of(point, (2,))
    if pair is None:
        raise UnsupportedApi(refusal.format(shape_of(point)))
    return (pair[0], pair[1])


def _axis_point(point: object) -> _XYZ:
    """A `revolve` axis point as numbers: two or three, else outside the subset."""
    numbers = numbers_of(point, (2, 3))
    if numbers is None:
        shape = shape_of(point)
        of = f"tuple of {shape}" if shape.endswith(" numbers") else shape
        raise UnsupportedApi(f"Workplane.revolve(num, {of})")
    return (numbers[0], numbers[1], numbers[2] if len(numbers) == 3 else 0.0)


def _refuse_on_translated_rectangle[**P, R](
    method: Callable[Concatenate[Workplane, P], R],
) -> Callable[Concatenate[Workplane, P], R]:
    """Guard operations that do not consume a translated rectangle."""

    form = f"Workplane.{method.__name__}"

    @functools.wraps(method)
    def checked(self: Workplane, /, *args: P.args, **kwargs: P.kwargs) -> R:
        self._refuse_translated_rectangle(form)
        return method(self, *args, **kwargs)

    return checked


def _check_extrusion_context[**P](
    method: Callable[Concatenate[Workplane, P], Workplane],
) -> Callable[Concatenate[Workplane, P], Workplane]:
    """Check explicit extrusion keywords before their defaults are bound."""

    @functools.wraps(method)
    def checked(self: Workplane, /, *args: P.args, **kwargs: P.kwargs) -> Workplane:
        if kwargs:
            self._refuse_translated_rectangle("Workplane.extrude")
        if "both" in kwargs:
            self._refuse_sketch("Workplane.extrude(both=bool)")
        return method(self, *args, **kwargs)

    return checked


class Workplane:
    """CadQuery's `Workplane` over `arris.build`: a frozen value.

    It holds its plane (an `arris.build.Workplane`), its **stack** (the
    objects its call made, newest last) and its parent (the workplane it was
    called on, `None` for one made by `cq.Workplane(...)`). Guarantees: no
    call changes a `Workplane`; a name the subset lacks raises
    `UnsupportedApi` naming it (`Workplane.text`), never `AttributeError`;
    setting an attribute raises `UnsupportedApi` too, and a copy is the
    workplane itself. Admits `"XY"` (x +x, y +y, normal +z), `"YZ"`
    (x +y, y +z, normal +x), `"XZ"` (x +x, y +z, normal -y) and `"ZX"`
    (x +z, y +x, normal +y); refuses other named planes. `origin`, three
    numbers in world coordinates, moves the plane's origin there and keeps
    its axes, as CadQuery's `Plane.named` does; any other `origin` is
    outside the subset. `Workplane(obj=solid)` starts with that solid or
    compound on the world XY plane and a fresh drawing context.
    A solid prepared with `Solid.clean()` supplies unified edge selection.
    `Workplane(plane)` takes an explicit `cq.Plane` as its sole argument
    and starts an empty stack and a fresh drawing context on its axes.

    >>> import arris_gym.cq as cq
    >>> wp = cq.Workplane("XY")
    >>> try:
    ...     wp.text("arris", 5, 1)
    ... except cq.UnsupportedApi as error:
    ...     print(error)
    Workplane.text

    >>> solid = cq.Workplane("YZ", origin=(1, 2, 3)).box(2, 4, 6).val()
    >>> cq.Workplane(obj=solid).translate((-1, -2, -3)).val().BoundingBox().center
    Vector: (0.0, 0.0, 0.0)

    >>> explicit = cq.Plane(origin=(2, 3, 5), xDir=(0, 1, 0), normal=(1, 0, 0))
    >>> cq.Workplane(explicit).box(2, 4, 6).val().BoundingBox().center
    Vector: (2.0, 3.0, 5.0)
    """

    __slots__ = (
        "_carried",
        "_parent",
        "_plane",
        "_revolve_seams",
        "_seams",
        "_stack",
        "_through_plane",
        "_unified_edge_solid",
    )

    _plane: arris.build.Workplane
    _stack: tuple[object, ...]
    _parent: Workplane | None
    _carried: tuple[_PendingWire, ...]
    _through_plane: arris.build.Workplane | None
    _revolve_seams: RevolveSeams | None
    # Explicit cleanup and rounded drafts use unified face boundaries for edges.
    _unified_edge_solid: arris.build.Solid | None
    # Where Open CASCADE puts the seam of each cylinder this chain built, or
    # one of its operands did; `None` once a call made a seam no record places
    # (ADR-0020 rule 2, amended). `edges` reads it.
    _seams: tuple[Seam, ...] | None

    @overload
    def __init__(self, inPlane: str, /, *, origin: tuple[float, float, float] = ...) -> None: ...

    @overload
    def __init__(self, inPlane: Plane, /) -> None: ...

    @overload
    def __init__(self, /, *, obj: Solid) -> None: ...

    @census_form(
        "cq.Workplane",
        [("str",)],
        keywords={"origin": ("tuple",)},
        keyword_only={"obj": ("Solid",)},
        positional_only=[("Plane",)],
        runtime_aliases=((Solid, "Solid"), (Plane, "Plane")),
    )
    def __init__(
        self,
        inPlane: str | Plane = _XY,
        /,
        *,
        origin: tuple[float, float, float] = (0, 0, 0),
        obj: Solid | None = None,
    ) -> None:
        if obj is not None and not issubclass(type(obj), Solid):
            raise UnsupportedApi("cq.Workplane requires a solid for obj")
        if issubclass(type(inPlane), Plane):
            plane = cast(Plane, inPlane)._plane
        else:
            if type(inPlane) is not str or inPlane not in _NAMED_PLANES:
                # Another class can have the same kind name as Plane.
                refused = repr(inPlane) if issubclass(type(inPlane), str) else kind_of(inPlane)
                raise UnsupportedApi(f"cq.Workplane({refused})")
            at = numbers_of(origin, (3,))
            if at is None:
                # CadQuery also takes two numbers (z = 0); the corpora write three.
                shape = shape_of(origin)
                of = f"tuple of {shape}" if shape.endswith(" numbers") else shape
                raise UnsupportedApi(f"cq.Workplane(str; origin={of})")
            named = _NAMED_PLANES[inPlane]()
            plane = arris.build.Workplane((at[0], at[1], at[2]), named.x, named.y, named.z)
        object.__setattr__(self, "_plane", plane)
        object.__setattr__(self, "_stack", () if obj is None else (obj._solid,))
        object.__setattr__(self, "_parent", None)
        object.__setattr__(self, "_carried", ())
        object.__setattr__(self, "_seams", () if obj is None else obj._seams)
        object.__setattr__(self, "_revolve_seams", None)
        unified = obj._solid if obj is not None and obj._unified_edges else None
        object.__setattr__(self, "_unified_edge_solid", unified)
        object.__setattr__(self, "_through_plane", None)

    def _derive(self, *objects: object) -> Workplane:
        """A new workplane on this one's plane, `objects` its stack, this one its parent."""
        child = object.__new__(Workplane)
        object.__setattr__(child, "_plane", self._plane)
        object.__setattr__(child, "_stack", objects)
        object.__setattr__(child, "_parent", self)
        object.__setattr__(child, "_carried", self._carried)
        object.__setattr__(child, "_seams", self._seams)
        object.__setattr__(child, "_revolve_seams", self._revolve_seams)
        object.__setattr__(child, "_unified_edge_solid", self._unified_edge_solid)
        object.__setattr__(child, "_through_plane", self._through_plane)
        return child

    def _with_seams(self, seams: tuple[Seam, ...] | None) -> Workplane:
        """This workplane, just derived, with `seams` added to its chain's; `None` forgets all.

        Called only on a workplane a call has just made and not yet returned.
        """
        known = None if self._seams is None or seams is None else self._seams + seams
        object.__setattr__(self, "_seams", known)
        return self

    def _derive_on(
        self,
        plane: arris.build.Workplane,
        *objects: object,
        through_plane: arris.build.Workplane | None = None,
    ) -> Workplane:
        """A new workplane on `plane`, `objects` its stack, this one its parent."""
        child = self._derive(*objects)
        object.__setattr__(child, "_plane", plane)
        object.__setattr__(child, "_through_plane", through_plane)
        return child

    def _solids(self) -> tuple[arris.build.Solid, ...]:
        """The solids on the stack, in stack order: no call puts more than one there.

        A CadQuery compound, several solids that do not meet, is one solid
        whose body holds a shell per piece (ADR-0016): `fuse` and `cut`
        return it so.
        """
        return tuple(o for o in self._stack if isinstance(o, arris.build.Solid))

    def _base_solid(self) -> arris.build.Solid | None:
        """The solid a combining call acts on: the nearest in this chain, else `None`.

        CadQuery looks at this workplane's stack, then its parent's, and so
        on, and fuses with a compound as with a solid.
        """
        node: Workplane | None = self
        while node is not None:
            solids = node._solids()
            if solids:
                return solids[0]
            # A `faces` or `edges` stack keeps the solid they were selected from.
            kept = [o for o in node._stack if isinstance(o, Faces | Edges)]
            if kept:
                return kept[0].solid
            node = node._parent
        return None

    def _combined(self, new: arris.build.Solid) -> Workplane:
        """A workplane on this plane with `new` fused into the chain's solid, if any.

        Where the two are disjoint, `fuse` returns one solid with the shells
        of both: CadQuery's compound of two solids (ADR-0016).
        """
        base = self._base_solid()
        if base is None:
            return self._derive(new)
        return self._derive(base.fuse(new))

    def _pending_sketch(self, form: str) -> arris.build.Sketch:
        """The one sketch the stack holds, which `extrude` and `revolve` consume.

        Raises `UnsupportedApi` naming `form`, the call that consumes it, for
        selected faces, a stack of points and circles at points, and
        `ValueError` (CadQuery's words, `runtime`) for any other stack.
        """
        self._refuse_sketch(form)
        self._refuse_selected(form)
        if any(isinstance(o, _Points) for o in self._stack):
            raise UnsupportedApi(f"{form} on a stack of points")
        for obj in self._stack:
            if isinstance(obj, _PlacedProfiles):
                raise UnsupportedApi(f"{form} on {obj.kind} at points")
        sketches = [o for o in self._stack if isinstance(o, arris.build.Sketch)]
        if len(sketches) != 1 or len(self._stack) != 1:
            raise ValueError(_NO_WIRES)
        return sketches[0]

    def _visible_wires(self) -> tuple[_PendingWire, ...]:
        """The pending wires held directly on the stack, in drawing order."""
        profile = self._stack[0] if len(self._stack) == 1 else None
        reference = self._through_plane
        origin = reference.origin if reference is not None else None
        if isinstance(profile, _PlacedProfiles):
            if reference is not None and profile.points:
                return tuple(
                    _PendingWire(sketch, reference.point(u, v))
                    for sketch, (u, v) in zip(profile.sketches, profile.points, strict=True)
                )
            return tuple(_PendingWire(sketch, origin) for sketch in profile.sketches)
        if isinstance(profile, arris.build.Sketch):
            return (_PendingWire(profile, origin),)
        return ()

    def _wires(self, form: str) -> tuple[_PendingWire, ...]:
        """Keep carried profiles first and check the consumer's section count.

        Wires carried by `center` alone can mix with visible disjoint discs.
        See `unsupported-center-nested-circles` for a section that needs nesting.
        """
        visible = self._visible_wires()
        if any(wire.across_plane for wire in self._carried):
            # Plane changes collect loft sections. The sweep operations only
            # model one wire in this context (lofts/plane-change-contexts.json).
            wires = self._carried + visible
            if form != "Workplane.center" and len(wires) != 1:
                raise UnsupportedApi(f"{form} on multiple wires carried across plane changes")
            return wires
        for carried in self._carried:
            first = carried.sketch
            for wire in visible:
                second = wire.sketch
                if isinstance(first, _Disc) and isinstance(second, _Disc):
                    if (
                        form in ("Workplane.center", "Workplane.cutThruAll")
                        and carried.through_origin is not None
                        and wire.through_origin is not None
                    ):
                        a = carried.through_plane.point(*first.center)
                        b = wire.through_plane.point(*second.center)
                    else:
                        a = first.plane.point(*first.center)
                        b = second.plane.point(*second.center)
                    if math.dist(a, b) > abs(first.radius) + abs(second.radius):
                        continue
                raise UnsupportedApi(f"{form} on multiple wires carried across center")
        return self._carried + visible

    def _plane_change_section(self, form: str) -> _PendingWire | None:
        """Admit a single closed disc, rectangle, polygon or path on the stack."""
        wires = self._visible_wires()
        if len(wires) == 1 and not wires[0].sketch.holes and not isinstance(wires[0].sketch, _Slot):
            return replace(wires[0], across_plane=True)
        self._refuse_pending(form)
        return None

    def _carry_section(self, section: _PendingWire | None) -> Workplane:
        """Append a wire to a plane change's newly derived result."""
        if section is not None:
            object.__setattr__(self, "_carried", (*self._carried, section))
        return self

    def _sweep_sketches(self, form: str) -> tuple[arris.build.Sketch, ...]:
        """Sketches for a linear sweep, whose direction comes from the active plane."""
        wires = self._wires(form)
        for wire in wires:
            if not wire.across_plane:
                continue
            normal_gap = math.dist(wire.sketch.plane.z, self._plane.z)
            if normal_gap > arris.build.default_model().angular_tolerance:
                # The oracle uses the active normal after a tilt. See
                # tilt-extrude and tilt-cutBlind in lofts/plane-change-contexts.json.
                raise UnsupportedApi(f"{form} on a carried wire with a different normal")
        return tuple(wire.sketch for wire in wires) or (self._pending_sketch(form),)

    def _consume_wires(self) -> Workplane:
        """Clear consumed wires on a newly derived result."""
        object.__setattr__(self, "_carried", ())
        return self

    def _pen(self) -> _Path:
        """The path a `lineTo` or a `threePointArc` goes on from: the last object, or the origin.

        CadQuery reads the last object only: a drawn path goes on from its
        end, a `moveTo` point starts one, an empty stack starts at the
        origin. Anything else is CadQuery's `RuntimeError` (`runtime`).
        """
        if not self._stack:
            return _Path((0.0, 0.0))
        last = self._stack[-1]
        if isinstance(last, Faces | Edges):
            raise UnsupportedApi(f"Workplane.lineTo on selected {_what(last)}")
        if isinstance(last, _Points):
            raise UnsupportedApi("Workplane.lineTo on a stack of points")
        if isinstance(last, _PlacedProfiles):
            raise UnsupportedApi(f"Workplane.lineTo on {last.kind} at points")
        if isinstance(last, _Path):
            return last
        if isinstance(last, Sketch):
            raise RuntimeError(_SKETCH_TO_VECTOR)
        if isinstance(last, _MirroredPath):
            raise RuntimeError(_WIRE_TO_VECTOR)
        kind = "Sketch" if isinstance(last, arris.build.Sketch) else type(last).__name__
        raise RuntimeError(f"Cannot convert object type '{kind}' to vector")

    def _has_sketch(self) -> bool:
        return len(self._stack) == 1 and isinstance(self._stack[0], Sketch)

    def _refuse_sketch(self, form: str) -> None:
        if self._has_sketch():
            raise UnsupportedApi(f"{form} on a sketch")

    def _refuse_selected(self, form: str) -> None:
        """Raise `UnsupportedApi` naming `form` when the stack holds selected faces or edges."""
        for o in self._stack:
            if isinstance(o, Faces | Edges):
                raise UnsupportedApi(f"{form} on selected {_what(o)}")

    def _refuse_pending(self, form: str) -> None:
        """Raise `UnsupportedApi` naming `form` when the stack holds a pending wire.

        CadQuery keeps every pending wire in a context the whole chain
        shares and builds them together; the subset holds one on the stack,
        so a call that would start a second beside it is outside it. Faces a
        selector kept are refused the same way: what a call does on them is
        CadQuery's `eachpoint` or `_getFaces`, which the subset does not model.
        """
        self._refuse_selected(form)
        if any(isinstance(o, _Points) for o in self._stack):
            raise UnsupportedApi(f"{form} on a stack of points")
        if any(
            isinstance(o, (_Path, _PlacedProfiles, arris.build.Sketch))
            and not isinstance(o, _CenterPoint)
            for o in self._stack
        ):
            raise UnsupportedApi(f"{form} on a pending wire")

    def _refuse_translated_rectangle(self, form: str) -> None:
        if self._stack and isinstance(self._stack[0], _TranslatedRectangle):
            raise UnsupportedApi(f"{form} on a translated rectangle")

    def _operand(self, other: object, form: str) -> tuple[arris.build.Solid, ...]:
        """The solids of the workplane given to `union` or `cut`; `form` names the call."""
        if not isinstance(other, Workplane):
            raise UnsupportedApi(f"{form} with {type(other).__name__}")
        other._refuse_translated_rectangle(form)
        for o in other._stack:
            if isinstance(o, Faces | Edges):
                raise UnsupportedApi(f"{form} with selected {_what(o)}")
        solids = other._solids()
        if not solids:
            raise ValueError(f"{form} was given a Workplane holding no solid")
        return solids

    @census_form("Workplane.transformed", keywords={"rotate": ("call",), "offset": ("call",)})
    @_refuse_on_translated_rectangle
    def transformed(self, rotate: Vector = _ZERO, offset: Vector = _ZERO) -> Workplane:
        """A workplane moved to `offset` and turned by `rotate`, its stack empty.

        `offset` is a point in this workplane's coordinates. `rotate` is three
        angles in degrees, right-handed about this workplane's own x, y and z
        axes; the turn is CadQuery's matrix product Rx·Ry·Rz, so the z angle
        acts first and every axis is this workplane's, not the turned one's.
        A zero rotation leaves the axes exactly as they were.
        A single closed disc, rectangle, polygon or path keeps its world
        placement as a pending section. Other pending profiles, open paths
        and stacks of points raise `UnsupportedApi`.

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").transformed(
        ...     offset=cq.Vector(1, 2, 3), rotate=cq.Vector(0, 0, 0)
        ... )
        >>> [round(c, 9) for c in wp.box(2, 2, 2)._solids()[0].measure().centroid]
        [1.0, 2.0, 3.0]
        """
        if isinstance(rotate, Sketch) or isinstance(offset, Sketch):
            # A Sketch has the census kind "call" (`unsupported-sketch-transformed-vector`).
            raise UnsupportedApi("Workplane.transformed requires Vector arguments")
        section = self._plane_change_section("Workplane.transformed")
        plane = self._plane
        turned = plane
        # Each `rotated` turns about a fixed world direction through the
        # origin, so applying z, then y, then x about the parent's axes gives
        # Rx·Ry·Rz (CadQuery's `Plane.rotated`, `occ_impl/geom.py`).
        for degrees, axis in ((rotate.z, plane.z), (rotate.y, plane.y), (rotate.x, plane.x)):
            turned = turned.rotated(degrees * _RADIANS_PER_DEGREE, axis)
        origin = plane.point(offset.x, offset.y, offset.z)
        reference = None
        if rotate.x == rotate.y == 0:
            prior = self._through_plane
            if prior is not None or _loses_bounds_pad(offset.z):
                at = (prior or plane).point(offset.x, offset.y)
                reference = arris.build.Workplane(at, turned.x, turned.y, turned.z)
        return self._derive_on(
            arris.build.Workplane(origin, turned.x, turned.y, turned.z), through_plane=reference
        )._carry_section(section)

    @census_form("Workplane.workplane", keywords={"offset": ("num",)})
    @_refuse_on_translated_rectangle
    def workplane(self, offset: float = 0.0) -> Workplane:
        """A new workplane `offset` along this one's normal, its axes kept, its stack empty.

        On an empty stack it starts from this workplane's origin. On a stack
        holding one solid it starts from the plane through that solid's
        centroid: this origin moved along the normal to the centroid's height,
        not to the centroid itself (CadQuery's `centerOption="ProjectedOrigin"`,
        read on the oracle: `ok-workplane-*`). The solid stays in the chain
        for the next call to fuse with. A compound counts as one solid, its
        centroid that of all its pieces (CadQuery's `Shape.Center`, read on the
        oracle: `ok-workplane-on-compound`). On a single closed disc,
        rectangle, polygon or path, the origin moves along the normal and the
        section keeps its world placement. Other pending profiles and open
        paths raise `UnsupportedApi`.

        On a stack `faces` made, one planar face gives the plane of that
        face (ADR-0017 rule 3): its normal the face's outward normal, its x
        `(0, 0, 1)` crossed with it (+x for a normal along z), its origin
        this workplane's origin projected onto the face's plane. The solid
        stays in the chain. Several planar faces with a common outward normal
        that pass CadQuery's co-planar test in every order place the plane at
        their area-weighted offset (ADR-0022). One unified cylinder, cone,
        sphere or torus face places the plane through its centre of mass,
        normal to the surface at the centre's foot. The origin again projects
        from this workplane. A missing foot raises `RuntimeError`. An unstable
        foot or an unsupported surface raises `UnsupportedApi`.
        Mixed planar and curved or distinct curved faces raise CadQuery's
        `ValueError` (`runtime`), as do planar faces that fail its co-planar
        test whichever face comes first.
        An order-dependent or uncertain planar selection raises
        `UnsupportedApi`. An `offset`
        on faces moves the plane that far along its normal, as it does on a
        solid (read on the oracle: `ok-faces-workplane-offset-*`).

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").box(2, 2, 2).workplane(offset=3)
        >>> wp._plane.origin
        (0.0, 0.0, 3.0)
        >>> wp = cq.Workplane("XY").box(2, 2, 2).faces(">Z").workplane()
        >>> wp._plane.origin
        (0.0, 0.0, 1.0)
        >>> wp = cq.Workplane("XY").box(2, 2, 2).faces(">Z").workplane(offset=2)
        >>> wp._plane.origin
        (0.0, 0.0, 3.0)
        """
        if self._has_sketch():
            raise ValueError("Needs a face or a vertex or point on a work plane")
        kept = [o for o in self._stack if isinstance(o, Faces)]
        if kept:
            (selected,) = kept
            plane = plane_on_faces(selected.groups, self._plane, selected.solid.model)
            # As on a solid below: moved along the unit normal, axes kept.
            n = plane.z
            at = (
                plane.origin[0] + n[0] * offset,
                plane.origin[1] + n[1] * offset,
                plane.origin[2] + n[2] * offset,
            )
            reference = plane if _loses_bounds_pad(offset) else None
            if self._through_plane is not None and (
                n == self._plane.z or n == (-self._plane.z[0], -self._plane.z[1], -self._plane.z[2])
            ):
                reference = arris.build.Workplane(self._through_plane.origin, plane.x, plane.y, n)
            return self._derive_on(
                arris.build.Workplane(at, plane.x, plane.y, n), through_plane=reference
            )
        section = self._plane_change_section("Workplane.workplane")
        plane = self._plane
        o, n = plane.origin, plane.z
        if section is not None or not self._stack or isinstance(self._stack[0], _CenterPoint):
            center = o
        else:
            # The remaining stack holds one solid.
            (solid,) = self._stack
            assert isinstance(solid, arris.build.Solid)
            center = solid.measure().centroid
        # As CadQuery does it: the origin projected onto the plane through
        # `center` (`Vector.projectToPlane`), then moved by `offset` along the
        # unit normal (`Workplane.workplane`, `cq.py`).
        height = (o[0] - center[0]) * n[0] + (o[1] - center[1]) * n[1] + (o[2] - center[2]) * n[2]
        projected = (o[0] - n[0] * height, o[1] - n[1] * height, o[2] - n[2] * height)
        at = (
            projected[0] + n[0] * offset,
            projected[1] + n[1] * offset,
            projected[2] + n[2] * offset,
        )
        # Projection and offset both follow this normal. Preserve a point on
        # its line before separate rounding of the translated coordinates
        # can shift the line sideways.
        reference = self._through_plane
        if reference is None and (_loses_bounds_pad(height) or _loses_bounds_pad(offset)):
            reference = plane
        return self._derive_on(
            arris.build.Workplane(at, plane.x, plane.y, n), through_plane=reference
        )._carry_section(section)

    @census_form("Workplane.faces", [("str",)])
    @_refuse_on_translated_rectangle
    def faces(self, selector: str) -> Workplane:
        """The faces of the solid on the stack that CadQuery's `selector` keeps.

        `selector` is one of `>X <X >Y <Y >Z <Z`: the faces whose centre of
        mass lies furthest along (`>`) or least along (`<`) the axis, every one
        within CadQuery's `1e-4` of the first of its cluster. Faces of the same
        surface and sense joined by an edge rank as one by their area-weighted
        centre (ADR-0022). The kept groups form the one object on the new
        stack, in CadQuery's order. The solid stays in the
        chain, and `workplane()` places a plane on them (ADR-0017). On a stack
        of selected faces a selector ranks those faces only, as CadQuery's does
        (ADR-0018 rule 5; `ok-ctx-faces-on-faces-*`): a single face stays
        whatever the second selector. Raises `UnsupportedApi` for any other
        selector or if the error bound on a face's centre of mass can change
        the ranking (ADR-0022 rule 1). A stack with no solid (empty, a
        `moveTo` point, a drawn path or a sketch, whose
        objects have no faces) raises CadQuery's `ValueError` (`runtime`),
        read on the oracle: `runtime-faces-on-*`. Where the solid is a compound
        the faces of every piece are candidates (`ok-faces-compound-*`).

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").box(2, 4, 6).faces("<X")
        >>> len(wp._stack[0].groups)
        1
        """
        if selector not in AXIS_SELECTORS:
            raise UnsupportedApi(f"Workplane.faces({selector!r})")
        if any(isinstance(o, Edges) for o in self._stack):
            raise UnsupportedApi("Workplane.faces on selected edges")
        kept = [o for o in self._stack if isinstance(o, Faces)]
        if kept:
            # CadQuery ranks the stacked faces only (ADR-0018 rule 5).
            (prior,) = kept
            return self._derive(
                Faces(prior.solid, select_faces(prior.solid, selector, prior.groups))
            )
        solids = self._solids()
        if not solids:
            # No object on the stack has a face: CadQuery's selector is handed
            # an empty list, even where the chain holds a solid further up.
            raise ValueError(NO_FACES)
        (solid,) = solids
        return self._derive(Faces(solid, select_faces(solid, selector)))

    @census_form("Workplane.edges", [], alternatives=[[("str",)]])
    @_refuse_on_translated_rectangle
    def edges(self, selector: str | None = None) -> Workplane:
        """The edges of the stack's solid or faces that CadQuery's `selector` keeps (ADR-0020).

        With no `selector` every edge is kept. `selector` is one of `>X <X >Y
        <Y >Z <Z`: the edges whose centre of mass lies furthest along (`>`) or
        least along (`<`) the axis, every one within CadQuery's `1e-4` of the
        first of its cluster, in ascending key; `|X`, `|Y` or `|Z`: the line
        edges parallel to the axis (a circle or arc never, a seam line when it
        is parallel); or `>Z or <Z`: both ends' edges, each once. Candidates are
        the solid's edges, the boundary edges of the unified faces `faces` kept
        (each edge once, in first-encounter order), or the edges a selector kept
        before. Explicit cleanup and rounded drafts use the boundaries of unified
        faces on the solid. A compound's edges are those of every piece.
        The selection is the one object on the new
        stack, which `fillet` and `chamfer` take; the solid stays in the chain.
        A degenerate edge is no candidate. The chain records where Open CASCADE
        places seams on cylinders and verified full revolves (ADR-0020 rule 2).
        Raises `UnsupportedApi` for any other selector and where the
        selection depends on an edge's place arris does not decide as CadQuery's
        kernel does (a seam no record places on a face about another axis, an
        ellipse arc or B-spline edge able to reach the kept cluster).
        A parallel selection also raises if it depends on a conical seam's
        direction. A selection that depends on joining split boundary edges
        of a unified face raises as well.
        A selector on an empty stack raises CadQuery's `ValueError`
        (`runtime`), as `faces` does.

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").box(2, 4, 6).edges(">Z")
        >>> len(wp._stack[0].edges)
        4
        """
        if selector is not None and selector not in SELECTORS:
            raise UnsupportedApi(f"Workplane.edges({selector!r})")
        for o in self._stack:
            if isinstance(o, Edges):
                kept = select_edges(
                    o.solid, o.edges, selector, self._seams, revolve=self._revolve_seams
                )
                return self._derive(Edges(o.solid, kept))
            if isinstance(o, Faces):
                candidates, fragments = edges_of_faces(o.solid, o.groups)
                kept = select_edges(
                    o.solid,
                    candidates,
                    selector,
                    self._seams,
                    fragments=fragments,
                    revolve=self._revolve_seams,
                )
                return self._derive(Edges(o.solid, kept))
        solids = self._solids()
        if solids:
            (solid,) = solids
            candidates, fragments = self._edge_candidates(solid)
            kept = select_edges(
                solid,
                candidates,
                selector,
                self._seams,
                fragments=fragments,
                revolve=self._revolve_seams,
            )
            return self._derive(Edges(solid, kept))
        if selector is not None and (
            not self._stack or self._has_sketch() or isinstance(self._stack[0], _CenterPoint)
        ):
            # No object on the stack has an edge: CadQuery's selector is handed
            # an empty list, even where the chain holds a solid further up.
            raise ValueError(NO_FACES)
        self._refuse_sketch("Workplane.edges")
        raise UnsupportedApi(
            "Workplane.edges on "
            + ("an empty stack" if not self._stack else "a stack that holds no solid")
        )

    def _edge_candidates(
        self, solid: arris.build.Solid
    ) -> tuple[tuple[arris.Edge, ...], frozenset[int]]:
        """Use unified face boundaries for the solid marked for unified edge selection."""
        if solid is self._unified_edge_solid:
            return edges_of_unified_solid(solid)
        return edges_of_solid(solid), frozenset()

    def _blended(
        self,
        form: str,
        value: float,
        none_selected: str,
        blend: Callable[[arris.build.Solid, list[arris.Edge], float], arris.build.Solid],
    ) -> Workplane:
        """The chain's solid blended at the stack's edges in one call (ADR-0020 rule 5).

        The edges come from the stack's selection or the boundaries of its
        faces or solid. A blend that needs to join fragments of a unified face
        boundary raises `UnsupportedApi`.
        Raises, in CadQuery's order, `ValueError` (`runtime`) for a chain with
        no solid, then for no edges (`none_selected`, CadQuery's words), then for
        a list of seams alone. Seams are dropped otherwise. `value` goes to
        `blend` as written, so a value arris refuses is `arris_refusal`.
        """
        base = self._base_solid()
        if base is None:
            raise ValueError(_NO_SOLID)
        candidates: tuple[arris.Edge, ...] = ()
        for o in self._stack:
            if isinstance(o, Edges):
                candidates = o.edges
                continue
            if isinstance(o, Faces):
                candidates, fragments = edges_of_faces(o.solid, o.groups)
            elif isinstance(o, arris.build.Solid):
                candidates, fragments = self._edge_candidates(o)
            else:
                self._refuse_pending(form)
                continue
            if fragments:
                raise UnsupportedApi(f"{form} on a split unified face boundary")
        if not candidates:
            raise ValueError(none_selected)
        model = base.model
        # A seam has one face on both sides: arris refuses it, Open CASCADE passes over it.
        blendable = [e for e in candidates if len(model.faces_of(base.body, e)) != 1]
        if not blendable:
            raise ValueError(NO_SUITABLE_EDGES)
        return self._derive(blend(base, blendable, value))

    @census_form("Workplane.fillet", [("num",)])
    @_refuse_on_translated_rectangle
    def fillet(self, radius: float) -> Workplane:
        """The chain's solid with the stack's edges rounded to `radius`, in one call (ADR-0020).

        Uses the selected edges, the boundaries of the selected unified faces,
        or the edges of the stacked solid, including all pieces of a compound.
        On solids using unified edge selection, including those from `clean()`,
        only unified face boundary edges are candidates. A blend that needs to
        join fragments of a unified face boundary raises `UnsupportedApi`
        (ADR-0040, `split-fragment-blend`). A seam, an edge with one face on both
        sides, is passed over as in Open CASCADE. A stack of seams alone, a
        chain with no solid or a stack with no edge raises CadQuery's
        `ValueError` (`runtime`). `radius` goes to arris as written. Zero, a
        negative radius and one past what the edge's faces allow give
        `arris_refusal`, where CadQuery raises `StdFail_NotDone`.

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").box(10, 8, 4).edges("|Z").fillet(1)
        >>> round(wp._solids()[0].measure().volume, 6)
        316.566371
        """
        return self._blended(
            "Workplane.fillet",
            radius,
            "Fillets requires that edges be selected",
            lambda solid, edges, value: solid.fillet(edges, value),
        )

    @census_form("Workplane.chamfer", [("num",)])
    @_refuse_on_translated_rectangle
    def chamfer(self, length: float) -> Workplane:
        """The chain's solid with the stack's edges bevelled by `length`, in one call (ADR-0020).

        Uses the same edge selection as `fillet`, including unified face
        boundaries on solids from `clean()` and `UnsupportedApi` when the blend
        needs to join boundary fragments (ADR-0040, `split-fragment-blend`).
        Seams are passed over. A chain with no solid, a stack with no edge and a
        stack of seams alone raise CadQuery's `ValueError` (`runtime`, ADR-0020
        rule 5). `length` goes to arris as written. Zero, a negative length and
        one past what the edge's faces allow give `arris_refusal`, where
        CadQuery raises `StdFail_NotDone`.

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").box(10, 8, 4).edges("|Z").chamfer(1)
        >>> round(wp._solids()[0].measure().volume, 6)
        312.0
        """
        return self._blended(
            "Workplane.chamfer",
            length,
            "Chamfer requires that edges be selected",
            lambda solid, edges, value: solid.chamfer(edges, value),
        )

    @census_form("Workplane.shell", [("num",)])
    @_refuse_on_translated_rectangle
    def shell(self, thickness: float) -> Workplane:
        """Offset the nearest solid inward, opening the faces on this stack (ADR-0029).

        A negative thickness hollows convex planar stock or a circular cylinder
        opened at a flat end. With no selected faces, convex planar stock gains
        a sealed cavity. The result stacks one solid on this plane, and the
        caller's selection remains available on its own branch.
        Raises `ValueError` for missing stock and `RuntimeError` for stock with
        multiple boundary shells. The kernel validates zero, non-finite and
        infeasible inward thicknesses. Outward arc joins, stock without verified
        join equivalence, explicit join arguments and a visible pending wire
        or drawn path raise `UnsupportedApi` (see `shell-pending-wire`).

        >>> import arris_gym.cq as cq
        >>> cup = cq.Workplane("XY").box(10, 8, 6).faces(">Z").shell(-1)
        >>> round(cup._solids()[0].measure().volume, 6)
        240.0
        """
        base = self._base_solid()
        if base is None:
            raise ValueError(_NO_SOLID)
        if len(base.model.shells(base.body)) != 1:
            raise RuntimeError("BRep_API: command not done")
        if self._visible_wires() or any(
            isinstance(obj, _Path) and obj.segments for obj in self._stack
        ):
            raise UnsupportedApi("Workplane.shell on a pending wire or drawn path")
        openings = [
            face
            for selected in self._stack
            if isinstance(selected, Faces)
            for group in selected.groups
            for face in group
        ]
        if math.isfinite(thickness) and thickness != 0:
            if thickness > 0:
                raise UnsupportedApi("Workplane.shell with outward arc joins")
            if not _sharp_inward_shell(base, openings):
                raise UnsupportedApi("Workplane.shell on stock without verified inward joins")
        return self._derive(base.shell(openings, abs(thickness)))

    @census_form("Workplane.pushPoints", [("list",)])
    @_refuse_on_translated_rectangle
    def pushPoints(self, pntList: Sequence[object]) -> Workplane:
        """A stack of the points of `pntList`, in this workplane's local coordinates.

        Each point is a tuple or list of two numbers (x and y in the plane's
        own axes, as `moveTo` takes them) or three (the third its offset along
        the normal). The solid stays in the chain for the next call, `hole`
        for one, to act on: it bores at every point (ADR-0018 rules 1 and 2).
        An empty list leaves an empty stack, which bores at the plane's
        origin, as CadQuery's does (read on the oracle:
        `ok-push-points-empty`). A point that is not two or three numbers
        (one number, a `Vector`) ends `UnsupportedApi`: CadQuery's error
        there comes from inside its `Vector`, not from a check of the value.
        A stack that holds selected faces, a pending wire or a drawn path is
        outside the subset, as for `moveTo`; a stack of points is replaced.

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").box(2, 2, 2).faces(">Z").workplane()
        >>> wp.pushPoints([(0.5, 0.5), [-0.5, -0.5]])._stack[0].points
        ((0.5, 0.5, 0.0), (-0.5, -0.5, 0.0))
        """
        if not any(isinstance(o, _Points) for o in self._stack):
            self._refuse_pending("Workplane.pushPoints")
        points: list[tuple[float, float, float]] = []
        for point in pntList:
            numbers = numbers_of(point, (2, 3))
            if numbers is None:
                raise UnsupportedApi(
                    f"Workplane.pushPoints(list with a point of {shape_of(point)})"
                )
            points.append((numbers[0], numbers[1], numbers[2] if len(numbers) == 3 else 0.0))
        if not points:
            return self._derive()
        return self._derive(_Points(tuple(points)))

    @census_form("Workplane.rarray", [("num",)] * 4)
    @_refuse_on_translated_rectangle
    def rarray(self, xSpacing: float, ySpacing: float, xCount: int, yCount: int) -> Workplane:
        """A stack of the points of a grid, centred on this workplane's origin.

        CadQuery's points in its order, by its expressions: `xSpacing * i`
        plus `-xSpacing * (xCount - 1) * 0.5` for `i` in `range(xCount)`
        (the outer loop) and the same in y for `j` in `range(yCount)`, in the
        plane's own axes. The solid stays in the chain for the next call to
        act on, as after `pushPoints` (ADR-0019 rule 1): a bore at every
        point, `circle` at every point. A spacing of zero or less or a count
        under 1 raises `ValueError` (`runtime`) in CadQuery's words; a count
        that is not an `int` passes that check and raises `TypeError` from
        `range`, as CadQuery's does (`runtime-rarray-*`). A stack that holds
        selected faces, a pending wire or a drawn path is outside the subset,
        as for `pushPoints`; a stack of points is replaced.

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").box(2, 2, 2).faces(">Z").workplane()
        >>> wp.rarray(1, 2, 2, 2)._stack[0].points
        ((-0.5, -1.0, 0.0), (-0.5, 1.0, 0.0), (0.5, -1.0, 0.0), (0.5, 1.0, 0.0))
        """
        if xSpacing <= 0 or ySpacing <= 0 or xCount < 1 or yCount < 1:
            raise ValueError("Spacing and count must be > 0 ")
        if not any(isinstance(o, _Points) for o in self._stack):
            self._refuse_pending("Workplane.rarray")
        x_offset = -xSpacing * (xCount - 1) * 0.5
        y_offset = -ySpacing * (yCount - 1) * 0.5
        points = tuple(
            (float(xSpacing * i + x_offset), float(ySpacing * j + y_offset), 0.0)
            for i in range(xCount)
            for j in range(yCount)
        )
        return self._derive(_Points(points))

    @census_form("Workplane.polarArray", [("num",)] * 4)
    @_refuse_on_translated_rectangle
    def polarArray(self, radius: float, startAngle: float, angle: float, count: int) -> Workplane:
        """A stack of the points of a polar array on a circle about this workplane's origin.

        CadQuery's points by its expressions (ADR-0019 rule 2): the step is
        `angle / count` on a full turn (`angle` within `_FULL_TURN_TOLERANCE`
        degrees of a multiple of 360, of either sign), else `angle / (count -
        1)`; point `i` is at `phi = math.radians(startAngle + step * i)`,
        `(radius * cos(phi), radius * sin(phi))`, in the plane's own axes. So
        a partial turn has both its ends, one point sits at `startAngle`, and
        a negative radius puts each point across the centre. The array angle
        rotates each rectangle or slot about its own point. The stack
        acts as `pushPoints`' (`hole` at each point, `circle` at each, and
        the contexts `rarray` refuses). A `count` under 1 raises `ValueError`
        (`runtime`) with the count verbatim, as in CadQuery; one that is not an
        `int` raises `TypeError` from `range`, as there
        (`runtime-polar-array-*`). `fill=` and `rotate=` end `unsupported_api`.

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").box(2, 2, 2).faces(">Z").workplane()
        >>> [round(u, 9) + 0.0 for u, _, _ in wp.polarArray(1, 0, 360, 4)._stack[0].points]
        [1.0, 0.0, -1.0, 0.0]
        """
        if count < 1:
            raise ValueError(f"At least 1 element required, requested {count}")
        if not any(isinstance(o, _Points) for o in self._stack):
            self._refuse_pending("Workplane.polarArray")
        if abs(math.remainder(angle, 360.0)) < _FULL_TURN_TOLERANCE:
            step = angle / count
        else:
            step = angle / (count - 1) if count > 1 else 0.0
        angles = tuple(math.radians(startAngle + step * i) for i in range(count))
        points = tuple((radius * math.cos(phi), radius * math.sin(phi), 0.0) for phi in angles)
        # The orientation of a circular seam from a polar point is still unknown.
        return self._derive(_Points(points, angles))._with_seams(None)

    @census_form("Workplane.hole", [("num",)], keywords={"depth": ("num",)})
    @_refuse_on_translated_rectangle
    def hole(self, diameter: float, depth: float | None = None) -> Workplane:
        """The chain's solid with a hole of `diameter` bored from the plane, as CadQuery bores it.

        The hole is a cylinder that starts at one point and runs against the
        plane's normal for `depth`, or with none for the diagonal of the
        solid's box, so it reaches through any material below the plane and
        leaves what lies above it (CadQuery's `hole`: `cutEach` of a cylinder
        of `depth` or `largestDimension()`, read on the oracle: `ok-hole-*`).
        A `depth` short of the part's thickness bores a blind hole, and one at
        or past it a through one (`ok-hole-depth-*`); `depth` is the keyword
        only, as the census writes it. The point is
        the plane's origin on an empty stack (after `workplane()`), the point
        of a lone `moveTo` on that plane, or the centre of mass of a solid on
        the stack, in all three coordinates (read on the oracle: `ok-hole-on-*`).
        On a stack of points (`pushPoints`) it is bored at every one, all in
        one cut, as CadQuery's `cutEach` does (ADR-0018 rule 2; read on the
        oracle: `ok-push-points-*`). The result is the one solid on the new
        stack, a compound where the hole splits the part (ADR-0016). A zero
        `diameter` cuts nothing, as in CadQuery. Raises `ValueError`
        (`runtime`) in CadQuery's words for a chain without a solid and for a
        negative diameter, for a `depth` of zero or less (CadQuery's
        `Standard_ConstructionError`, which it raises before a zero diameter
        cuts nothing: `runtime-hole-depth-*`), and `UnsupportedApi` for
        selected faces or a drawn path or sketch on the stack: CadQuery bores
        at their centres.

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").box(2, 2, 2).faces(">Z").workplane().hole(1)
        >>> round(wp._solids()[0].measure().volume, 6)
        6.429204
        >>> wp = cq.Workplane("XY").box(2, 2, 2).faces(">Z").workplane().hole(1, depth=1)
        >>> round(wp._solids()[0].measure().volume, 6)
        7.214602
        """
        base, centres = self._bore_sites("Workplane.hole")
        named = (
            f"Workplane.hole({diameter})"
            if depth is None
            else (f"Workplane.hole({diameter}, depth={depth})")
        )
        if depth is not None and depth <= 0:
            raise ValueError(
                f"{named}: a depth not positive (CadQuery's Standard_ConstructionError)"
            )
        if diameter < 0:
            raise ValueError(
                f"{named}: a negative diameter (CadQuery's Standard_ConstructionError)"
            )
        if diameter == 0:
            return self._derive(base)
        if depth is None:
            depth = self._bore_length(self._bore_bounds(base))
        return self._cut_bores(base, centres, [(diameter / 2.0, depth)])

    @census_form("Workplane.cboreHole", [("num",)] * 3)
    @_refuse_on_translated_rectangle
    def cboreHole(self, diameter: float, cboreDiameter: float, cboreDepth: float) -> Workplane:
        """The chain's solid with a counterbored hole bored from the plane, as CadQuery bores it.

        The hole is a cylinder of `diameter` as long as the solid's box
        diagonal, under a counterbore, a cylinder of `cboreDiameter` and
        `cboreDepth`, both starting at the same point and running against the
        plane's normal, at the points `hole` uses (ADR-0018 rules 2 and 3;
        read on the oracle: `ok-cbore-*`). CadQuery fuses the two cylinders;
        `cq` cuts them as separate tools of one call, which is the cut by
        their union. Whichever is wider or deeper, the union is what is cut: a
        counterbore no wider than the bore leaves the bore alone, and one
        deeper than the part makes a through hole of its own diameter. A zero
        `diameter` leaves the counterbore alone and a zero `cboreDiameter` the
        bore. Raises `ValueError` (`runtime`) for a negative diameter or
        counterbore diameter and a `cboreDepth` of zero or less (CadQuery's
        `Standard_ConstructionError`, and for a negative depth its
        `Null TopoDS_Shape object`) and for both diameters zero, which leaves
        no tool (`runtime-cbore-*`), and otherwise as `hole` does.

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").box(4, 4, 2).faces(">Z").workplane()
        >>> cut = wp.cboreHole(1, 2, 0.5)
        >>> round(4 * 4 * 2 - cut._solids()[0].measure().volume, 6)
        2.748894
        """
        base, centres = self._bore_sites("Workplane.cboreHole")
        named = f"Workplane.cboreHole({diameter}, {cboreDiameter}, {cboreDepth})"
        if diameter < 0:
            raise ValueError(
                f"{named}: a negative diameter (CadQuery's Standard_ConstructionError)"
            )
        if cboreDiameter < 0:
            raise ValueError(
                f"{named}: a negative counterbore diameter (CadQuery's Standard_ConstructionError)"
            )
        if cboreDepth == 0:
            raise ValueError(
                f"{named}: a counterbore depth of zero (CadQuery's Standard_ConstructionError)"
            )
        if cboreDepth < 0:
            raise ValueError(
                f"{named}: a negative counterbore depth (CadQuery's Null TopoDS_Shape object)"
            )
        pieces = [
            (diameter / 2.0, self._bore_length(self._bore_bounds(base))),
            (cboreDiameter / 2.0, cboreDepth),
        ]
        if all(radius == 0 for radius, _ in pieces):
            raise ValueError(f"{named}: no bore and no counterbore (CadQuery's Null TopoDS_Shape)")
        return self._cut_bores(base, centres, pieces)

    @census_form("Workplane.cskHole", [("num",)] * 3)
    @_refuse_on_translated_rectangle
    def cskHole(self, diameter: float, cskDiameter: float, cskAngle: float) -> Workplane:
        """The chain's solid with a countersunk hole bored from the plane, as CadQuery bores it.

        The hole is a cylinder of `diameter` as long as the solid's box
        diagonal, under a cone whose base, of `cskDiameter`, is at the
        starting point and whose tip is `cskDiameter / 2 / tan(cskAngle / 2)`
        below it, at the points `hole` uses (ADR-0018 rules 2 and 3; read on
        the oracle: `ok-csk-*`). CadQuery fuses the two; `cq` cuts them as
        separate tools of one call, the cone a right triangle revolved a
        full turn (arris has no cone), which is the cut by their union. A
        cone no wider than the bore leaves the bore, and a zero `diameter`
        leaves the cone alone. Raises `ValueError` (`runtime`) for what
        CadQuery refuses, in its order: a negative diameter, an angle of zero,
        a zero or negative `cskDiameter`, and an angle that gives the cone no
        height (from -180 to 0 and from 180 to 360, both ends included);
        `UnsupportedApi` for an angle outside them, where CadQuery's tangent repeats
        (`runtime-csk-*`, `unsupported-csk-*`), and otherwise as `hole` does.

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").box(4, 4, 2).faces(">Z").workplane()
        >>> cut = wp.cskHole(1, 2, 90)
        >>> round(4 * 4 * 2 - cut._solids()[0].measure().volume, 6)
        2.094395
        """
        base, centres = self._bore_sites("Workplane.cskHole")
        named = f"Workplane.cskHole({diameter}, {cskDiameter}, {cskAngle})"
        if diameter < 0:
            raise ValueError(
                f"{named}: a negative diameter (CadQuery's Standard_ConstructionError)"
            )
        if cskAngle == 0:
            raise ValueError(f"{named}: an angle of zero (CadQuery's ZeroDivisionError)")
        if cskDiameter == 0:
            raise ValueError(
                f"{named}: a zero countersink diameter (CadQuery's Standard_DomainError)"
            )
        if cskDiameter < 0:
            raise ValueError(
                f"{named}: a negative countersink diameter (CadQuery's Standard_DomainError)"
            )
        if not _CSK_ANGLES[0] <= cskAngle <= _CSK_ANGLES[1]:
            raise UnsupportedApi(
                f"Workplane.cskHole with an angle outside [{_CSK_ANGLES[0]}, {_CSK_ANGLES[1]}]"
            )
        if cskAngle < 0 or cskAngle >= _CSK_NO_HEIGHT:
            raise ValueError(
                f"{named}: an angle that gives the cone no height (CadQuery's Standard_DomainError)"
            )
        radius = cskDiameter / 2.0
        height = radius / math.tan((cskAngle / 2.0) * _RADIANS_PER_DEGREE)
        return self._cut_bores(
            base,
            centres,
            [(diameter / 2.0, self._bore_length(self._bore_bounds(base)))],
            [(radius, height)],
        )

    def _bore_sites(self, form: str) -> tuple[arris.build.Solid, list[tuple[float, float, float]]]:
        """The solid a bore cuts and the points it is bored at, in world coordinates.

        CadQuery's `eachpoint` bores at each object's centre: a point is itself,
        a solid its centre of mass, and an empty stack the plane's origin. Faces
        and drawn paths have centres the subset does not model. Raises
        `ValueError` (`runtime`, CadQuery's words) for a chain with no solid and
        `UnsupportedApi` naming `form` for a stack the subset does not bore on.
        """
        self._refuse_sketch(form)
        base = self._base_solid()
        if base is None:
            raise ValueError(_NO_SOLID)
        plane = self._plane
        if not self._stack:
            return base, [plane.origin]
        (last,) = self._stack
        if isinstance(last, _Points):
            return base, [plane.point(*point) for point in last.points]
        if isinstance(last, _Path) and not last.segments:
            return base, [plane.point(last.start[0], last.start[1], 0.0)]
        if isinstance(last, arris.build.Solid):
            return base, [last.measure().centroid]
        self._refuse_pending(form)
        raise UnsupportedApi(f"{form} on a stack holding objects")

    @staticmethod
    def _bore_bounds(base: arris.build.Solid) -> _Bounds:
        """The kernel's conservative box of the stock."""
        box = base.model.bounds(base.body)
        if box is None:
            raise UnsupportedApi("a bore on a solid without a box")
        return box

    @staticmethod
    def _bore_length(box: _Bounds) -> float:
        """CadQuery's `largestDimension()`: the diagonal with the kernel's padding removed."""
        return math.sqrt(sum((box[1][k] - box[0][k] - 2 * _BOUNDS_PAD) ** 2 for k in range(3)))

    def _cut_bores(
        self,
        base: arris.build.Solid,
        centres: Sequence[tuple[float, float, float]],
        cylinders: Sequence[tuple[float, float]],
        cones: Sequence[tuple[float, float]] = (),
    ) -> Workplane:
        """`base` less a tool per piece at every centre, all cut in one call.

        A cylinder is `(radius, length)`, a cone `(radius at the top, height)`
        with its tip below; each runs from its centre against the plane's
        normal (ADR-0018 rules 2 and 3). A cylinder of zero radius is left
        out, as the oracle leaves it. A cone is a right triangle on a plane
        through its axis (the plane's x and its normal), revolved a full turn.
        """
        plane = self._plane
        down = (-plane.z[0], -plane.z[1], -plane.z[2])
        # The triangle's plane: its y is the workplane's normal, so the axis is y.
        meridian_normal = (-plane.y[0], -plane.y[1], -plane.y[2])
        tools = [
            arris.build.Solid.cylinder(at, down, radius, length, model=base.model)
            for at in centres
            for radius, length in cylinders
            if radius > 0
        ]
        for at in centres:
            meridian = arris.build.Workplane.of(at, meridian_normal, plane.x)
            for radius, height in cones:
                triangle = arris.Loop.polygon([(0.0, 0.0), (radius, 0.0), (0.0, -height)])
                tools.append(
                    arris.build.Sketch(meridian, triangle).revolve(
                        "y", _FULL_TURN, model=base.model
                    )
                )
        # CadQuery bores along its plane's -z, so Open CASCADE puts each bore's seam on -x.
        away = (-plane.x[0], -plane.x[1], -plane.x[2])
        seams: tuple[Seam, ...] | None = ()
        for tool in tools:
            placed = seams_of(tool, away)
            seams = None if seams is None or placed is None else seams + placed
        return self._derive(base.cut(*tools))._with_seams(seams)

    @census_form("Workplane.box", [("num",)] * 3, {"centered": ("bool", "tuple")})
    @_refuse_on_translated_rectangle
    def box(
        self,
        length: float,
        width: float,
        height: float,
        *,
        centered: bool | tuple[bool, bool, bool] = True,
    ) -> Workplane:
        """Place a `length` by `width` by `height` box in the workplane's axes.

        `length` runs along the workplane's x, `width` along its y and
        `height` along its normal; the box is the one solid on the new stack.
        The reference point is the origin of an empty stack's workplane or
        the point left by a lone `moveTo`. A true flag centres the box along
        that axis. A false flag starts it at the point and extends it along
        the positive axis. A scalar flag applies to all three axes, and
        the default centres all three. A box fuses with a solid further up
        the chain, as CadQuery's `combine=True` does. Raises `UnsupportedApi`
        for malformed `centered` values or a stack holding a drawn path,
        sketch, points, selected faces or edges, or a solid. On a solid,
        CadQuery centres the box on the solid's centre of mass (read on the
        oracle: `unsupported-box-on-solid`), which the subset does not model.

        >>> import arris_gym.cq as cq
        >>> round(cq.Workplane("XY").box(2, 3, 4)._solids()[0].measure().volume, 9)
        24.0
        >>> wp = cq.Workplane("XY").moveTo(3, 1).box(2, 4, 6)
        >>> [round(c, 9) + 0.0 for c in wp._solids()[0].measure().centroid]
        [3.0, 1.0, 0.0]
        >>> wp = cq.Workplane("XZ", origin=(10, 20, 30)).moveTo(1, 2)
        >>> mixed = wp.box(4, 6, 8, centered=(True, False, False))
        >>> [round(c, 9) for c in mixed._solids()[0].measure().centroid]
        [11.0, 16.0, 35.0]
        """
        if isinstance(centered, bool):
            centered = (centered, centered, centered)
        # The census form can match an unrelated class with the same name.
        if (
            not isinstance(centered, tuple)
            or len(centered) != 3
            or any(not isinstance(flag, bool) for flag in centered)
        ):
            raise UnsupportedApi("Workplane.box(centered must be a bool or tuple of three bools)")
        point = self._stack[0] if len(self._stack) == 1 else None
        if isinstance(point, _Path) and not point.segments:
            center = point.start
        else:
            self._refuse_pending("Workplane.box")
            if self._solids():
                # CadQuery centres the box on the solid's `Center()` (its
                # centre of mass, `eachpoint`), which the subset does not model.
                raise UnsupportedApi("Workplane.box on a stack holding a solid")
            center = (0.0, 0.0)
        if min(length, width, height) < 0:
            raise ValueError(
                f"Workplane.box({length}, {width}, {height}): a negative dimension "
                "(CadQuery's Standard_DomainError)"
            )
        center_x, center_y, center_z = centered
        x, y = center
        center = (x if center_x else x + length / 2, y if center_y else y + width / 2)
        plane = self._plane.offset(-height / 2) if center_z else self._plane
        sketch = plane.rect(length, width, center=center)
        return self._combined(sketch.extrude(height))

    @census_form("Workplane.cylinder", [("num",)] * 2)
    @_refuse_on_translated_rectangle
    def cylinder(self, height: float, radius: float) -> Workplane:
        """A cylinder of `height` and `radius` centred on the origin or a `moveTo` point.

        Its axis runs along the workplane's normal, and it is centred on the
        point in all three axes: `height / 2` either side of the plane, as
        CadQuery's `centered=True` places it (read on the oracle:
        `test_cq_cylinder.py`). On an empty stack it is centred on the
        workplane's origin; on a stack holding only a `moveTo` point, on that
        point, in the plane's own axes (CadQuery's `eachpoint` over one
        point). A cylinder on a workplane whose chain holds a solid further
        up is fused with it, as CadQuery's `combine=True` does. Refuses, as
        `UnsupportedApi`, a stack holding a drawn path or a sketch, and one
        holding a solid or a compound: there CadQuery centres the cylinder on
        the object's `Center()`, as it does a box, which the subset does not
        model (read on the oracle: `unsupported-cylinder-*`). Raises
        `ValueError` (`runtime`) for a height not positive or a negative
        radius, where CadQuery raises `Standard_ConstructionError`, and for a
        zero radius, where CadQuery builds a shape its checker rejects
        (`runtime-cylinder-zero-radius`, a `by_design` row).

        >>> import math
        >>> import arris_gym.cq as cq
        >>> (solid,) = cq.Workplane("XY").cylinder(4, 1)._solids()
        >>> round(solid.measure().volume / math.pi, 9)
        4.0
        >>> wp = cq.Workplane("XY").moveTo(3, 1).cylinder(2, 1)
        >>> [round(c, 9) + 0.0 for c in wp._solids()[0].measure().centroid]
        [3.0, 1.0, 0.0]
        """
        point = self._stack[0] if len(self._stack) == 1 else None
        if isinstance(point, _Path) and not point.segments:
            center = point.start
        else:
            self._refuse_pending("Workplane.cylinder")
            if self._solids():
                # As with `box`: CadQuery centres it on the solid's `Center()`.
                raise UnsupportedApi("Workplane.cylinder on a stack holding a solid")
            center = (0.0, 0.0)
        named = f"Workplane.cylinder({height}, {radius})"
        if height <= 0:
            raise ValueError(
                f"{named}: a height not positive (CadQuery's Standard_ConstructionError)"
            )
        if radius < 0:
            raise ValueError(f"{named}: a negative radius (CadQuery's Standard_ConstructionError)")
        if radius == 0:
            raise ValueError(f"{named}: a zero radius (CadQuery builds an invalid shape)")
        sketch = self._plane.offset(-height / 2).circle(radius, center=center)
        tool = sketch.extrude(height)
        return self._combined(tool)._with_seams(seams_of(tool, sketch.plane.x))

    @census_form("Workplane.sphere", [("num",)])
    @_refuse_on_translated_rectangle
    def sphere(self, radius: float) -> Workplane:
        """A sphere of `radius` centred on the origin or a `moveTo` point.

        Its poles lie on the workplane's normal through the centre, as
        CadQuery's `direct=(0, 0, 1)` in the plane's own axes places them.
        On an empty stack it is centred on the workplane's origin; on a stack
        holding only a `moveTo` point, on that point, in the plane's own axes
        (CadQuery's `eachpoint` over one point). A sphere on a workplane whose
        chain holds a solid further up is fused with it, as CadQuery's
        `combine=True` does. arris has no sphere primitive: the sphere is a
        half disc, an arc from pole to pole closed by the diameter, revolved
        a full turn about the normal, one spherical face (read on the
        oracle: `ok-sphere-*`). Refuses, as `UnsupportedApi`, a stack
        holding a drawn path or a sketch, and one holding a solid or a
        compound: there CadQuery centres the sphere on the object's
        `Center()`, as it does a box, which the subset does not model (read
        on the oracle: `unsupported-sphere-*`). Raises `ValueError`
        (`runtime`) for a negative radius, where CadQuery raises
        `Standard_ConstructionError`, and for a zero radius, where CadQuery
        builds a shape its checker rejects (`runtime-sphere-zero-radius`, a
        `by_design` row).

        >>> import math
        >>> import arris_gym.cq as cq
        >>> (solid,) = cq.Workplane("XY").sphere(3)._solids()
        >>> round(solid.measure().volume / math.pi, 9)
        36.0
        >>> wp = cq.Workplane("XZ").moveTo(3, 1).sphere(2)
        >>> [round(c, 9) + 0.0 for c in wp._solids()[0].measure().centroid]
        [3.0, 0.0, 1.0]
        """
        point = self._stack[0] if len(self._stack) == 1 else None
        if isinstance(point, _Path) and not point.segments:
            center = point.start
        else:
            self._refuse_pending("Workplane.sphere")
            if self._solids():
                # As with `box`: CadQuery centres it on the solid's `Center()`.
                raise UnsupportedApi("Workplane.sphere on a stack holding a solid")
            center = (0.0, 0.0)
        named = f"Workplane.sphere({radius})"
        if radius < 0:
            raise ValueError(f"{named}: a negative radius (CadQuery's Standard_ConstructionError)")
        if radius == 0:
            raise ValueError(f"{named}: a zero radius (CadQuery builds an invalid shape)")
        plane = self._plane
        # The half disc's plane: through the centre, its x the workplane's x
        # and its y the workplane's normal, so `revolve("y", …)` turns it
        # about the axis through the poles.
        down = (-plane.y[0], -plane.y[1], -plane.y[2])
        meridian = arris.build.Workplane.of(plane.point(*center), down, plane.x)
        r = float(radius)
        loop = arris.Loop.path(
            (0.0, -r), [arris.Segment.arc((0.0, r), (r, 0.0)), arris.Segment.line((0.0, -r))]
        )
        return self._combined(arris.build.Sketch(meridian, loop).revolve("y", _FULL_TURN))

    @census_form("Workplane.circle", [("num",)])
    @_refuse_on_translated_rectangle
    def circle(self, radius: float) -> Workplane:
        """A pending circle of `radius`, centred on the workplane's origin or a `moveTo` point.

        The circle is the one sketch on the new stack, waiting for `extrude`
        or `revolve`. On an empty stack it is centred on the origin; on a
        stack holding only a `moveTo` point, on that point, in the plane's
        own axes (CadQuery's `eachpoint` over one point). On a stack holding
        one circle, a second `circle` is concentric with it and the two make
        a ring for `extrude` or `revolve` (the larger circle outside). On a
        stack of points (`pushPoints`) it draws one circle at each, and
        `extrude` builds a post on each and fuses them with the chain's solid
        (ADR-0018 rule 5, read on the oracle: `ok-ctx-circle-points-*`); the circles
        are not drawn where two would overlap or touch, a duplicate point
        included, nor on a point with an offset along the normal, nor a ring
        of them: `UnsupportedApi`, where CadQuery nests or merges the wires
        or draws on another plane (`unsupported-circle-points-*`). Refuses, as
        `UnsupportedApi`, any other stack: CadQuery centres a circle on each
        object there, which the subset does not model (`transformed` leaves
        a stack empty).

        >>> import math
        >>> import arris_gym.cq as cq
        >>> round(cq.Workplane("XY").circle(1).extrude(2)._solids()[0].measure().volume, 9)
        6.283185307
        >>> wp = cq.Workplane("XY").moveTo(2, 0).circle(1).extrude(1)
        >>> [round(c, 9) + 0.0 for c in wp._solids()[0].measure().centroid]
        [2.0, 0.0, 0.5]
        >>> ring = cq.Workplane("XY").circle(3).circle(1).extrude(2)
        >>> round(ring._solids()[0].measure().volume / math.pi, 9)
        16.0
        """
        if len(self._stack) == 1 and isinstance(self._stack[0], _Disc):
            return self._derive(self._ring(self._stack[0], radius))
        if len(self._stack) == 1 and isinstance(self._stack[0], _Rect):
            first = self._stack[0]
            return self._derive(_nested_section(first, self._disc(radius, first.center)))
        if len(self._stack) == 1 and isinstance(self._stack[0], _Points):
            return self._derive(self._discs(self._stack[0], radius))
        centre = (0.0, 0.0)
        if self._stack:
            point = self._stack[0] if len(self._stack) == 1 else None
            if not isinstance(point, _Path) or point.segments:
                raise UnsupportedApi("Workplane.circle on a non-empty stack")
            centre = point.start
        return self._derive(self._disc(radius, centre))

    def _discs(self, stacked: _Points, radius: float) -> _PlacedProfiles:
        """One circle of `radius` at each point of `stacked`, as CadQuery's `eachpoint` draws them.

        Refuses, as `UnsupportedApi`, a point with an offset along the normal
        (its circle is on another plane) and a stack where two circles overlap
        or touch, a pair of points no further apart than two radii and a
        point twice among them: CadQuery nests or merges the wires there.
        """
        if any(w != 0.0 for _, _, w in stacked.points):
            raise UnsupportedApi("Workplane.circle on a point with an offset")
        for i, (u, v, _) in enumerate(stacked.points):
            for u2, v2, _ in stacked.points[i + 1 :]:
                if math.hypot(u - u2, v - v2) <= 2 * abs(radius):
                    raise UnsupportedApi("Workplane.circle on points no further apart than 2 radii")
        return _PlacedProfiles(
            tuple(self._disc(radius, (u, v)) for u, v, _ in stacked.points), "circles"
        )

    def _disc(self, radius: float, centre: tuple[float, float]) -> _Disc:
        """The pending circle of `radius` about `centre`, in the plane's own axes."""
        sketch = self._plane.circle(radius, center=centre)
        return _Disc(sketch.plane, sketch.outer, sketch.holes, centre, radius)

    def _ring(self, first: _Disc, radius: float) -> arris.build.Sketch:
        """The two concentric circles as one ring sketch: the larger outside, the smaller its hole.

        CadQuery sorts the pending wires into outer and inner by size
        (read on the oracle: `ok-circle-circle-*`). Two radii of one size
        make a shape the oracle calls invalid; a radius of zero is not a
        circle. Both are refused, `UnsupportedApi`, where the radii meet
        there.
        """
        if radius == first.radius or radius <= 0 or first.radius <= 0:
            raise UnsupportedApi("Workplane.circle on a circle of the same size or no size")
        second = self._disc(radius, first.center)
        outer, inner = (first, second) if radius < first.radius else (second, first)
        # `Sketch.cut` of a `_Disc` is a `_Disc` still: a plain sketch ends the chain of circles.
        return arris.build.Sketch(outer.plane, outer.outer, (inner.outer,))

    @census_form("Workplane.rect", [("num",)] * 2)
    @_refuse_on_translated_rectangle
    def rect(self, xLen: float, yLen: float) -> Workplane:
        """Draw a centred rectangle at the origin, pen point or each point of an array.

        Dimensions are absolute. A zero dimension is refused by the kernel
        when consumed (see `rect-zero-x` and `rect-zero-y`). A second
        concentric rectangle or circle forms a hole if one strictly contains
        the other (ADR-0024, `ok-rect-on-rect`, `ok-rect-on-circle`, `ok-circle-on-rect`).
        Other pending profiles and points off the plane raise `UnsupportedApi`
        (see `unsupported-rect-after-polygon` and `unsupported-rect-offset-point`).

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").moveTo(2, 1).rect(4, 2).extrude(3)
        >>> round(wp._solids()[0].measure().volume, 9)
        24.0
        """
        width, height = abs(xLen), abs(yLen)
        point = self._stack[0] if len(self._stack) == 1 else None
        if isinstance(point, _Points):
            return self._derive(
                _PlacedProfiles(
                    tuple(
                        _Rect.draw(plane, width, height, (0.0, 0.0))
                        for plane in self._profile_planes(point, "Workplane.rect")
                    ),
                    "rectangles",
                    tuple((u, v) for u, v, _ in point.points),
                )
            )
        if isinstance(point, (_Rect, _Disc)):
            centre = point.center
        elif isinstance(point, _Path) and not point.segments:
            centre = point.start
        elif not self._stack:
            centre = (0.0, 0.0)
        else:
            raise UnsupportedApi("Workplane.rect on a non-empty stack")
        rect = _Rect.draw(self._plane, width, height, centre)
        return self._derive(
            _nested_section(point, rect) if isinstance(point, (_Rect, _Disc)) else rect
        )

    @census_form("Workplane.slot2D", [("num",)] * 3)
    @_refuse_on_translated_rectangle
    def slot2D(self, length: float, diameter: float, angle: float) -> Workplane:
        """Draw a centred slot, with its angle in degrees from the local x axis.

        Draws at the plane origin, a `moveTo` or `center` point, or each point
        of an array. At a polar point the two rotations add. Touching or
        overlapping slots at points raise `UnsupportedApi` (see
        `unsupported-slots-touch` and `unsupported-slots-overlap`). Pending wires,
        other stack objects and points off the plane raise `UnsupportedApi` (see
        `unsupported-slot-on-circle` and `unsupported-slot-offset-point`).
        Negative dimensions raise `UnsupportedApi` (`unsupported-slot-negative-length`).
        Equal dimensions or a zero diameter raise `ValueError`
        (`runtime-slot-equal`, `runtime-slot-zero-diameter`).
        The kernel refuses a nonnegative length shorter than a positive diameter
        (`refusal-slot-short`).

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").slot2D(6, 2, 90).extrude(2)
        >>> round(wp._solids()[0].measure().volume, 9)
        22.283185307
        """
        form = "Workplane.slot2D"
        point = self._stack[0] if len(self._stack) == 1 else None
        if self._stack and not (
            isinstance(point, _Points) or (isinstance(point, _Path) and not point.segments)
        ):
            raise UnsupportedApi(f"{form} on a non-empty stack")
        if length < 0 or diameter < 0:
            raise UnsupportedApi(f"{form} with a negative dimension")
        if length == diameter:
            raise ValueError("CadQuery's StdFail_NotDone: BRep_API: command not done")
        if diameter == 0:
            raise ValueError("CadQuery's StdFail_NotDone: GC_MakeArcOfCircle::Value() - no result")
        radians = math.radians(angle)
        if isinstance(point, _Points):
            sketches = tuple(
                _Slot.draw(plane, length, diameter, radians)
                for plane in self._profile_planes(point, form)
            )
            rotations = point.angles or (0.0,) * len(point.points)
            lines = [
                _slot_centerline(u, v, radians + rotation, (length - diameter) / 2)
                for (u, v, _), rotation in zip(point.points, rotations, strict=True)
            ]
            if any(_slots_touch(a, b, diameter) for a, b in combinations(lines, 2)):
                raise UnsupportedApi(f"{form} on points with touching or overlapping slots")
            return self._derive(
                _PlacedProfiles(sketches, "slots", tuple((u, v) for u, v, _ in point.points))
            )
        centre = point.start if isinstance(point, _Path) else (0.0, 0.0)
        return self._derive(_Slot.draw(self._plane, length, diameter, radians, centre))

    def _profile_planes(self, stacked: _Points, form: str) -> tuple[arris.build.Workplane, ...]:
        """The in-plane frames of ordered points, with their individual rotations."""
        if any(w != 0.0 for _, _, w in stacked.points):
            raise UnsupportedApi(f"{form} on a point with an offset")
        plane = self._plane
        frames = []
        for index, (u, v, _) in enumerate(stacked.points):
            frame = arris.build.Workplane(plane.point(u, v), plane.x, plane.y, plane.z)
            frames.append(frame.rotated(stacked.angles[index]) if stacked.angles else frame)
        return tuple(frames)

    @census_form("Workplane.polygon", [("num",)] * 2)
    @_refuse_on_translated_rectangle
    def polygon(self, nSides: int, diameter: float) -> Workplane:
        """A pending regular polygon of `nSides` inscribed in a circle of `diameter`.

        The polygon is the one sketch on the new stack, waiting for `extrude`
        or `revolve`, centred as `circle` is: on the workplane's origin for
        an empty stack, on a `moveTo` point for a stack holding only one, in
        the plane's own axes (CadQuery's `eachpoint` over one point). Its
        first vertex lies on the plane's local +x from the centre, the others
        follow counterclockwise. The vertices are CadQuery's expression in
        its order (`Workplane.polygon`, `cq.py`): `radius = diameter / 2.0`,
        the angle `2.0 * math.pi / nSides` times `i`, and the point
        `(radius * cos, radius * sin)`; CadQuery's closing point repeating
        the first is left out, since the kernel closes the loop. A negative
        `diameter` turns the polygon by π, as CadQuery's does. Refuses, as
        `UnsupportedApi`, any other stack, as `circle` does: CadQuery centres
        a polygon on each object's `Center()` there (read on the oracle:
        `unsupported-polygon-*`).

        Fails as CadQuery does (read on the oracle: `runtime-polygon-*`):
        `nSides` of 0 raises `ZeroDivisionError` and a float `TypeError`,
        CadQuery's own, from the same expression. Raises `ValueError`
        (`runtime`) for fewer than three sides and for a zero `diameter`:
        CadQuery raises `StdFail_NotDone` on each but two sides, which it
        extrudes into a zero-volume solid: a `cq_bug` row, held by the strict
        `xfail` `regression/cq-polygon-two-sides`.

        >>> import math
        >>> import arris_gym.cq as cq
        >>> (solid,) = cq.Workplane("XY").polygon(6, 2).extrude(1)._solids()
        >>> round(solid.measure().volume / (3 * math.sqrt(3) / 2), 9)
        1.0
        >>> wp = cq.Workplane("XY").moveTo(3, 1).polygon(4, 2).extrude(1)
        >>> [round(c, 9) + 0.0 for c in wp._solids()[0].measure().centroid]
        [3.0, 1.0, 0.5]
        """
        if not self._stack:
            cx, cy = 0.0, 0.0
        else:
            point = self._stack[0] if len(self._stack) == 1 else None
            if not isinstance(point, _Path) or point.segments:
                raise UnsupportedApi("Workplane.polygon on a non-empty stack")
            cx, cy = point.start
        angle = 2.0 * math.pi / nSides
        radius = diameter / 2.0
        vertices: list[tuple[float, float]] = []
        for i in range(nSides):
            o = angle * i
            vertices.append((cx + radius * math.cos(o), cy + radius * math.sin(o)))
        # These checks come after the vertex loop on purpose: CadQuery's own
        # ZeroDivisionError (nSides 0) and TypeError (a float nSides) raise
        # first, from the same expressions, so those rows agree.
        named = f"Workplane.polygon({nSides}, {diameter})"
        if nSides < 3:
            # CadQuery raises StdFail_NotDone below two sides. Two sides make
            # the oracle's zero-volume solid, which cq does not build: a
            # cq_bug row (regression/cq-polygon-two-sides), not by design.
            raise ValueError(f"{named}: fewer than three sides enclose no area")
        if diameter == 0:
            raise ValueError(f"{named}: a zero diameter (CadQuery's StdFail_NotDone)")
        sketch = self._plane.polygon(vertices)
        return self._derive(_Polygon(sketch.plane, sketch.outer, vertices=tuple(vertices)))

    @census_form("Workplane.sketch")
    @_refuse_on_translated_rectangle
    def sketch(self) -> Sketch:
        """Start a mutable sketch on this plane. A nonempty stack is outside the subset.

        The original workplane stays empty. The sketch's `finalize()`
        returns the workplane holding the sketch for extrusion.

        >>> import arris_gym.cq as cq
        >>> s = cq.Workplane("XY").sketch().circle(1)
        >>> round(s.finalize().extrude(2)._solids()[0].measure().volume, 6)
        6.283185
        """
        if self._stack:
            raise UnsupportedApi("Workplane.sketch on a non-empty stack")
        return Sketch(self)

    @census_form(
        "Workplane.extrude",
        [("num",)],
        keywords={"both": ("bool",)},
        keyword_alternatives=({"taper": ("num",)},),
    )
    @_check_extrusion_context
    def extrude(self, distance: float, both: bool = False, *, taper: float = 0.0) -> Workplane:
        """The pending sketch extruded `distance` along the plane's normal.

        The solid grows from the plane, not about it, and is fused with the
        chain's solid if there is one (CadQuery's `combine=True`). Profiles
        drawn at points produce a union of their sweeps. With
        `both`, it grows `distance` to each side of the plane: CadQuery fuses
        the two sweeps and cleans away the seam, which is the one prism of
        height `2|distance|` that arris sweeps in one go: the same volume,
        centroid and bounds, and the same faces for a polygon profile, while
        a full circle's glued halves leave the oracle one face more (face
        counts are carried, never judged). Raises `ValueError`
        (`runtime`) when the stack holds no pending sketch, and for a zero
        `distance` with or without `both` (CadQuery's
        `Standard_ConstructionError` from the zero-length sweep).
        A finalized `sketch()` is extruded as one section (ADR-0023).
        The `both` keyword on that stack raises `UnsupportedApi`.
        After a plane change, extrusion accepts one pending section with
        the same normal as the active plane (ADR-0026).
        A translated rectangle extrudes at its original drawing placement.
        For that stack, only one positional distance is supported (ADR-0037).

        A nonzero `taper` between -90 and 90 degrees drafts one circle or
        rectangle. The signed `distance` is the slant length. Positive
        taper shrinks the profile and negative taper expands it, rounding
        a rectangle's corners. A shrinking draft ends at collapse if it
        reaches that point. Inner wires, zero slant length and a nonpositive
        circle radius raise `ValueError`. `taper=0` uses the straight
        extrusion. Giving both keywords raises `UnsupportedApi`, as do a
        zero rectangle dimension and other nonzero taper contexts (ADR-0027).

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").circle(1).extrude(2)
        >>> round(wp._solids()[0].measure().centroid[2], 9)
        1.0
        >>> wp = cq.Workplane("XY").circle(1).extrude(2, both=True)
        >>> round(wp._solids()[0].measure().centroid[2], 9)
        0.0
        >>> angle = math.degrees(math.atan(1 / 3))
        >>> wp = cq.Workplane("XY").circle(2).extrude(math.sqrt(10), taper=angle)
        >>> round(wp._solids()[0].measure().volume / math.pi, 9)
        7.0
        """
        if taper != 0:
            return self._tapered_extrusion(distance, taper)
        if len(self._stack) == 1 and isinstance(self._stack[0], Sketch):
            return self._combined(self._stack[0]._extrusion(distance))._with_seams(None)
        stacked = self._stack[0] if self._stack else None
        sketches = (
            (stacked.pending.sketch,)
            if isinstance(stacked, _TranslatedRectangle)
            else self._sweep_sketches("Workplane.extrude")
        )
        if distance == 0:
            raise ValueError(
                f"Workplane.extrude({distance}, both={both}): a zero distance "
                "(CadQuery's Standard_ConstructionError)"
            )
        if len(sketches) > 1 and all(isinstance(sketch, _Rect) for sketch in sketches):
            # Fuse the whole array: a third prism can join two that touch
            # only along an edge, which would fail if fused first as a pair.
            tools = [sketch.extrude(distance, both=both) for sketch in sketches]
            base = self._base_solid()
            solids = tools if base is None else [base, *tools]
            return self._derive(solids[0].fuse(*solids[1:]))._consume_wires()
        result = self
        for sketch in sketches:
            tool = sketch.extrude(distance, both=both)
            result = result._combined(tool)._with_seams(seams_of(tool, sketch.plane.x))
        return result._consume_wires()

    def _tapered_extrusion(self, distance: float, taper: float) -> Workplane:
        """Consume a single drafted profile and fuse it with the chain's stock."""
        form = "Workplane.extrude(taper=num)"
        self._refuse_sketch(form)
        sketches = self._sweep_sketches(form)
        if any(sketch.holes for sketch in sketches):
            raise ValueError("Inner wires not allowed with tapered extrusion")
        if len(sketches) != 1 or not isinstance(sketches[0], _Disc | _Rect):
            raise UnsupportedApi(f"{form} requires one circle or rectangle")
        sketch = sketches[0]
        if isinstance(sketch, _Disc) and sketch.radius <= 0:
            raise ValueError(f"{form} requires a positive circle radius")
        if isinstance(sketch, _Rect) and min(sketch.width, sketch.height) == 0:
            raise UnsupportedApi(f"{form} on a rectangle with a zero dimension")
        if distance == 0:
            raise ValueError(f"{form} with a zero slant length")
        if not -90 < taper < 90:
            raise UnsupportedApi(f"{form} outside the open angle range from -90 to 90 degrees")
        if not math.isfinite(distance):
            raise UnsupportedApi(f"{form} with a nonfinite slant length")

        angle = taper * _RADIANS_PER_DEGREE
        height = distance * math.cos(angle)
        inset = abs(distance) * math.sin(angle)
        frame = sketch.plane
        plane = arris.build.Workplane(frame.point(*sketch.center), frame.x, frame.y, frame.z)
        if isinstance(sketch, _Disc):
            solid = disc_draft(plane, sketch.radius, height, inset)
        else:
            solid = rect_draft(sketch, plane, sketch.width, sketch.height, height, inset)
        result = self._combined(solid)._with_seams(None)._consume_wires()
        if isinstance(sketch, _Rect) and inset < 0:
            object.__setattr__(result, "_unified_edge_solid", result._solids()[0])
        return result

    @census_form("Workplane.loft", keywords={"combine": ("bool",)})
    @_refuse_on_translated_rectangle
    def loft(self, *, combine: bool = True) -> Workplane:
        """Smooth a solid through two closed sections in their drawing frames.

        Admits coaxial circles with the same normal and straight-sided
        polygons with matching edge counts. Sections with holes and other
        loft section combinations raise `UnsupportedApi`, as do lofts
        beyond the verified limit of 48 nonplanar side faces. An empty
        or single-section chain raises `ValueError` with CadQuery's words.
        Fuse with the nearest solid when `combine=True`. The result holds
        one solid on the active workplane and consumes the pending sections.
        Earlier branches keep their sections (ADR-0026).

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").circle(2).workplane(offset=3).circle(1)
        >>> round(wp.loft()._solids()[0].measure().volume / math.pi, 9)
        7.0
        """
        sections = tuple(wire.sketch for wire in self._carried + self._visible_wires())
        if not sections:
            self._refuse_sketch("Workplane.loft")
            raise ValueError(_NO_WIRES)
        if any(section.holes for section in sections):
            raise UnsupportedApi("Workplane.loft on nested wires")
        if len(sections) == 1:
            raise ValueError("More than one wire is required")
        if len(sections) != 2:
            raise UnsupportedApi("Workplane.loft on more than two sections")
        first, second = _loft_sections(*sections)
        solid = arris.build.Sketch.loft((first, second), kind="smooth")
        if not isinstance(first, _Disc):
            model = solid.model
            curved_sides = sum(
                model.surface(face).kind != "plane" for face in model.faces(solid.body)
            )
            if curved_sides > MAX_CURVED_SIDES:
                # See over-curved-side-limit in lofts/runtime-contexts.json.
                raise UnsupportedApi(
                    f"Workplane.loft on more than {MAX_CURVED_SIDES} nonplanar side faces"
                )
        result = self._combined(solid) if combine else self._derive(solid)
        return result._with_seams(None)._consume_wires()

    @census_form("Workplane.cutBlind", [("num",)])
    @_refuse_on_translated_rectangle
    def cutBlind(self, until: float) -> Workplane:
        """The pending profiles extruded `until` and cut from the solid.

        Each pending sketch is swept `until` along the plane's normal, against
        it when negative, and all the sweeps are cut from the chain's solid in
        one call (ADR-0019 rule 3). A negative `until` cuts into the part from
        a face, a depth past the part leaves a hole through, and a positive
        one runs out of the face's plane and leaves the part as it is. In
        CadQuery's order it raises `ValueError` (`runtime`): with no pending
        sketch, "No pending wires present"; then for `until == 0`, naming
        CadQuery's `Standard_ConstructionError` (the sweep comes first, so a
        chain with no solid ends there too); then with no solid in the chain,
        "Cannot find a solid on the stack or in the parent chain"
        (`runtime-cut-blind-*`). The keywords no corpus program writes
        (`clean=`, `both=`, `taper=`) and an `until` that is not a number
        end `unsupported_api`. A stack of selected faces or of points, and a
        drawn path, are outside the subset, as for `extrude`.
        After a plane change, the cut accepts one pending section with the
        same normal as the active plane (ADR-0026).

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").box(2, 2, 2).faces(">Z").workplane()
        >>> round(wp.circle(0.5).cutBlind(-1)._solids()[0].measure().volume, 9)
        7.214601837
        """
        form = "Workplane.cutBlind"
        self._refuse_sketch(form)
        sketches = self._sweep_sketches(form)
        if until == 0:
            raise ValueError(
                f"Workplane.cutBlind({until}): a zero depth (CadQuery's Standard_ConstructionError)"
            )
        base = self._base_solid()
        if base is None:
            raise ValueError(_NO_SOLID)
        return self._cut_sketches(base, [(s, until) for s in sketches])

    @census_form("Workplane.cutThruAll")
    @_refuse_on_translated_rectangle
    def cutThruAll(self) -> Workplane:
        """Cut the chain's solid with the pending profiles through its full thickness.

        Each profile cuts along its plane's normal in both directions,
        including from outside the stock or through a compound. A miss
        leaves the stock intact. Circles, rectangles and slots (including at
        points), polygons and closed paths are supported. Raises `ValueError` for a missing solid
        before checking for pending wires, and for missing wires or a ring
        (CadQuery's Standard_OutOfRange for circular rings and StdFail_NotDone
        for nests with a rectangle, as in `runtime-through-rect-on-rect`).
        A finalized sketch and keyword
        forms raise `UnsupportedApi` (ADR-0024 §A).
        After a plane change, a single pending section cuts along its own
        normal (ADR-0026).

        See `ok-cut-thru-all-far`, `runtime-cut-thru-all-no-solid`,
        `runtime-cut-thru-all-no-wires`, `runtime-cut-thru-all-ring`,
        `unsupported-cut-thru-all-finalized-sketch`,
        `unsupported-cut-thru-all-clean` and `unsupported-cut-thru-all-taper`.

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").box(2, 2, 2).faces(">Z").workplane(offset=10)
        >>> round(wp.circle(0.5).cutThruAll()._solids()[0].measure().volume, 9)
        6.429203673
        """
        base = self._base_solid()
        if base is None:
            raise ValueError(_NO_SOLID)
        self._refuse_sketch("Workplane.cutThruAll")
        wires = self._wires("Workplane.cutThruAll")
        if not wires:
            raise ValueError(_NO_WIRES)
        if any(isinstance(wire.sketch, _NestedRect) for wire in wires):
            raise ValueError("CadQuery's StdFail_NotDone: BRep_API: command not done")
        if any(wire.sketch.holes for wire in wires):
            raise ValueError("CadQuery's Standard_OutOfRange: NCollection_Sequence::Value")
        box = self._bore_bounds(base)
        clearance = self._bore_length(box)
        return self._cut_sketches(
            base, [self._through_sweep(wire, box, clearance) for wire in wires]
        )

    @staticmethod
    def _through_sweep(
        wire: _PendingWire, box: _Bounds, clearance: float
    ) -> tuple[arris.build.Sketch, float]:
        """A sweep from before the projected stock bounds to past their far end."""
        sketch = wire.sketch
        plane = wire.through_plane
        lo, hi = box
        # Each axis contributes its own interval to the projection.
        projected = [
            sorted(((a - origin) * normal, (b - origin) * normal))
            for a, b, origin, normal in zip(lo, hi, plane.origin, plane.z, strict=True)
        ]
        start = sum(near for near, _ in projected) - clearance
        end = sum(far for _, far in projected) + clearance
        # Keep the usual placement while the projected bounds resolve the
        # kernel's padding.
        scale = max(abs(start), abs(end), *(abs(p) for interval in projected for p in interval))
        if not _loses_bounds_pad(scale):
            return sketch.moved_to(plane.offset(start)), end - start

        # A distant plane can lose the stock span and both clearances when
        # they are expressed as offsets from its origin. Measure the span
        # on the stock, and round the cap's position only after translating.
        normal = tuple(Fraction(n) for n in plane.z)
        near = sum(
            (Fraction(a if n >= 0 else b) - Fraction(o)) * n
            for a, b, o, n in zip(lo, hi, plane.origin, normal, strict=True)
        )
        offset = (near - Fraction(clearance)) / sum(n * n for n in normal)
        x, y, z = (
            float(Fraction(o) + offset * n) for o, n in zip(plane.origin, normal, strict=True)
        )
        cap = arris.build.Workplane((x, y, z), plane.x, plane.y, plane.z)
        span = sum((b - a) * abs(n) for a, b, n in zip(lo, hi, plane.z, strict=True))
        return sketch.moved_to(cap), span + 2 * clearance

    def _cut_sketches(
        self, base: arris.build.Solid, sweeps: Sequence[tuple[arris.build.Sketch, float]]
    ) -> Workplane:
        """Cut all swept profiles in order in one call and retain their seam directions."""
        tools = [sketch.extrude(distance, model=base.model) for sketch, distance in sweeps]
        seams: tuple[Seam, ...] | None = ()
        for (sketch, _), tool in zip(sweeps, tools, strict=True):
            placed = seams_of(tool, sketch.plane.x)
            seams = None if seams is None or placed is None else seams + placed
        return self._derive(base.cut(*tools))._with_seams(seams)._consume_wires()

    @census_form("Workplane.center", [("num",)] * 2)
    @_refuse_on_translated_rectangle
    def center(self, x: float, y: float) -> Workplane:
        """Move the origin in the current axes and leave one point there.

        The chain's solid and pending closed wires keep their placements.

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").center(2, -1).circle(1).extrude(2)
        >>> [round(c, 9) for c in wp._solids()[0].measure().centroid]
        [2.0, -1.0, 1.0]
        """
        plane = self._plane
        shifted = arris.build.Workplane(plane.point(x, y), plane.x, plane.y, plane.z)
        reference = self._through_plane
        if reference is not None:
            reference = arris.build.Workplane(reference.point(x, y), plane.x, plane.y, plane.z)
        child = self._derive_on(shifted, _CenterPoint((0.0, 0.0)), through_plane=reference)
        object.__setattr__(child, "_carried", self._wires("Workplane.center"))
        return child

    @census_form("Workplane.moveTo", [("num",)] * 2)
    @_refuse_on_translated_rectangle
    def moveTo(self, x: float = 0, y: float = 0) -> Workplane:
        """A pending path starting at `(x, y)` in the workplane's coordinates.

        Nothing is drawn: the next `lineTo` starts there. A solid in the
        chain stays there for `revolve` or `extrude` to fuse with. Refuses,
        as `UnsupportedApi`, a stack that holds a pending wire already.

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").moveTo(1, 0).lineTo(2, 0).lineTo(2, 1).close()
        >>> round(wp.extrude(1)._solids()[0].measure().volume, 9)
        0.5
        """
        self._refuse_pending("Workplane.moveTo")
        return self._derive(_Path((float(x), float(y))))

    @census_form("Workplane.lineTo", [("num",)] * 2)
    @_refuse_on_translated_rectangle
    def lineTo(self, x: float, y: float) -> Workplane:
        """The pending path with a straight segment on to `(x, y)`.

        The segment starts where the last object leaves off: the end of the
        path drawn so far, a `moveTo` point, or the plane's origin on an
        empty stack. Raises `RuntimeError` (CadQuery's, `runtime`) when the
        last object is a solid or a closed sketch.

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").lineTo(3, 0).lineTo(0, 4).close()
        >>> round(wp.extrude(1)._solids()[0].measure().volume, 9)
        6.0
        """
        return self._derive(self._pen().to(x, y))

    @census_form("Workplane.threePointArc", [("tuple",)] * 2)
    @_refuse_on_translated_rectangle
    def threePointArc(self, point1: object, point2: object) -> Workplane:
        """The pending path with a circular arc through `point1` on to `point2`.

        The arc starts where `lineTo` would: the end of the path drawn so
        far, a `moveTo` point, or the plane's origin on an empty stack
        (CadQuery's `_findFromPoint`). Both points are two numbers in the
        workplane's coordinates; one of three numbers or a `Vector` is
        outside the subset. Raises `RuntimeError` (CadQuery's, `runtime`)
        when the last object is a solid, a compound, a closed sketch or a
        pending circle (read on the oracle: `runtime-three-point-arc-*`).
        Three points on one line, two that coincide included, are no arc:
        CadQuery raises here, while the kernel refuses the profile when it
        is built (`arris_refusal`, `arris-refusal-three-point-arc-*`).

        >>> import math
        >>> import arris_gym.cq as cq
        >>> half = cq.Workplane("XY").moveTo(-2, 0).threePointArc((0, 2), (2, 0)).close()
        >>> round(half.extrude(1)._solids()[0].measure().volume / math.pi, 9)
        2.0
        """
        path = self._pen()
        refusal = "Workplane.threePointArc(tuple, tuple) with a point of {}"
        return self._derive(path.arc(_uv(point1, refusal), _uv(point2, refusal)))

    @census_form("Workplane.polyline", [("list",)])
    @_refuse_on_translated_rectangle
    def polyline(self, listOfXYTuple: Sequence[object]) -> Workplane:
        """A pending path through the points of `listOfXYTuple`, in order.

        It starts at the first point, not at the current one, as CadQuery's
        `includeCurrent=False` does, so a lone `moveTo` point on the stack is
        dropped and `polyline` after it is `polyline` alone (read on the
        oracle: `ok-polyline-after-moveto-*`). Refuses, as `UnsupportedApi`, a
        stack that holds any other pending wire (a drawn path, which
        CadQuery joins to the polyline's edges, or a sketch) and a list of
        fewer than two points: CadQuery's one-point polyline is no `moveTo`
        point (read on the oracle: `unsupported-polyline-one-point-*`,
        `unsupported-polyline-after-drawn-path`).

        >>> import arris_gym.cq as cq
        >>> wp = cq.Workplane("XY").polyline([(0, 0), (3, 0), (0, 4)]).close()
        >>> round(wp.extrude(1)._solids()[0].measure().volume, 9)
        6.0
        >>> wp = cq.Workplane("XY").moveTo(5, 5).polyline([(0, 0), (3, 0), (0, 4)]).close()
        >>> round(wp.extrude(1)._solids()[0].measure().volume, 9)
        6.0
        """
        lone_point = (
            len(self._stack) == 1
            and isinstance(self._stack[0], _Path)
            and not self._stack[0].segments
        )
        if not lone_point:
            self._refuse_pending("Workplane.polyline")
        points = tuple(_uv(p, "Workplane.polyline(list with a point of {})") for p in listOfXYTuple)
        if len(points) < 2:
            # CadQuery leaves no `moveTo` point here: a box or a circle after
            # it is centred on the origin and a `lineTo` starts there (read on
            # the oracle). A one-point `_Path` stays a `moveTo` point only.
            count = f"{len(points)} point" + ("" if len(points) == 1 else "s")
            raise UnsupportedApi(f"Workplane.polyline(list of {count})")
        return self._derive(_Path(points[0], tuple(_Segment(p) for p in points[1:])))

    @census_form("Workplane.close")
    @_refuse_on_translated_rectangle
    def close(self) -> Workplane:
        """The pending path closed back to its start: a sketch on the stack.

        A straight segment back to the first point is added unless the path
        ends within CadQuery's closing tolerance, in which case its last
        segment, a line or an arc, ends exactly at the first point. Raises
        `ValueError` (CadQuery's words, `runtime`) when nothing has been
        drawn; a path the kernel cannot close (a single segment) ends in the
        kernel's own words.

        >>> import arris_gym.cq as cq
        >>> closed = cq.Workplane("XY").polyline([(0, 0), (1, 0), (1, 1)]).close()
        >>> closed._solids()
        ()
        """
        last = self._stack[-1] if self._stack else None
        if isinstance(last, Sketch):
            raise RuntimeError(_SKETCH_TO_VECTOR)
        if isinstance(last, _MirroredPath):
            raise RuntimeError(_WIRE_TO_VECTOR)
        if not isinstance(last, _Path) or not last.segments:
            raise ValueError("No start point specified - cannot close")
        segments = last.segments
        (u0, v0), (u1, v1) = last.start, last.end
        if math.hypot(u1 - u0, v1 - v0) <= CLOSE_GAP:
            # The last segment, a line or an arc, ends exactly at the start.
            segments = (*segments[:-1], segments[-1].ending_at(last.start))
        else:
            segments = (*segments, _Segment(last.start))
        return self._closed_path(last.start, segments)

    @census_form("Workplane.mirrorY")
    @_refuse_on_translated_rectangle
    def mirrorY(self) -> Workplane:
        """Reflect one open path about the workplane's local y axis and join it.

        Both endpoints must meet their reflections. Horizontal end
        segments can join across the measured gap (ADR-0028). The
        closed profile preserves straight lines and circular arcs.
        The original path stays available on its branch.

        Raises `ValueError` when nothing was drawn or the two paths stay
        separate. A single joined endpoint or other pending geometry
        raises `UnsupportedApi`.

        >>> import arris_gym.cq as cq
        >>> half = cq.Workplane("XY").polyline([(0, 0), (2, 0), (2, 3), (0, 3)])
        >>> round(half.mirrorY().extrude(4)._solids()[0].measure().volume, 9)
        48.0
        """
        form = "Workplane.mirrorY"
        path = self._stack[0] if len(self._stack) == 1 else None
        if self._carried:
            raise UnsupportedApi(f"{form} with carried wires")
        if not self._stack or (isinstance(path, _Path) and not path.segments):
            raise ValueError(_NO_WIRES)
        if not isinstance(path, _Path):
            raise UnsupportedApi(f"{form} requires a single open path")

        u0, v0 = path.start
        u1, v1 = path.end
        if math.dist(path.start, path.end) <= _MIRROR_JOIN_GAP or (
            math.hypot(u0 + u1, v0 - v1) <= _MIRROR_JOIN_GAP
        ):
            raise UnsupportedApi(f"{form} requires two distinct endpoints on the y axis")
        joins_start = 2 * abs(u0) <= _MIRROR_JOIN_GAP
        joins_end = 2 * abs(u1) <= _MIRROR_JOIN_GAP
        if not joins_start and not joins_end:
            raise ValueError("Cannot build face(s): outer wire is not closed")
        if not (joins_start and joins_end):
            raise UnsupportedApi(f"{form} joins only one endpoint")

        segments = path.segments
        first, last = segments[0], segments[-1]
        last_start = segments[-2].to if len(segments) > 1 else path.start
        if (u0 != 0 and (first.via is not None or first.to[1] != v0)) or (
            u1 != 0 and (last.via is not None or last_start[1] != v1)
        ):
            raise UnsupportedApi(f"{form} cannot snap a curved or sloped end to the y axis")

        # The closed boundary excludes straight runs on the mirror axis.
        # Here only exact on-axis segments are duplicates of their reflections.
        lo, hi = 0, len(segments)
        if u0 == 0:
            while lo < hi and segments[lo].via is None and segments[lo].to[0] == 0:
                v0 = segments[lo].to[1]
                lo += 1
        if u1 == 0:
            while hi - lo > 1 and segments[hi - 1].via is None and segments[hi - 2].to[0] == 0:
                v1 = segments[hi - 2].to[1]
                hi -= 1
        segments = segments[lo:hi]
        if not segments or v0 == v1:
            raise UnsupportedApi(f"{form} requires an open outline leaving the y axis")

        start = (0.0, v0)
        forward = (*segments[:-1], segments[-1].ending_at((0.0, v1)))
        starts = (start, *(segment.to for segment in forward[:-1]))
        reflected = tuple(
            _Segment((-u, v), None if segment.via is None else (-segment.via[0], segment.via[1]))
            for (u, v), segment in zip(reversed(starts), reversed(forward), strict=True)
        )
        # A horizontal line and its reflection form one edge across the axis.
        # Keep the same side face and blend edges as CadQuery's cleaned prism.
        if forward[0].via is None and forward[0].to[1] == v0:
            start = reflected[-2].to
            reflected = reflected[:-1]
        if forward[-1].via is None and starts[-1][1] == v1:
            forward = forward[:-1]
        return self._closed_path(start, forward + reflected, _MirroredPath)

    def _closed_path(
        self, start: _UV, segments: tuple[_Segment, ...], kind: type[_ClosedPath] = _ClosedPath
    ) -> Workplane:
        """Put a joined path on the stack as a closed profile in the active frame."""
        loop = arris.Loop.path(start, [segment.built() for segment in segments])
        profile_u = [start[0]]
        profile_u.extend(
            point[0]
            for segment in segments
            for point in (segment.to, segment.via)
            if point is not None
        )
        vertices = None
        if all(segment.via is None for segment in segments):
            vertices = (start, *(segment.to for segment in segments[:-1]))
        return self._derive(
            kind(self._plane, loop, u_range=(min(profile_u), max(profile_u)), vertices=vertices)
        )

    @census_form("Workplane.revolve", [("num",), ("tuple",), ("tuple",)])
    @_refuse_on_translated_rectangle
    def revolve(
        self,
        angleDegrees: float,
        axisStart: object,
        axisEnd: object,
    ) -> Workplane:
        """The pending sketch turned `angleDegrees` about the axis from `axisStart` to `axisEnd`.

        The axis points are in the workplane's coordinates (two or three of
        them, the third along its normal); the turn is right-handed about
        the direction from start to end. The angle is taken modulo 360 and a
        multiple of 360 is a full turn, as in CadQuery. The solid is fused
        with the chain's solid if there is one (`combine=True`). Raises
        `ValueError` (`runtime`) when the stack holds no pending sketch.
        Revolving a slot on a chain with existing stock raises
        `UnsupportedApi` (see `unsupported-slot-revolve-with-stock`).
        After a plane change, revolution accepts one pending section and
        an axis lying in that section's drawing plane (ADR-0026).

        >>> import math
        >>> import arris_gym.cq as cq
        >>> ring = cq.Workplane("XY").polyline([(1, 0), (2, 0), (2, 1), (1, 1)]).close()
        >>> (solid,) = ring.revolve(360, (0, 0, 0), (0, 1, 0))._solids()
        >>> round(solid.measure().volume / math.pi, 9)
        3.0
        """
        form = "Workplane.revolve"
        across_plane = False
        if self._carried:
            wires = self._wires(form)
            if len(wires) != 1:
                # See `unsupported-center-revolve-multiple`.
                raise UnsupportedApi(f"{form} on multiple wires carried across center")
            (wire,) = wires
            sketch = wire.sketch
            across_plane = wire.across_plane
        else:
            sketch = self._pending_sketch(form)
        if isinstance(sketch, _Slot) and self._base_solid() is not None:
            raise UnsupportedApi(f"{form} of a slot with existing stock")
        start_at, end_at = _axis_point(axisStart), _axis_point(axisEnd)
        degrees = angleDegrees % 360.0
        if degrees == 0:
            degrees = 360.0
        start = self._plane.point(*start_at)
        end = self._plane.point(*end_at)
        direction = (end[0] - start[0], end[1] - start[1], end[2] - start[2])
        model = arris.build.default_model()
        if across_plane:
            plane = sketch.plane
            height = math.fsum((start[i] - plane.origin[i]) * plane.z[i] for i in range(3))
            rise = math.fsum(direction[i] * plane.z[i] for i in range(3))
            if abs(height) > model.tolerance or abs(rise) > model.angular_tolerance * math.hypot(
                *direction
            ):
                # See after-revolve and tilt-revolve in lofts/plane-change-contexts.json.
                raise UnsupportedApi(f"{form} with an axis outside the carried wire's plane")
        made = model.revolve(
            sketch.profile(), start, direction, degrees * _REVOLVE_RADIANS_PER_DEGREE
        )
        solid = arris.build.Solid.of(made)
        result = self._combined(solid)._with_seams(None)._consume_wires()
        if degrees == 360.0 and result._stack[0] is solid:
            placement = _revolve_seams(solid, sketch, self._plane, start_at, end_at, start)
            object.__setattr__(result, "_revolve_seams", placement)
        return result

    @census_form("Workplane.val", [])
    @_refuse_on_translated_rectangle
    def val(self) -> Solid:
        """Read the solid or compound at the first position on this stack.

        The value keeps the body and its seam records. It can be a program's
        selected result or a tool for `Workplane.cut`. Arguments and a stack
        whose first object is absent or belongs to another kind raise
        `UnsupportedApi`, even if a parent holds a solid.

        >>> import arris_gym.cq as cq
        >>> part = cq.Workplane("XY", origin=(5, -3, 2)).box(2, 4, 6)
        >>> part.val().BoundingBox().center
        Vector: (5.0, -3.0, 2.0)
        """
        if not self._stack or not isinstance(self._stack[0], arris.build.Solid):
            raise UnsupportedApi("Workplane.val on a stack without a solid")
        return Solid._from_solid(self._stack[0], self._seams, standalone_cylinder=False)

    @census_form("Workplane.clean", [])
    @_refuse_on_translated_rectangle
    def clean(self) -> Workplane:
        """Use unified face boundaries to select edges and apply blends on the current solid.

        The child keeps the drawing plane, solid or compound, pending context
        and seam records. Cleanup leaves the body and its topology intact.
        Arguments and stacks without a solid raise `UnsupportedApi`, even if
        a parent holds stock. Selectors and blends still refuse a split
        boundary that requires joining edge fragments (ADR-0040).

        >>> import arris_gym.cq as cq
        >>> box = cq.Workplane("XY").box(2, 4, 6)
        >>> cleaned = box.clean()
        >>> cleaned is box
        False
        >>> cleaned._solids() == box._solids()
        True
        """
        solids = self._solids()
        if not solids:
            raise UnsupportedApi("Workplane.clean on a stack without a solid")
        (solid,) = solids
        child = self._derive(solid)
        object.__setattr__(child, "_unified_edge_solid", solid)
        return child

    @census_form(
        "Workplane.translate", [("tuple", "list", "call")], runtime_aliases=((Vector, "call"),)
    )
    def translate(
        self, vec: tuple[float, float, float] | list[int] | list[float] | Vector, /
    ) -> Workplane:
        """Move the current solid or visible rectangle by a world-space displacement.

        The result keeps the drawing plane and pending placement and has this
        workplane as its parent. A compound moves as one solid. The source
        keeps its geometry. A stack holding one plain pending rectangle
        moves its visible wire. Only `extrude(distance)` can use that child,
        and it consumes the wire where it was drawn.
        Accept a positional Vector, including subclasses, or a tuple or list
        of three numbers excluding booleans.
        Other forms and stack contexts raise `UnsupportedApi`,
        even if a parent holds stock. The kernel validates the displacement.

        >>> import arris_gym.cq as cq
        >>> box = cq.Workplane("YZ", origin=(1, 2, 3)).box(4, 6, 2)
        >>> moved = box.translate(cq.Vector(7, -5, 3))
        >>> moved.val().BoundingBox().center
        Vector: (8.0, -3.0, 6.0)
        >>> rectangle = cq.Workplane("XZ").rect(2, 4)
        >>> rectangle.translate([7, -5, 3]).extrude(3).val().BoundingBox().center
        Vector: (0.0, -1.5, 0.0)
        """
        if issubclass(type(vec), Vector):
            displacement: tuple[float, ...] = cast("Vector", vec)._xyz
        else:
            kind = kind_of(vec)
            if kind == "call":
                raise UnsupportedApi("Workplane.translate(call)")
            numbers = numbers_of(vec, (3,))
            if numbers is None:
                raise UnsupportedApi(f"Workplane.translate({kind} with {shape_of(vec)})")
            displacement = numbers
        self._refuse_translated_rectangle("Workplane.translate")
        dx, dy, dz = displacement

        def move_point(point: _XYZ) -> _XYZ:
            return (point[0] + dx, point[1] + dy, point[2] + dz)

        solids = self._solids()
        if not solids:
            if not self._carried and len(self._stack) == 1 and isinstance(self._stack[0], _Rect):
                (pending,) = self._visible_wires()
                plane = pending.sketch.plane
                origin = move_point(plane.origin)
                visible = pending.sketch.moved_to(
                    arris.build.Workplane(origin, plane.x, plane.y, plane.z)
                )
                if not all(map(math.isfinite, origin)):
                    # Preserve the native refusal at translation. The overflow
                    # and nonfinite controls are in cq-translate-pending-rectangle.
                    visible.profile()
                return self._derive(_TranslatedRectangle(visible, pending))
            raise UnsupportedApi("Workplane.translate on a stack without a solid")
        (solid,) = solids
        moved = solid.moved(displacement)
        child = self._derive(moved)

        if self._seams is not None:
            seams = tuple(seam.translated(displacement) for seam in self._seams)
            object.__setattr__(child, "_seams", seams)
        revolve = self._revolve_seams
        if revolve is not None and revolve.solid is solid:
            placement = replace(revolve, solid=moved, origin=move_point(revolve.origin))
            object.__setattr__(child, "_revolve_seams", placement)
        if self._unified_edge_solid is solid:
            object.__setattr__(child, "_unified_edge_solid", moved)
        return child

    @census_form("Workplane.rotate", [("tuple",), ("tuple",), ("num",)])
    @_refuse_on_translated_rectangle
    def rotate(
        self,
        axisStartPoint: tuple[float, float, float],
        axisEndPoint: tuple[float, float, float],
        angleDegrees: float,
        /,
    ) -> Workplane:
        """Turn the current solid or compound about the directed world line through two points.

        The angle is signed degrees. The child keeps the drawing plane and
        pending placement, and the caller retains its original solid.
        Other argument forms and stacks without a solid raise `UnsupportedApi`.
        The kernel validates the axis and angle.

        >>> import arris_gym.cq as cq
        >>> stock = cq.Workplane("XY", origin=(3, 5, 7)).box(2, 4, 6)
        >>> turned = stock.rotate((1, 2, 0), (1, 2, 1), -90)
        >>> center = turned.val().BoundingBox().center
        >>> (round(center.x, 9), round(center.y, 9), round(center.z, 9))
        (4.0, 0.0, 7.0)
        """
        start = numbers_of(axisStartPoint, (3,))
        end = numbers_of(axisEndPoint, (3,))
        if start is None or end is None:
            raise UnsupportedApi(
                f"Workplane.rotate(start with {shape_of(axisStartPoint)}, "
                f"end with {shape_of(axisEndPoint)}, num)"
            )
        solids = self._solids()
        if not solids:
            raise UnsupportedApi("Workplane.rotate on a stack without a solid")
        (solid,) = solids

        direction = sub(end, start)
        direction_scale = Fraction(1)
        coincident = (0.0, 0.0, 0.0)
        if all(map(math.isfinite, (*start, *end))):
            # Scale by a positive factor to preserve the direction (ADR-0043).
            if not all(map(math.isfinite, direction)):
                direction = sub([value / 2 for value in end], [value / 2 for value in start])
                direction_scale *= 2
            squared = dot(direction, direction)
            if direction != coincident and (
                squared < sys.float_info.min or not math.isfinite(squared)
            ):
                dx, dy, dz = direction
                largest = max(abs(dx), abs(dy), abs(dz))
                direction = (dx / largest, dy / largest, dz / largest)
                direction_scale *= Fraction(largest)
        angle = math.radians(angleDegrees)
        if (
            not all(map(math.isfinite, direction))
            or direction == coincident
            or not math.isfinite(angle)
        ):
            # Native validation owns the order and words of these refusals.
            return self._derive(solid.moved(axis=direction, angle=angle))

        length = math.hypot(*direction)
        unit = tuple(component / length for component in direction)
        sine = math.sin(angle)
        half_sine = math.sin(angle / 2)
        versine = 2 * half_sine * half_sine

        def turn_delta(once: _XYZ) -> _XYZ:
            # Rodrigues' formula gives R(vector) minus vector directly.
            twice = cross(unit, once)
            return (
                sine * once[0] + versine * twice[0],
                sine * once[1] + versine * twice[1],
                sine * once[2] + versine * twice[2],
            )

        # A large offset and a small angle can have a finite shift even
        # when the unscaled cross products overflow.
        scale = max(1.0, *map(abs, start))
        if any(start) and sum(component != 0.0 for component in direction) > 1:
            # cross(end - start, start) = cross(end, start). Form the determinant
            # from the endpoints before rounding can create a false offset
            # from a large component parallel to the line.
            ax, ay, az = map(Fraction, start)
            ex, ey, ez = map(Fraction, end)
            divisor = direction_scale * Fraction(length) * Fraction(scale)
            axis_cross = (
                float((ey * az - ez * ay) / divisor),
                float((ez * ax - ex * az) / divisor),
                float((ex * ay - ey * ax) / divisor),
            )
        else:
            axis_cross = cross(unit, [value / scale for value in start])
        dx, dy, dz = turn_delta(axis_cross)
        sx, sy, sz = dx * scale, dy * scale, dz * scale
        moved = solid.moved((-sx, -sy, -sz), axis=direction, angle=angle)
        child = self._derive(moved)

        def turn_vector(vector: _XYZ) -> _XYZ:
            dx, dy, dz = turn_delta(cross(unit, vector))
            return (vector[0] + dx, vector[1] + dy, vector[2] + dz)

        def turn_point(point: _XYZ) -> _XYZ:
            x, y, z = turn_vector(point)
            return (x - sx, y - sy, z - sz)

        if self._seams is not None:
            seams = tuple(
                replace(
                    seam,
                    point=turn_point(seam.point),
                    axis=turn_vector(seam.axis),
                    side=turn_vector(seam.side),
                    rotated=True,
                )
                for seam in self._seams
            )
            object.__setattr__(child, "_seams", seams)
        revolve = self._revolve_seams
        if revolve is not None and revolve.solid is solid:
            axes = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
            turned_axis = turn_vector(axes[revolve.axial])
            axial = max(range(3), key=lambda index: abs(turned_axis[index]))
            placement = None
            if math.hypot(*cross(turned_axis, axes[axial])) <= solid.model.angular_tolerance:
                placement = RevolveSeams(
                    moved, turn_point(revolve.origin), axial, turn_vector(revolve.side)
                )
            object.__setattr__(child, "_revolve_seams", placement)
        if self._unified_edge_solid is solid:
            object.__setattr__(child, "_unified_edge_solid", moved)
        return child

    @census_form("Workplane.union", [None])
    @_refuse_on_translated_rectangle
    def union(self, toUnion: Workplane) -> Workplane:
        """The chain's solid fused with the solid of `toUnion`, on this plane.

        On a chain that holds no solid, the result is `toUnion`'s solid
        itself, where it stands, on this plane (CadQuery's `union` with no
        solid to fuse with, read on the oracle: `ok-union-on-empty-chain-*`).
        Raises `ValueError` (a CadQuery error, `runtime`) when `toUnion`
        holds no solid. Disjoint solids make a compound: one solid whose body
        holds a shell per piece (ADR-0016).

        >>> import arris_gym.cq as cq
        >>> a = cq.Workplane("XY").box(2, 2, 2)
        >>> b = cq.Workplane("XY").transformed(offset=cq.Vector(1, 1, 1)).box(2, 2, 2)
        >>> round(a.union(b)._solids()[0].measure().volume, 9)
        15.0
        """
        self._refuse_pending("Workplane.union")
        others = self._operand(toUnion, "Workplane.union(Workplane)")
        # With no solid in the chain, the first `_combined` puts the operand's
        # solid on the stack as it is.
        result = self
        for other in others:
            result = result._combined(other)
        return result._with_seams(toUnion._seams)

    @census_form("Workplane.cut", [None])
    @_refuse_on_translated_rectangle
    def cut(self, toCut: Workplane | Solid) -> Workplane:
        """The chain's solid less the tool, on a child on this plane.

        Raises `ValueError` (`runtime`) when the chain holds no solid, in
        CadQuery's words (read on the oracle: `runtime-cut-on-empty-chain`),
        or the Workplane operand holds none. A `Solid` value is one tool,
        including the solid or compound from `val()`. A cut that splits its
        base leaves a compound, one solid with a shell per piece (ADR-0016).

        >>> import arris_gym.cq as cq
        >>> a = cq.Workplane("XY").box(4, 4, 4)
        >>> b = cq.Workplane("XY").box(1, 1, 6)
        >>> round(a.cut(b)._solids()[0].measure().volume, 9)
        60.0
        >>> tool = cq.Solid.makeCylinder(1, 6, cq.Vector(0, 0, -3))
        >>> round(a.cut(tool)._solids()[0].measure().volume, 6)
        51.433629
        """
        self._refuse_pending("Workplane.cut")
        tools: tuple[arris.build.Solid, ...]
        if isinstance(toCut, Solid):
            tools = (toCut._solid,)
        else:
            form = (
                "Workplane.cut(Workplane)"
                if isinstance(toCut, Workplane)
                else "Workplane.cut(Workplane | Solid)"
            )
            tools = self._operand(toCut, form)
        base = self._base_solid()
        if base is None:
            raise ValueError(_NO_SOLID)
        # A cut that splits its base is CadQuery's compound: one solid with a
        # shell per piece (ADR-0016).
        return self._derive(base.cut(*tools))._with_seams(toCut._seams)

    def __copy__(self) -> Workplane:
        return self

    def __deepcopy__(self, memo: object) -> Workplane:
        return self

    def __getattr__(self, name: str) -> NoReturn:
        if is_python_name(name):
            raise AttributeError(name)
        raise UnsupportedApi(f"Workplane.{name}")

    def __setattr__(self, name: str, value: object) -> NoReturn:
        raise UnsupportedApi(f"setting Workplane.{name}")

    def __delattr__(self, name: str) -> NoReturn:
        raise UnsupportedApi(f"deleting Workplane.{name}")
