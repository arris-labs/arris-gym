"""Prove vertical solid cylinders and tiled cylindrical walls."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from math import isfinite
from typing import Literal

import arris

from arris_gym.describe._native import reconcile_cylinder_regions
from arris_gym.describe._records import BoundaryGrade

type _Point2 = tuple[float, float]
type _Point3 = tuple[float, float, float]
type _WallPatch = tuple[arris.TrimWall, tuple[arris.TrimUse, ...]]

# Each index denotes the open sector from this ray to the next counterclockwise.
_RAYS = ((1, 0), (0, 1), (-1, 0), (0, -1))
_SECTORS_PER_TURN = len(_RAYS)
_SECTORS_PER_HALF_TURN = _SECTORS_PER_TURN // 2
_HALF_TURNS = (-2, -1, 1, 2)


@dataclass(frozen=True, order=True)
class CylinderBoundary:
    """A proved outward cylinder with closed disks at its lower and upper heights."""

    axis: _Point2
    radius: float
    low: float
    high: float


def _closed_ring(
    center: _Point3, radius: float, winding: int, uses: tuple[arris.TrimUse, ...]
) -> bool:
    arcs: list[arris.TrimArc] = []
    for use in uses:
        image = use.image
        if (
            not isinstance(image, arris.TrimArc)
            or image.center != center
            or image.radius != radius
            or image.sweep * winding not in (1, 2)
            or image.start not in _RAYS
        ):
            return False
        x, y = image.start
        if image.end != ((-x, -y) if abs(image.sweep) == 1 else image.start):
            return False
        arcs.append(image)
    return sum(abs(arc.sweep) for arc in arcs) == 2 and all(
        arc.end == following.start for arc, following in zip(arcs, arcs[1:] + arcs[:1], strict=True)
    )


def _arc_image(image: arris.TrimArc) -> tuple[_Point3, float, _Point2, _Point2, int]:
    return image.center, image.radius, image.start, image.end, image.sweep


def _wall_sectors(wall: arris.TrimWall, uses: tuple[arris.TrimUse, ...]) -> tuple[int, ...]:
    if wall.start not in _RAYS or wall.sweep not in _HALF_TURNS or len(uses) != 4:
        return ()
    start = _RAYS.index(wall.start)
    sweep = _SECTORS_PER_HALF_TURN * wall.sweep
    # Find the counterclockwise interval independently of material orientation.
    first = start + min(0, sweep)
    last = first + abs(sweep)
    ray_a, ray_b = _RAYS[first % _SECTORS_PER_TURN], _RAYS[last % _SECTORS_PER_TURN]
    lower_sweep = abs(wall.sweep)
    if wall.side == "inward":
        # Reversing material reverses the directed loop. The lower rim
        # starts at the other ray and traverses the interval clockwise.
        ray_a, ray_b = ray_b, ray_a
        lower_sweep = -lower_sweep
    x, y = wall.axis
    radius = Fraction(wall.radius)
    ax, ay = Fraction(x) + radius * ray_a[0], Fraction(y) + radius * ray_a[1]
    bx, by = Fraction(x) + radius * ray_b[0], Fraction(y) + radius * ray_b[1]
    expected = (
        ((x, y, wall.low), wall.radius, ray_a, ray_b, lower_sweep),
        ((bx, by, wall.low), (bx, by, wall.high)),
        ((x, y, wall.high), wall.radius, ray_b, ray_a, -lower_sweep),
        ((ax, ay, wall.high), (ax, ay, wall.low)),
    )
    actual = tuple(
        _arc_image(image) if isinstance(image, arris.TrimArc) else (image.start, image.end)
        for image in (use.image for use in uses)
    )
    if not any(actual == expected[i:] + expected[:i] for i in range(len(expected))):
        return ()
    return tuple(sector % _SECTORS_PER_TURN for sector in range(first, last))


def _walls_tile(
    axis: _Point2,
    radius: float,
    low: float,
    high: float,
    walls: list[_WallPatch],
    *,
    side: Literal["outward", "inward"],
) -> bool:
    changes = {low: [0] * _SECTORS_PER_TURN, high: [0] * _SECTORS_PER_TURN}
    for wall, uses in walls:
        if (
            wall.axis != axis
            or wall.radius != radius
            or wall.side != side
            or not low <= wall.low < wall.high <= high
        ):
            return False
        sectors = _wall_sectors(wall, uses)
        if not sectors:
            return False
        starts = changes.setdefault(wall.low, [0] * _SECTORS_PER_TURN)
        ends = changes.setdefault(wall.high, [0] * _SECTORS_PER_TURN)
        for sector in sectors:
            starts[sector] += 1
            ends[sector] -= 1

    # Multiplicity is constant on each open band. Reconciliation has already
    # paired every bounded, oppositely traversed image. The exact loops above
    # place those pairs on the incident patches, including seams and cap rims.
    multiplicity = [0] * _SECTORS_PER_TURN
    for height in sorted(changes)[:-1]:
        for sector, change in enumerate(changes[height]):
            multiplicity[sector] += change
        if multiplicity != [1] * _SECTORS_PER_TURN:
            return False
    return True


def prove_cylinder_shell(regions: tuple[arris.TrimRegion, ...]) -> CylinderBoundary | None:
    """Prove a closed outward cylinder from one shell reconciled with native inventory."""
    disks: list[tuple[arris.TrimDisc, tuple[arris.TrimUse, ...]]] = []
    walls: list[_WallPatch] = []
    for region in regions:
        kind = region.kind
        uses = region.loops[0].uses
        if isinstance(kind, arris.TrimDisc):
            disks.append((kind, uses))
        elif isinstance(kind, arris.TrimWall):
            walls.append((kind, uses))
        else:
            return None

    if len(disks) != 2:
        return None
    (bottom, bottom_uses), (top, top_uses) = sorted(disks, key=lambda cap: cap[0].center[2])
    x, y, low = bottom.center
    axis, radius, high = (x, y), bottom.radius, top.center[2]
    if (
        not all(map(isfinite, (x, y, low, high, radius)))
        or radius <= 0
        or low >= high
        or top.center[:2] != axis
        or top.radius != radius
        or (bottom.normal_z, top.normal_z) != (-1, 1)
        or not _closed_ring(bottom.center, radius, bottom.normal_z, bottom_uses)
        or not _closed_ring(top.center, radius, top.normal_z, top_uses)
        or not _walls_tile(axis, radius, low, high, walls, side="outward")
    ):
        return None

    return CylinderBoundary(axis, radius, low, high)


def _strictly_separated(left: CylinderBoundary, right: CylinderBoundary) -> bool:
    if left.high < right.low or right.high < left.low:
        return True
    dx = Fraction(left.axis[0]) - Fraction(right.axis[0])
    dy = Fraction(left.axis[1]) - Fraction(right.axis[1])
    radii = Fraction(left.radius) + Fraction(right.radius)
    return dx**2 + dy**2 > radii**2


def _separated_collection(
    cylinders: list[CylinderBoundary],
) -> tuple[CylinderBoundary, ...] | None:
    if not cylinders or any(not _strictly_separated(a, b) for a, b in combinations(cylinders, 2)):
        return None
    return tuple(sorted(cylinders))


def prove_cylinder_collection(
    model: arris.Model, body: arris.Body, native_json: str, evidence: arris.TrimEvidence
) -> tuple[CylinderBoundary, ...] | None:
    """Prove that a checked body's boundary consists of strictly separated solid cylinders."""
    shells = reconcile_cylinder_regions(model, body, native_json, evidence)
    if shells is None:
        return None
    cylinders = []
    for shell in shells:
        cylinder = prove_cylinder_shell(shell)
        if cylinder is None:
            return None
        cylinders.append(cylinder)
    return _separated_collection(cylinders)


def compare_cylinder_collections(
    candidate: tuple[CylinderBoundary, ...] | None,
    target: tuple[CylinderBoundary, ...] | None,
) -> BoundaryGrade:
    """Compare exact component coordinates when both collections have been proved."""
    if candidate is None or target is None:
        return BoundaryGrade.UNDECIDED
    return BoundaryGrade.MATCH if candidate == target else BoundaryGrade.DIFFERENT
