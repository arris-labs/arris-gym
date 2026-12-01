"""CadQuery's world-space bounds value, exported as `arris_gym.cq.BoundBox`."""

from __future__ import annotations

from typing import NoReturn

from arris_gym.cq._unsupported import UnsupportedApi, is_python_name
from arris_gym.cq._vector import Vector


class _BoundBoxType(type):
    def __getattr__(cls, name: str) -> NoReturn:
        if is_python_name(name):
            raise AttributeError(name)
        raise UnsupportedApi(f"BoundBox.{name}")


class BoundBox(metaclass=_BoundBoxType):
    """The read-only world-space bounds returned by `Solid.BoundingBox()`.

    The coordinates `xmin`, `ymin`, `zmin`, `xmax`, `ymax` and `zmax`
    give the two corners. The lengths `xlen`, `ylen` and `zlen` are
    each maximum minus minimum. `center` is the midpoint. Direct
    construction, attribute changes and other public members raise
    `UnsupportedApi`.

    >>> import arris_gym.cq as cq
    >>> bounds = cq.Workplane("XY").box(2, 4, 6).val().BoundingBox()
    >>> bounds.xmin, bounds.xmax, bounds.ylen, bounds.center.z
    (-1.0, 1.0, 4.0, 0.0)
    """

    __slots__ = ("center", "xlen", "xmax", "xmin", "ylen", "ymax", "ymin", "zlen", "zmax", "zmin")

    xmin: float
    ymin: float
    zmin: float
    xmax: float
    ymax: float
    zmax: float
    xlen: float
    ylen: float
    zlen: float
    center: Vector

    def __new__(cls, *args: object, **kwargs: object) -> BoundBox:
        raise UnsupportedApi("cq.BoundBox")

    @classmethod
    def _from_corners(
        cls, lo: tuple[float, float, float], hi: tuple[float, float, float]
    ) -> BoundBox:
        box = object.__new__(cls)
        xmin, ymin, zmin = lo
        xmax, ymax, zmax = hi
        object.__setattr__(box, "xmin", xmin)
        object.__setattr__(box, "ymin", ymin)
        object.__setattr__(box, "zmin", zmin)
        object.__setattr__(box, "xmax", xmax)
        object.__setattr__(box, "ymax", ymax)
        object.__setattr__(box, "zmax", zmax)
        object.__setattr__(box, "xlen", xmax - xmin)
        object.__setattr__(box, "ylen", ymax - ymin)
        object.__setattr__(box, "zlen", zmax - zmin)
        object.__setattr__(
            box, "center", Vector((xmin + xmax) / 2, (ymin + ymax) / 2, (zmin + zmax) / 2)
        )
        return box

    def __copy__(self) -> BoundBox:
        return self

    def __deepcopy__(self, memo: object) -> BoundBox:
        return self

    def __getattr__(self, name: str) -> NoReturn:
        if is_python_name(name):
            raise AttributeError(name)
        raise UnsupportedApi(f"BoundBox.{name}")

    def __setattr__(self, name: str, value: object) -> NoReturn:
        raise UnsupportedApi(f"setting BoundBox.{name}")

    def __delattr__(self, name: str) -> NoReturn:
        raise UnsupportedApi(f"deleting BoundBox.{name}")
