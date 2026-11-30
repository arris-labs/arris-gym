"""CadQuery's standalone solid. Publicly available as `arris_gym.cq.Solid`."""

from __future__ import annotations

from typing import NoReturn, cast

import arris.build

from arris_gym.cq._forms import census_form
from arris_gym.cq._selector import Seam, seams_of
from arris_gym.cq._unsupported import UnsupportedApi, is_python_name
from arris_gym.cq._vector import Vector

_UP = Vector(0, 0, 1)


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
        value = object.__new__(cast("type[Solid]", cls))
        object.__setattr__(value, "_solid", built)
        object.__setattr__(value, "_seams", seams)
        return value

    def __getattr__(cls, name: str) -> NoReturn:
        if is_python_name(name):
            raise AttributeError(name)
        raise UnsupportedApi(f"Solid.{name}")


class Solid(metaclass=_SolidType):
    """A frozen standalone solid made by the class factory `Solid.makeCylinder`.

    It can be a `cq` program's selected result or a tool for `Workplane.cut`.
    Direct construction, attribute changes and CadQuery methods on the value raise
    `UnsupportedApi`.

    >>> import arris_gym.cq as cq
    >>> isinstance(cq.Solid.makeCylinder(1, 6, cq.Vector(1, 1, 3)), cq.Solid)
    True
    """

    __slots__ = ("_seams", "_solid")

    _seams: tuple[Seam, ...] | None
    _solid: arris.build.Solid

    def __new__(cls, *args: object, **kwargs: object) -> Solid:
        raise UnsupportedApi("cq.Solid")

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
