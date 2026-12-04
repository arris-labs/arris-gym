"""CadQuery's explicit drawing plane. Publicly available as `arris_gym.cq.Plane`."""

import math
from typing import NoReturn

import arris.build

from arris_gym.cq._forms import census_form, kind_of
from arris_gym.cq._unsupported import UnsupportedApi, is_python_name
from arris_gym.cq._vector import dot

type _Point = tuple[float, float, float]

# Eight binary64 steps above 1 allow roundoff in the scaled cosine (ADR-0044).
_PERPENDICULAR_COSINE = 2**-49


def _finite_point(value: _Point, name: str) -> _Point:
    """Validate the members of one of the three declared tuple arguments."""
    expected = f"cq.Plane {name} requires three numbers"
    if not issubclass(type(value), tuple):
        raise UnsupportedApi(f"{expected}, got {kind_of(value)}")
    # Inspect the stored members of tuple subclasses, even if they override iteration.
    members = tuple(tuple.__iter__(value))
    if not all(
        issubclass(type(member), int | float) and type(member) is not bool for member in members
    ):
        raise UnsupportedApi(f"{expected}, got tuple of non-numbers")
    if len(members) != 3:
        raise UnsupportedApi(f"{expected}, got {len(members)} numbers")
    try:
        a, b, c = map(float, members)
    except OverflowError as error:
        raise ValueError(f"cq.Plane {name} requires finite components") from error
    if not all(map(math.isfinite, (a, b, c))):
        raise ValueError(f"cq.Plane {name} requires finite components")
    return a, b, c


def _scaled_direction(direction: _Point, name: str) -> _Point:
    """Scale a direction before either taking its norm or passing it to arris."""
    largest = max(map(abs, direction))
    if largest == 0:
        raise ValueError(f"cq.Plane {name} requires a nonzero direction")
    a, b, c = direction
    return a / largest, b / largest, c / largest


class _PlaneType(type):
    def __getattr__(cls, name: str) -> NoReturn:
        if is_python_name(name):
            raise AttributeError(name)
        raise UnsupportedApi(f"Plane.{name}")


class Plane(metaclass=_PlaneType):
    """A frozen drawing plane for starting fresh Workplanes (ADR-0044).

    All three keywords take finite three-number tuples. The nonzero x direction
    and normal must be perpendicular to within binary64 roundoff. Local +Z
    follows the normal, and local +Y follows the cross product of Z and X.
    Unsupported forms and public members raise `UnsupportedApi`. Invalid
    numeric values raise `ValueError`.

    >>> import arris_gym.cq as cq
    >>> plane = cq.Plane(origin=(2, 3, 5), xDir=(0, 2, 0), normal=(3, 0, 4))
    >>> isinstance(cq.Workplane(plane), cq.Workplane)
    True
    """

    __slots__ = ("_plane",)

    _plane: arris.build.Workplane

    @census_form(
        "cq.Plane", keyword_only={"origin": ("tuple",), "xDir": ("tuple",), "normal": ("tuple",)}
    )
    def __init__(self, *, origin: _Point, xDir: _Point, normal: _Point) -> None:
        at = _finite_point(origin, "origin")
        x = _scaled_direction(_finite_point(xDir, "xDir"), "xDir")
        z = _scaled_direction(_finite_point(normal, "normal"), "normal")
        cosine = dot(x, z) / math.sqrt(dot(x, x) * dot(z, z))
        if abs(cosine) > _PERPENDICULAR_COSINE:
            raise ValueError("cq.Plane xDir and normal must be perpendicular")
        object.__setattr__(self, "_plane", arris.build.Workplane.of(at, z, x_axis=x))

    def __getattr__(self, name: str) -> NoReturn:
        if is_python_name(name):
            raise AttributeError(name)
        raise UnsupportedApi(f"Plane.{name}")

    def __setattr__(self, name: str, value: object) -> NoReturn:
        raise UnsupportedApi(f"setting Plane.{name}")

    def __delattr__(self, name: str) -> NoReturn:
        raise UnsupportedApi(f"deleting Plane.{name}")
