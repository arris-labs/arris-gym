"""CadQuery's solid value. Publicly available as `arris_gym.cq.Solid`."""

from __future__ import annotations

import math
from dataclasses import replace
from typing import NoReturn, cast, overload

import arris
import arris.build

from arris_gym.cq._bound_box import BoundBox
from arris_gym.cq._forms import census_form, numbers_of, shape_of
from arris_gym.cq._rotation import rotate_solid
from arris_gym.cq._selector import Seam, seams_of
from arris_gym.cq._unsupported import UnsupportedApi, is_python_name
from arris_gym.cq._vector import Vector, cross
from arris_gym.cq._wire import Wire

_UP = Vector(0, 0, 1)
# CadQuery's cone builder treats smaller nonzero radii, heights and
# changes of radius as degenerate.
_CONE_RESOLUTION = 1e-7
# CadQuery's box builder rejects dimensions at or below this admission limit (ADR-0047).
_BOX_MIN_DIMENSION = 1e-7


def _rotation_kind(value: object) -> str:
    """Classify rotation values without reading instance or metaclass attributes."""
    cls = type(value)
    if cls is bool:
        return "bool"
    if issubclass(cls, int | float):
        return "num"
    if issubclass(cls, tuple):
        return "tuple"
    if issubclass(cls, list):
        return "list"
    if issubclass(cls, str):
        return "str"
    if value is None:
        return "none"
    if issubclass(cls, Vector):
        return "call"
    return "object"


def _rotation_float(value: float) -> float:
    """Read the stored number of an admitted int or float, including subclasses."""
    if issubclass(type(value), float):
        return float.__float__(value)
    return int.__float__(cast("int", value))


def _cone_side(axis: tuple[float, float, float]) -> tuple[float, float, float]:
    """The native meridian, measured on the axial and (1, 2, 3) controls."""
    x, y, z = axis
    if sum(component != 0 for component in axis) == 1:
        sign = 1.0 if (x or y or z) > 0 else -1.0
        return (sign, 0.0, 0.0) if z else (0.0, 0.0, sign)

    reference = (1.0, 0.0, 0.0) if abs(x) <= abs(y) else (0.0, 1.0, 0.0)
    a, b, c = cross(axis, reference)
    length = math.hypot(a, b, c)
    return a / length, b / length, c / length


class _SolidType(type):
    @census_form(
        "cq.Solid.makeCylinder",
        [("num",), ("num",), ("call",)],
        alternatives=([("num",), ("num",), ("call",), ("call",)],),
    )
    def makeCylinder(cls, radius: float, height: float, pnt: Vector, dir: Vector = _UP, /) -> Solid:
        """A full cylinder from `pnt` along `dir`, both in world coordinates.

        Height is measured along the unit direction. The default is +Z.
        The base and direction must be vectors. The kernel validates radius,
        height and direction and reports any refusal in its own words.

        >>> import arris_gym as ag
        >>> program = (
        ...     "import cadquery as cq\\n"
        ...     "result = cq.Solid.makeCylinder(1, 6, cq.Vector(1, 1, 3), cq.Vector(0, 0, -1))"
        ... )
        >>> result = ag.run(program, dialect="cq")
        >>> result.status.value, tuple(round(v, 9) for v in result.measures.centroid)
        ('ok', (1.0, 1.0, 0.0))
        """
        if not isinstance(pnt, Vector) or not isinstance(dir, Vector):
            raise UnsupportedApi("cq.Solid.makeCylinder requires Vector base and direction")
        built = arris.build.Solid.cylinder(pnt._xyz, dir._xyz, radius, height)
        seams = None
        # ADR-0039 records the seam sides for world-axis directions. An
        # oblique tool uses the bounded seam rule.
        x, y, z = dir._xyz
        if sum(component != 0 for component in dir._xyz) == 1:
            axial = x or y or z
            sign = 1.0 if axial > 0 else -1.0
            side = (sign, 0.0, 0.0) if z else (0.0, 0.0, sign)
            seams = seams_of(built, side)
        return cast("type[Solid]", cls)._from_solid(built, seams, standalone_cylinder=True)

    @census_form(
        "cq.Solid.makeCone",
        [("num",), ("num",), ("num",), ("Vector",), ("Vector",)],
        runtime_aliases=((Vector, "Vector"),),
    )
    def makeCone(
        cls, radius1: float, radius2: float, height: float, pnt: Vector, dir: Vector, /
    ) -> Solid:
        """Build a full cone along the supplied world direction.

        Height is measured along the unit direction. One radius may be zero
        to give a tip. Invalid dimensions and directions raise `ValueError`.
        Unsupported argument forms raise `UnsupportedApi`.

        >>> import arris_gym.cq as cq
        >>> pnt, axis = cq.Vector(5, -2, 1), cq.Vector(-2, 0, 0)
        >>> cone = cq.Solid.makeCone(2, 1, 3, pnt, axis)
        >>> cone.BoundingBox().xmin, cone.BoundingBox().xmax
        (2.0, 5.0)
        """
        radius1, radius2, height = float(radius1), float(radius2), float(height)
        x, y, z = dir._xyz
        length = math.sqrt(sum(component * component for component in dir._xyz))
        if not (math.isfinite(length) and length > 0):
            raise ValueError("cone direction must have a finite nonzero length")
        if not all(math.isfinite(value) for value in (*pnt._xyz, radius1, radius2, height)):
            raise ValueError("cone placement and dimensions must be finite")
        if height < _CONE_RESOLUTION:
            raise ValueError("cone height is below the construction resolution")
        if abs(radius1 - radius2) < _CONE_RESOLUTION:
            raise ValueError("cone radii coincide within the construction resolution")
        if any(radius != 0 and radius < _CONE_RESOLUTION for radius in (radius1, radius2)):
            raise ValueError("nonzero cone radius is below the construction resolution")

        axis = (x / length, y / length, z / length)
        side = _cone_side(axis)
        plane = arris.build.Workplane.of(pnt._xyz, cross(side, axis), side)
        profile = [(0.0, 0.0)]
        if radius1:
            profile.append((radius1, 0.0))
        if radius2:
            profile.append((radius2, height))
        profile.append((0.0, height))
        built = arris.build.Sketch(plane, arris.Loop.polygon(profile)).revolve("y", math.tau)
        # Conical seams use the selector's bounded rule.
        return cast("type[Solid]", cls)._from_solid(built, (), standalone_cylinder=True)

    @census_form(
        "cq.Solid.extrudeLinear",
        [("Wire",), ("list",), ("Vector",)],
        runtime_aliases=((Wire, "Wire"), (Vector, "Vector")),
    )
    def extrudeLinear(cls, outerWire: Wire, innerWires: list[Wire], vecNormal: Vector, /) -> Solid:
        """Extrude a standalone polygon wire in either direction along world Y.

        The inner-wire list must be empty. A zero or nonfinite displacement
        raises `ValueError`. Other argument forms and directions raise
        `UnsupportedApi`. The wire remains available for another extrusion.

        >>> from arris_gym import cq
        >>> points = [cq.Vector(x, 5, z) for x, z in [(0, 0), (3, 0), (0, 4), (0, 0)]]
        >>> wire = cq.Wire.makePolygon(points)
        >>> box = cq.Solid.extrudeLinear(wire, [], cq.Vector(0, -2, 0)).BoundingBox()
        >>> box.ymin, box.ymax
        (3.0, 5.0)
        """
        if not issubclass(type(outerWire), Wire) or not issubclass(type(vecNormal), Vector):
            raise UnsupportedApi("Solid.extrudeLinear requires a Wire and a Vector displacement")
        # Use the stored length even for a list subclass.
        if not issubclass(type(innerWires), list) or list.__len__(innerWires) != 0:
            raise UnsupportedApi("Solid.extrudeLinear requires an empty inner-wire list")
        dx, dy, dz = vecNormal._xyz
        if not all(math.isfinite(component) for component in (dx, dy, dz)):
            raise ValueError("Solid.extrudeLinear displacement must be finite")
        if dx or dz:
            raise UnsupportedApi("Solid.extrudeLinear requires a world Y displacement")
        if dy == 0:
            raise ValueError("Solid.extrudeLinear displacement must be nonzero")
        corners = outerWire._corners
        plane = arris.build.Workplane.of((0, corners[0][1], 0), (0, -1, 0), (1, 0, 0))
        outline = arris.Loop.polygon([(x, z) for x, _, z in corners])
        built = arris.build.Sketch(plane, outline).extrude(-dy)
        return cast("type[Solid]", cls)._from_solid(built, (), standalone_cylinder=True)

    @census_form(
        "cq.Solid.makeBox",
        [("num",), ("num",), ("num",), ("Vector",)],
        runtime_aliases=((Vector, "Vector"),),
    )
    def makeBox(cls, length: float, width: float, height: float, pnt: Vector, /) -> Solid:
        """Place a box with lower corner `pnt` and sides along world +X, +Y and +Z.

        Each dimension must be finite and greater than 1e-7. The lower
        and upper corners must be finite. Invalid coordinates or dimensions
        raise `ValueError`. Other argument forms raise `UnsupportedApi`.

        >>> from arris_gym import cq
        >>> bounds = cq.Solid.makeBox(2, 3, 4, cq.Vector(-3, 5, 7)).BoundingBox()
        >>> bounds.xmax, bounds.ymax, bounds.zmax
        (-1.0, 8.0, 11.0)
        """
        dimensions = length, width, height
        if not all(
            issubclass(type(value), int | float) and type(value) is not bool for value in dimensions
        ):
            raise UnsupportedApi("Solid.makeBox requires numeric dimensions")
        if not all(math.isfinite(value) and value > _BOX_MIN_DIMENSION for value in dimensions):
            raise ValueError("Solid.makeBox dimensions must be finite and greater than 1e-7")
        x, y, z = pnt._xyz
        opposite = (x + length, y + width, z + height)
        if not all(math.isfinite(value) for value in (*pnt._xyz, *opposite)):
            raise ValueError("Solid.makeBox corners must be finite")
        built = arris.build.Solid.box(pnt._xyz, opposite)
        return cast("type[Solid]", cls)._from_solid(built, (), standalone_cylinder=True)

    def __getattr__(cls, name: str) -> NoReturn:
        if is_python_name(name):
            raise AttributeError(name)
        raise UnsupportedApi(f"Solid.{name}")


class Solid(metaclass=_SolidType):
    """A frozen solid or compound from a factory, `Workplane.val` or a solid operation.

    It can be a `cq` program's selected result or a tool for `Workplane.cut`,
    and `BoundingBox()` gives its world-space bounds. Direct construction,
    attribute changes and other CadQuery methods raise `UnsupportedApi`.

    >>> import arris_gym.cq as cq
    >>> isinstance(cq.Solid.makeCylinder(1, 6, cq.Vector(1, 1, 3)), cq.Solid)
    True
    """

    __slots__ = ("_seams", "_solid", "_standalone_cylinder", "_unified_edges")

    _seams: tuple[Seam, ...] | None
    _solid: arris.build.Solid
    _standalone_cylinder: bool
    _unified_edges: bool

    def __new__(cls, *args: object, **kwargs: object) -> Solid:
        raise UnsupportedApi("cq.Solid")

    @classmethod
    def _from_solid(
        cls,
        solid: arris.build.Solid,
        seams: tuple[Seam, ...] | None,
        *,
        standalone_cylinder: bool,
        unified_edges: bool = False,
    ) -> Solid:
        value = object.__new__(cls)
        object.__setattr__(value, "_solid", solid)
        object.__setattr__(value, "_seams", seams)
        object.__setattr__(value, "_standalone_cylinder", standalone_cylinder)
        object.__setattr__(value, "_unified_edges", unified_edges)
        return value

    @census_form("Solid.BoundingBox", [])
    def BoundingBox(self) -> BoundBox:
        """Return the tight world-space bounds of this solid or compound.

        Arguments, including an explicit tolerance, raise `UnsupportedApi`.

        >>> import arris_gym.cq as cq
        >>> bounds = cq.Solid.makeCylinder(1, 6, cq.Vector(1, 1, 3)).BoundingBox()
        >>> bounds.xlen, bounds.zmin, bounds.zmax
        (2.0, 3.0, 9.0)
        """
        bounds = self._solid.model.tight_bounds(self._solid.body)
        if bounds is None:
            raise ValueError("the kernel reports no bounds for the body")
        return BoundBox._from_corners(*bounds)

    @census_form("Solid.scale", [("num",)])
    def scale(self, factor: float, /) -> Solid:
        """Copy this solid or compound by scaling about the world origin.

        The kernel validates the factor. The source remains usable, including
        when the positive finite factor is one.

        >>> import arris_gym.cq as cq
        >>> source = cq.Workplane("XY", origin=(5, -3, 2)).box(2, 4, 6).val()
        >>> source.scale(2).BoundingBox().center
        Vector: (10.0, -6.0, 4.0)
        """
        factor_type = type(factor)
        if not issubclass(factor_type, int | float):
            raise UnsupportedApi("Solid.scale requires a number")
        # Match the binding's conversion and use the same float for the seam.
        scalar = float.__float__(factor) if issubclass(factor_type, float) else float(factor)
        source = self._solid
        scaled = source.apply(source.model.scale_body(source.body, scalar))
        seams = None
        if self._seams is not None:
            seams = tuple(
                replace(
                    seam,
                    point=(seam.point[0] * scalar, seam.point[1] * scalar, seam.point[2] * scalar),
                    radius=seam.radius * scalar,
                )
                for seam in self._seams
            )
        return Solid._from_solid(
            scaled,
            seams,
            standalone_cylinder=self._standalone_cylinder,
            unified_edges=self._unified_edges,
        )

    @census_form("Solid.translate", [("tuple", "call")], runtime_aliases=((Vector, "call"),))
    def translate(self, vec: tuple[float, float, float] | Vector, /) -> Solid:
        """Copy the solid or compound with a world-space displacement.

        Accept a three-number tuple or a vector, including vector subclasses.
        Other forms raise `UnsupportedApi`. The source keeps its original placement.

        >>> import arris_gym.cq as cq
        >>> source = cq.Workplane("XY", origin=(5, -3, 2)).box(2, 4, 6).val()
        >>> source.translate(-source.BoundingBox().center).BoundingBox().center
        Vector: (0.0, 0.0, 0.0)
        """
        if issubclass(type(vec), Vector):
            displacement: tuple[float, ...] | None = cast("Vector", vec)._xyz
        else:
            displacement = numbers_of(vec, (3,)) if issubclass(type(vec), tuple) else None
        if displacement is None:
            raise UnsupportedApi(
                f"Solid.translate requires a Vector or tuple of 3 numbers, got {shape_of(vec)}"
            )
        moved = self._solid.moved(displacement)
        seams = None
        if self._seams is not None:
            seams = tuple(seam.translated(displacement) for seam in self._seams)
        return Solid._from_solid(
            moved,
            seams,
            standalone_cylinder=self._standalone_cylinder,
            unified_edges=self._unified_edges,
        )

    @census_form(
        "Solid.rotate",
        [("tuple",), ("tuple",), ("num",)],
        runtime_kind=_rotation_kind,
    )
    def rotate(
        self,
        axisStartPoint: tuple[float, float, float],
        axisEndPoint: tuple[float, float, float],
        angleDegrees: float,
        /,
    ) -> Solid:
        """Copy the solid or compound about the directed world line from start to end.

        Pass two positional triples of numbers and a signed angle in degrees.
        The source remains usable, including after a zero turn. The copy
        retains the bounds policy and unified edge selection, and its seam
        records follow the body. The kernel validates the axis and angle.
        Other forms, including Boolean coordinates or angles, raise
        `UnsupportedApi`. Numeric conversion can raise `OverflowError`.

        >>> import arris_gym.cq as cq
        >>> source = cq.Workplane("XY", origin=(3, 5, 7)).box(2, 4, 6).val()
        >>> center = source.rotate((1, 2, 0), (1, 2, 1), -90).BoundingBox().center
        >>> tuple(round(value, 9) for value in (center.x, center.y, center.z))
        (4.0, 0.0, 7.0)
        """
        reason = "Solid.rotate requires two three-number tuples and a numeric angle"
        if tuple.__len__(axisStartPoint) != 3 or tuple.__len__(axisEndPoint) != 3:
            raise UnsupportedApi(reason)
        # Read stored coordinates even when a tuple subclass overrides iteration.
        start = tuple(tuple.__iter__(axisStartPoint))
        end = tuple(tuple.__iter__(axisEndPoint))
        if not all(_rotation_kind(value) == "num" for value in (*start, *end)):
            raise UnsupportedApi(reason)
        ax, ay, az = map(_rotation_float, start)
        bx, by, bz = map(_rotation_float, end)
        moved, rotation = rotate_solid(
            self._solid, (ax, ay, az), (bx, by, bz), _rotation_float(angleDegrees)
        )
        return Solid._from_solid(
            moved,
            self._seams if rotation is None else rotation.turn_seams(self._seams),
            standalone_cylinder=self._standalone_cylinder,
            unified_edges=self._unified_edges,
        )

    @census_form("Solid.clean", [])
    def clean(self, /) -> Solid:
        """Copy this solid or compound with unified edge selection.

        The body, topology, bounds policy and seam records stay intact.
        Wrapping the copy in `Workplane(obj=solid)` uses unified face
        boundaries for edge selection and blends. Selectors and blends
        that need joined boundary fragments raise `UnsupportedApi`.
        Translating, scaling or rotating the copy carries this selection behavior.
        A new Boolean result uses ordinary edge selection. The source
        keeps its selection behavior. Arguments raise `UnsupportedApi`.

        >>> import arris_gym.cq as cq
        >>> stock = cq.Workplane("XY").box(2, 4, 6).val()
        >>> cleaned = stock.clean()
        >>> cleaned is stock
        False
        >>> cleaned.BoundingBox().xlen
        2.0
        """
        return Solid._from_solid(
            self._solid,
            self._seams,
            standalone_cylinder=self._standalone_cylinder,
            unified_edges=True,
        )

    @census_form(
        "Solid.fuse",
        [("Solid",)],
        alternatives=([("Solid",)] * 4,),
        runtime_aliases=((lambda: Solid, "Solid"),),
    )
    def fuse(self, /, *others: Solid) -> Solid:
        """Join this solid or compound with one or four positional tools.

        A disjoint union returns a compound. All operands remain usable.
        Other argument forms raise `UnsupportedApi`.

        >>> import arris_gym.cq as cq
        >>> box = cq.Workplane("XY").box(2, 2, 2).val()
        >>> box.fuse(box.translate((4, 0, 0))).BoundingBox().xlen
        6.0
        """
        if not all(issubclass(type(other), Solid) for other in others):
            raise UnsupportedApi("Solid.fuse requires Solid operands")
        return self._boolean_result(self._solid.fuse(*(other._solid for other in others)), others)

    @overload
    def cut(self, first: Solid, /) -> Solid: ...

    @overload
    def cut(self, first: Solid, second: Solid, /) -> Solid: ...

    @census_form(
        "Solid.cut",
        [("Solid",)],
        alternatives=([("Solid",)] * 2,),
        runtime_aliases=((lambda: Solid, "Solid"),),
    )
    def cut(self, first: Solid, /, *others: Solid) -> Solid:
        """Remove one or two positional solid or compound tools from this value.

        A split returns a compound. All operands remain usable. Other argument
        forms raise `UnsupportedApi`.

        >>> import arris_gym as ag
        >>> program = (
        ...     'import cadquery as cq\\n'
        ...     'box = cq.Workplane("XY").box(4, 2, 2).val()\\n'
        ...     'hole = cq.Solid.makeCylinder(0.5, 4, cq.Vector(-1, 0, -2))\\n'
        ...     'result = box.cut(hole, hole.translate((2, 0, 0)))'
        ... )
        >>> cut = ag.run(program, dialect="cq")
        >>> round(cut.measures.volume, 6)
        12.858407
        """
        tools = (first, *others)
        if not all(issubclass(type(tool), Solid) for tool in tools):
            raise UnsupportedApi("Solid.cut requires Solid operands")
        return self._boolean_result(self._solid.cut(*(tool._solid for tool in tools)), tools)

    def _boolean_result(self, result: arris.build.Solid, tools: tuple[Solid, ...]) -> Solid:
        seams = self._seams
        for tool in tools:
            seams = None if seams is None or tool._seams is None else seams + tool._seams
        return Solid._from_solid(result, seams, standalone_cylinder=True)

    def __copy__(self) -> Solid:
        return self

    def __deepcopy__(self, memo: object) -> Solid:
        return self

    def __getattr__(self, name: str) -> NoReturn:
        if is_python_name(name):
            raise AttributeError(name)
        raise UnsupportedApi(f"Solid.{name}")

    def __setattr__(self, name: str, value: object) -> NoReturn:
        raise UnsupportedApi(f"setting Solid.{name}")

    def __delattr__(self, name: str) -> NoReturn:
        raise UnsupportedApi(f"deleting Solid.{name}")
