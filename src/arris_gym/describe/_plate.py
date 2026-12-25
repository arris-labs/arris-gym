"""Prove the oriented boundary of a rectangular plate with two through bores."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise
from math import isfinite

import arris

from ._cylinder import CylinderBoundary, _closed_ring, _Point2, _Point3, _WallPatch, _walls_tile
from ._native import _position, reconcile_plate_regions
from ._records import BoundaryGrade

type _Bore = tuple[float, float, float]  # World X, world Y, radius.
type _Uses = tuple[arris.TrimUse, ...]

# Outward normals of the sides encountered on a counterclockwise cap perimeter.
_SIDE_NORMALS = ((0, -1), (1, 0), (0, 1), (-1, 0))


@dataclass(frozen=True)
class PlateExterior:
    """The box bounds and sorted openings proved from the plate's planar regions."""

    min_corner: _Point3
    max_corner: _Point3
    bores: tuple[_Bore, _Bore]


@dataclass(frozen=True)
class PlateBoundary:
    """A proved plate with a tiled inward wall joining each pair of cap rims."""

    exterior: PlateExterior


type ProvedBoundary = PlateBoundary | tuple[CylinderBoundary, ...]


def _directed_rectangle(uses: _Uses, corners: tuple[_Point3, ...]) -> bool:
    sides = []
    for use in uses:
        image = use.image
        if not isinstance(image, arris.TrimLine):
            return False
        sides.append((image.start, image.end))
    expected = list(pairwise((*corners, corners[0])))
    return any(sides == expected[i:] + expected[:i] for i in range(len(expected)))


def _cap_loops(region: arris.TrimRegion) -> tuple[_Uses, tuple[arris.TrimLoop, ...]] | None:
    outer = [loop.uses for loop in region.loops if loop.role == "outer"]
    inner = tuple(loop for loop in region.loops if loop.role == "inner")
    if len(region.loops) != 3 or len(outer) != 1 or len(inner) != 2:
        return None
    return outer[0], inner


def _cap_bores(
    holes: tuple[arris.TrimLoop, ...], height: float, normal: int
) -> tuple[_Bore, _Bore] | None:
    bores = []
    for loop in holes:
        if not loop.uses or not isinstance(arc := loop.uses[0].image, arris.TrimArc):
            return None
        # The certified world image uses the spatial circle. Forward projection
        # to a cap chart can round its center under arris ADR-0153.
        x, y, z = arc.center
        radius = arc.radius
        if (
            z != height
            or not all(map(isfinite, (x, y, radius)))
            or radius <= 0
            or not _closed_ring((x, y, z), radius, -normal, loop.uses)
        ):
            return None
        bores.append((x, y, radius))
    first, second = sorted(bores)
    return first, second


def _strict_clearance(
    bores: tuple[_Bore, _Bore], left: float, front: float, right: float, back: float
) -> bool:
    circles = [tuple(map(Fraction, bore)) for bore in bores]
    for x, y, radius in circles:
        if not (
            left < x - radius and x + radius < right and front < y - radius and y + radius < back
        ):
            return False
    (x1, y1, r1), (x2, y2, r2) = circles
    return (x1 - x2) ** 2 + (y1 - y2) ** 2 > (r1 + r2) ** 2


def _side_uses(
    sides: dict[_Point2, tuple[_Point3, _Uses]],
    footprint: tuple[_Point2, ...],
    low: float,
    high: float,
) -> _Uses | None:
    exterior: list[arris.TrimUse] = []
    for normal, (start, end) in zip(
        _SIDE_NORMALS, pairwise((*footprint, footprint[0])), strict=True
    ):
        origin, uses = sides[normal]
        axis = 0 if normal[0] else 1
        corners = ((*start, low), (*end, low), (*end, high), (*start, high))
        if origin[axis] != start[axis] or not _directed_rectangle(uses, corners):
            return None
        exterior.extend(uses)
    return tuple(exterior)


def prove_plate_exterior(regions: tuple[arris.TrimRegion, ...]) -> PlateExterior | None:
    """Prove two congruent caps, four joined sides and paired holes in a reconciled shell."""
    caps = []
    sides: dict[_Point2, tuple[_Point3, _Uses]] = {}
    for region in regions:
        kind = region.kind
        if isinstance(kind, arris.TrimPlanar):
            caps.append((kind, region))
        elif isinstance(kind, arris.TrimVerticalPlanar):
            if (
                kind.normal_xy not in _SIDE_NORMALS
                or kind.normal_xy in sides
                or len(region.loops) != 1
                or region.loops[0].role != "outer"
            ):
                return None
            sides[kind.normal_xy] = kind.origin, region.loops[0].uses
        elif not isinstance(kind, arris.TrimWall):
            return None

    if len(caps) != 2 or len(sides) != len(_SIDE_NORMALS):
        return None
    (bottom, bottom_region), (top, top_region) = sorted(caps, key=lambda cap: cap[0].origin[2])
    low, high = bottom.origin[2], top.origin[2]
    if not (
        isfinite(low)
        and isfinite(high)
        and low < high
        and (bottom.normal_z, top.normal_z) == (-1, 1)
    ):
        return None
    lower_loops, upper_loops = _cap_loops(bottom_region), _cap_loops(top_region)
    if lower_loops is None or upper_loops is None:
        return None
    lower_uses, lower_holes = lower_loops
    upper_uses, upper_holes = upper_loops
    lower_images = [use.image for use in lower_uses]
    xy = [
        (image.start[0], image.start[1])
        for image in lower_images
        if isinstance(image, arris.TrimLine)
    ]
    if len(xy) != 4 or any(not isfinite(coord) for point in xy for coord in point):
        return None
    xs, ys = zip(*xy, strict=True)
    left, right, front, back = min(xs), max(xs), min(ys), max(ys)
    if left == right or front == back:
        return None
    footprint = ((left, front), (right, front), (right, back), (left, back))
    if not (
        _directed_rectangle(lower_uses, tuple((*point, low) for point in reversed(footprint)))
        and _directed_rectangle(upper_uses, tuple((*point, high) for point in footprint))
    ):
        return None

    side_uses = _side_uses(sides, footprint, low, high)
    if side_uses is None:
        return None
    exterior = (*lower_uses, *upper_uses, *side_uses)
    positions = {_position(use.position) for use in exterior}
    # Reconciliation pairs reversed images by edge identity. All 24 uses of
    # the twelve box edges must pair within the six planar perimeters.
    if any(_position(use.opposite) not in positions for use in exterior):
        return None

    bores = _cap_bores(lower_holes, low, bottom.normal_z)
    if (
        bores is None
        or bores != _cap_bores(upper_holes, high, top.normal_z)
        or not _strict_clearance(bores, left, front, right, back)
    ):
        return None
    return PlateExterior((left, front, low), (right, back, high), bores)


def prove_plate_shell(regions: tuple[arris.TrimRegion, ...]) -> PlateBoundary | None:
    """Prove a complete two-bore plate from its sole reconciled shell."""
    exterior = prove_plate_exterior(regions)
    if exterior is None:
        return None
    walls: dict[_Bore, list[_WallPatch]] = {bore: [] for bore in exterior.bores}
    for region in regions:
        if isinstance(wall := region.kind, arris.TrimWall):
            bore = (*wall.axis, wall.radius)
            if bore not in walls:
                return None
            walls[bore].append((wall, region.loops[0].uses))

    low, high = exterior.min_corner[2], exterior.max_corner[2]
    for bore, patches in walls.items():
        x, y, radius = bore
        if not _walls_tile((x, y), radius, low, high, patches, side="inward"):
            return None
    return PlateBoundary(exterior)


def prove_plate_boundary(
    model: arris.Model, body: arris.Body, native_json: str, evidence: arris.TrimEvidence
) -> PlateBoundary | None:
    """Prove that a checked body's boundary is a rectangular plate with two through bores."""
    regions = reconcile_plate_regions(model, body, native_json, evidence)
    return prove_plate_shell(regions) if regions is not None else None


def compare_proved_boundaries(
    candidate: ProvedBoundary | None, target: ProvedBoundary | None
) -> BoundaryGrade:
    """Compare exact coordinates of proved forms, identifying signed zeros."""
    if candidate is None or target is None:
        return BoundaryGrade.UNDECIDED
    # A plate has vertical planar patches. Cylinder collections have none,
    # so their boundary records use distinct types and always compare unequal.
    return BoundaryGrade.MATCH if candidate == target else BoundaryGrade.DIFFERENT
