"""Transient geometry substitutions loaded only inside the Gym program worker."""

import math

import arris
import arris.build as b
import cadquery as cq
from arris_gym.cq._selector import _exact_centre
from arris_gym.cq._vector import cross

# The locked oracle accepts dimensions at this threshold. Below it, the
# cone builder regards a cap, height or change of radius as degenerate.
_CONE_RESOLUTION = 1e-7


def _cone(radius1, radius2, height, point, direction, /):
    radius1, radius2, height = (float(value) for value in (radius1, radius2, height))
    p = point._xyz
    coords = direction._xyz
    length = math.sqrt(sum(component * component for component in coords))
    if not (math.isfinite(length) and length > 0):
        raise ValueError("cone direction must have a finite nonzero length")
    if not all(math.isfinite(value) for value in (*p, radius1, radius2, height)):
        raise ValueError("cone placement and dimensions must be finite")
    if height < _CONE_RESOLUTION:
        raise ValueError("cone height is below the oracle's resolution")
    if abs(radius1 - radius2) < _CONE_RESOLUTION:
        raise ValueError("cone radii coincide within the oracle's resolution")
    if any(radius != 0 and radius < _CONE_RESOLUTION for radius in (radius1, radius2)):
        raise ValueError("nonzero cone radius is below the oracle's resolution")

    axis = tuple(v / length for v in coords)
    x, y, z = axis
    if sum(v != 0 for v in axis) == 1:
        sign = 1.0 if (x or y or z) > 0 else -1.0
        side = (sign, 0.0, 0.0) if z else (0.0, 0.0, sign)
    else:
        # A meridian about the axis. Choose a well-conditioned generator.
        reference = (1.0, 0.0, 0.0) if abs(x) <= abs(y) else (0.0, 1.0, 0.0)
        radial = cross(axis, reference)
        side = tuple(v / math.hypot(*radial) for v in radial)
    plane = b.Workplane.of(p, cross(side, axis), side)
    profile = [(0.0, 0.0)]
    if radius1:
        profile.append((radius1, 0.0))
    if radius2:
        profile.append((radius2, height))
    profile.append((0.0, height))
    solid = b.Sketch(plane, arris.Loop.polygon(profile)).revolve("y", math.tau)
    # The existing record describes cylinders. Conical seams use the
    # selector's existing bounded rule where an axial key is unavailable.
    return cq.Solid._from_solid(solid, (), standalone_cylinder=True)


def _with_boolean_seams(source, tools, result):
    groups = (source._seams, *(tool._seams for tool in tools))
    seams = None if any(group is None for group in groups) else sum(groups, ())
    return cq.Solid._from_solid(result, seams, standalone_cylinder=True)


def _fuse(source, /, *tools):
    return _with_boolean_seams(source, tools, source._solid.fuse(*(tool._solid for tool in tools)))


def _cut(source, /, *tools):
    return _with_boolean_seams(source, tools, source._solid.cut(*(tool._solid for tool in tools)))


def _add(source, other, /):
    return cq.Vector(*(a + b for a, b in zip(source._xyz, other._xyz, strict=True)))


def _mul(source, scalar, /):
    return cq.Vector(*(value * scalar for value in source._xyz))


def _cone_seams(shape):
    solid = shape._solid
    model = solid.model
    return [
        _exact_centre(model, edge)
        for edge in model.edges(solid.body)
        if model.curve(edge).kind == "line"
    ]


cq.Solid.makeCone = staticmethod(_cone)
cq.Solid.fuse = _fuse
cq.Solid.cut = _cut
cq.Vector.__add__ = _add
cq.Vector.__mul__ = _mul
