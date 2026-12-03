"""Supply the proposed rotation to the constructed cq controls inside the worker."""

import math
from dataclasses import replace
from types import SimpleNamespace

import cadquery as cq

from arris_gym.cq import _selector


def _cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


_original_key = _selector._placed_key


def _placed_key(model, info, axis, seams):
    # The moved kernel cylinder can have a roundoff-sized axial component.
    # Run the existing cylindrical placement rule with that component zero.
    if info.axis is not None and 0.0 < abs(info.axis[axis]) <= model.angular_tolerance:
        if seams is not None:
            seams = tuple(seam for seam in seams if abs(seam.axis[axis]) <= model.angular_tolerance)
        info = SimpleNamespace(
            kind=info.kind,
            origin=info.origin,
            axis=tuple(0.0 if i == axis else value for i, value in enumerate(info.axis)),
            radius=info.radius,
        )
    return _original_key(model, info, axis, seams)


def _rotate(source, start, end, degrees):
    (solid,) = source._solids()
    direction = tuple(b - a for a, b in zip(start, end, strict=True))
    if all(math.isfinite(value) for value in (*start, *end)):
        if not all(math.isfinite(value) for value in direction):
            direction = tuple(b / 2 - a / 2 for a, b in zip(start, end, strict=True))
        if not math.isfinite(sum(value * value for value in direction)):
            largest = max(map(abs, direction))
            direction = tuple(value / largest for value in direction)
    angle = math.radians(degrees)
    length = math.hypot(*direction)
    if (
        sum(value * value for value in direction) == 0.0
        or not math.isfinite(length)
        or not math.isfinite(angle)
    ):
        # The kernel owns the errors, including the precedence of axis over angle.
        return source._derive(solid.moved(axis=direction, angle=angle))

    unit = tuple(component / length for component in direction)
    sine, cosine = math.sin(angle), math.cos(angle)

    def vector(v):
        cross = _cross(unit, v)
        cross_twice = _cross(unit, cross)
        return tuple(v[i] + sine * cross[i] + (1.0 - cosine) * cross_twice[i] for i in range(3))

    shift = tuple(a - b for a, b in zip(start, vector(start), strict=True))

    def point(p):
        return tuple(a + b for a, b in zip(vector(p), shift, strict=True))

    moved = solid.moved(shift, axis=direction, angle=angle)
    child = source._derive(moved)
    if source._seams is not None:
        object.__setattr__(
            child,
            "_seams",
            tuple(
                replace(
                    seam, point=point(seam.point), axis=vector(seam.axis), side=vector(seam.side)
                )
                for seam in source._seams
            ),
        )
    revolve = source._revolve_seams
    if revolve is not None and revolve.solid is solid:
        axis = vector(tuple(float(i == revolve.axial) for i in range(3)))
        axial = max(range(3), key=lambda i: abs(axis[i]))
        transverse = math.hypot(*(v for i, v in enumerate(axis) if i != axial))
        placement = None
        if transverse <= solid.model.angular_tolerance:
            placement = replace(
                revolve,
                solid=moved,
                origin=point(revolve.origin),
                axial=axial,
                side=vector(revolve.side),
            )
        object.__setattr__(child, "_revolve_seams", placement)
    if source._unified_edge_solid is solid:
        object.__setattr__(child, "_unified_edge_solid", moved)
    return child


cq.Workplane.rotate = _rotate
_selector._placed_key = _placed_key
