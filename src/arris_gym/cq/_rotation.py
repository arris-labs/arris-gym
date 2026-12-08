"""Shared native world-line rotation and seam placement (ADR-0043)."""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass, replace
from fractions import Fraction

import arris.build

from arris_gym.cq._selector import Seam
from arris_gym.cq._vector import cross, dot, sub

_XYZ = tuple[float, float, float]


def _turn_delta(unit: _XYZ, sine: float, versine: float, once: _XYZ) -> _XYZ:
    # Rodrigues' formula gives R(vector) minus vector directly.
    twice = cross(unit, once)
    return (
        sine * once[0] + versine * twice[0],
        sine * once[1] + versine * twice[1],
        sine * once[2] + versine * twice[2],
    )


@dataclass(frozen=True)
class Rotation:
    """The valid native motion, also applied to the body's placement records."""

    unit: _XYZ
    sine: float
    versine: float
    shift: _XYZ

    def turn_vector(self, vector: _XYZ) -> _XYZ:
        dx, dy, dz = _turn_delta(self.unit, self.sine, self.versine, cross(self.unit, vector))
        return (vector[0] + dx, vector[1] + dy, vector[2] + dz)

    def turn_point(self, point: _XYZ) -> _XYZ:
        x, y, z = self.turn_vector(point)
        sx, sy, sz = self.shift
        return (x - sx, y - sy, z - sz)

    def turn_seams(self, seams: tuple[Seam, ...] | None) -> tuple[Seam, ...] | None:
        if seams is None:
            return None
        return tuple(
            replace(
                seam,
                point=self.turn_point(seam.point),
                axis=self.turn_vector(seam.axis),
                side=self.turn_vector(seam.side),
                rotated=True,
            )
            for seam in seams
        )


def rotate_solid(
    solid: arris.build.Solid, start: _XYZ, end: _XYZ, angle_degrees: float
) -> tuple[arris.build.Solid, Rotation | None]:
    """Move a native solid about the directed world line from start to end."""
    direction = sub(end, start)
    direction_scale = Fraction(1)
    coincident = (0.0, 0.0, 0.0)
    if all(map(math.isfinite, (*start, *end))):
        # Scale by a positive factor to preserve the direction (ADR-0043).
        if not all(map(math.isfinite, direction)):
            direction = sub([value / 2 for value in end], [value / 2 for value in start])
            direction_scale *= 2
        squared = dot(direction, direction)
        if direction != coincident and (squared < sys.float_info.min or not math.isfinite(squared)):
            dx, dy, dz = direction
            largest = max(abs(dx), abs(dy), abs(dz))
            direction = (dx / largest, dy / largest, dz / largest)
            direction_scale *= Fraction(largest)
    angle = math.radians(angle_degrees)
    if (
        not all(map(math.isfinite, direction))
        or direction == coincident
        or not math.isfinite(angle)
    ):
        # Native validation owns the order and words of these refusals.
        return solid.moved(axis=direction, angle=angle), None

    length = math.hypot(*direction)
    unit = (direction[0] / length, direction[1] / length, direction[2] / length)
    sine = math.sin(angle)
    half_sine = math.sin(angle / 2)
    versine = 2 * half_sine * half_sine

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
    dx, dy, dz = _turn_delta(unit, sine, versine, axis_cross)
    sx, sy, sz = dx * scale, dy * scale, dz * scale
    moved = solid.moved((-sx, -sy, -sz), axis=direction, angle=angle)
    return moved, Rotation(unit, sine, versine, (sx, sy, sz))
