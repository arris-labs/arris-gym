"""`Vector`: CadQuery's three numbers, as a frozen value. Private: `arris_gym.cq`
exports it."""

from __future__ import annotations

from collections.abc import Sequence
from typing import NoReturn

from arris_gym.cq._forms import census_form
from arris_gym.cq._unsupported import UnsupportedApi, is_python_name


def cross(a: Sequence[float], b: Sequence[float]) -> tuple[float, float, float]:
    """The cross product of two three-dimensional directions."""
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def dot(a: Sequence[float], b: Sequence[float]) -> float:
    """The dot product of two three-dimensional directions."""
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def sub(a: Sequence[float], b: Sequence[float]) -> tuple[float, float, float]:
    """The displacement from point `b` to point `a`."""
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


class Vector:
    """CadQuery's `Vector(x, y, z)`: three floats, read as `x`, `y` and `z`.

    In the subset a `Vector` is what `Workplane.transformed` takes as its
    `offset` (a point in the workplane's coordinates) and its `rotate` (three
    angles in degrees). Guarantees: no operation changes a `Vector`; a name
    the subset lacks raises `UnsupportedApi` naming it (`Vector.Length`), and
    so does setting an attribute.

    >>> import arris_gym.cq as cq
    >>> v = cq.Vector(1, 2, 3)
    >>> (v.x, v.y, v.z)
    (1.0, 2.0, 3.0)
    >>> try:
    ...     v.Length
    ... except cq.UnsupportedApi as error:
    ...     print(error)
    Vector.Length
    """

    __slots__ = ("_xyz",)

    _xyz: tuple[float, float, float]

    @census_form("cq.Vector", [("num",)] * 3)
    def __init__(self, x: float, y: float, z: float) -> None:
        object.__setattr__(self, "_xyz", (float(x), float(y), float(z)))

    @property
    def x(self) -> float:
        """The first number."""
        return self._xyz[0]

    @property
    def y(self) -> float:
        """The second number."""
        return self._xyz[1]

    @property
    def z(self) -> float:
        """The third number."""
        return self._xyz[2]

    def __repr__(self) -> str:
        return f"Vector: {self._xyz!r}"

    def __neg__(self) -> Vector:
        """Return a frozen vector with each component negated.

        >>> import arris_gym.cq as cq
        >>> -cq.Vector(2, -3, 1)
        Vector: (-2.0, 3.0, -1.0)
        """
        return Vector(-self.x, -self.y, -self.z)

    @census_form("Vector.__mul__", [("num",)])
    def __mul__(self, scalar: float, /) -> Vector:
        """Return a frozen vector with each component multiplied by a number.

        >>> import arris_gym.cq as cq
        >>> cq.Vector(2, -3, 1) * 2.5
        Vector: (5.0, -7.5, 2.5)
        """
        factor = float(scalar)
        return Vector(self.x * factor, self.y * factor, self.z * factor)

    @census_form("Vector.__add__", [("call",)])
    def __add__(self, other: Vector, /) -> Vector:
        """Return a frozen vector with corresponding components added.

        >>> import arris_gym.cq as cq
        >>> cq.Vector(2, -3, 1) + cq.Vector(-1, 1, 2)
        Vector: (1.0, -2.0, 3.0)
        """
        if not issubclass(type(other), Vector):
            raise UnsupportedApi("Vector.__add__ requires a Vector")
        return Vector(self.x + other.x, self.y + other.y, self.z + other.z)

    def __copy__(self) -> Vector:
        return self

    def __deepcopy__(self, memo: object) -> Vector:
        return self

    def __getattr__(self, name: str) -> NoReturn:
        if is_python_name(name):
            raise AttributeError(name)
        raise UnsupportedApi(f"Vector.{name}")

    def __setattr__(self, name: str, value: object) -> NoReturn:
        raise UnsupportedApi(f"setting Vector.{name}")

    def __delattr__(self, name: str) -> NoReturn:
        raise UnsupportedApi(f"deleting Vector.{name}")
