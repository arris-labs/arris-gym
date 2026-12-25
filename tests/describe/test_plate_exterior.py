"""Exercise the plate boundary proof with checked bodies and altered trim images."""

from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock

import arris
import pytest

from arris_gym import run
from arris_gym.describe._cylinder import prove_cylinder_collection
from arris_gym.describe._native import reconcile_plate_regions
from arris_gym.describe._plate import (
    PlateBoundary,
    PlateExterior,
    compare_proved_boundaries,
    prove_plate_boundary,
    prove_plate_exterior,
    prove_plate_shell,
)
from arris_gym.describe._records import BoundaryGrade
from arris_gym.sandbox.outcome import Status

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/reconstruction"
type _Regions = tuple[arris.TrimRegion, ...]
type _Bore = tuple[float, float, float]
type _Readback = tuple[arris.Model, arris.Body, str, arris.TrimEvidence]

_PLATE_4001 = PlateExterior((-10, -10, -1), (10, 10, 1), ((-4.001, 0, 1), (4.001, 0, 1)))


def _fixture_program(slug: str) -> str:
    return (_FIXTURES / slug / "program.py").read_text()


def _checked_readback(program: str) -> _Readback:
    result = run(program)
    assert result.status is Status.OK, result.message
    assert result.body is not None
    model = arris.Model()
    body = model.read_body(result.body.data).body
    report = model.check(body, "full")
    assert report.ok
    assert not report.unchecked
    return model, body, model.write_body_json(body), model.world_trim_images(body)


def _read_plate(slug: str) -> _Regions:
    regions = reconcile_plate_regions(*_checked_readback(_fixture_program(slug)))
    assert regions is not None
    return regions


def _replace[T](record: T, spec: type[T], fields: str, **changes: object) -> T:
    values = {name: getattr(record, name) for name in fields.split()}
    return Mock(spec=spec, **(values | changes))


def _arc(arc: arris.TrimArc, **changes: object) -> arris.TrimArc:
    return _replace(arc, arris.TrimArc, "center radius start end sweep", **changes)


def _use(use: arris.TrimUse, **changes: object) -> arris.TrimUse:
    return _replace(use, arris.TrimUse, "position edge image opposite", **changes)


def _loop(loop: arris.TrimLoop, uses: tuple[arris.TrimUse, ...]) -> arris.TrimLoop:
    return _replace(loop, arris.TrimLoop, "role", uses=uses)


def _with_region(regions: _Regions, index: int, **changes: object) -> _Regions:
    region = _replace(regions[index], arris.TrimRegion, "shell face kind loops", **changes)
    return (*regions[:index], region, *regions[index + 1 :])


def _cap_index(regions: _Regions, height: float) -> int:
    return next(
        i
        for i, region in enumerate(regions)
        if isinstance(kind := region.kind, arris.TrimPlanar) and kind.origin[2] == height
    )


def _with_cap_bores(regions: _Regions, height: float, replacements: tuple[_Bore, ...]) -> _Regions:
    index = _cap_index(regions, height)
    replacement = iter(replacements)
    loops = []
    for loop in regions[index].loops:
        if loop.role == "outer":
            loops.append(loop)
            continue
        x, y, radius = next(replacement)
        uses = []
        for use in loop.uses:
            arc = use.image
            assert isinstance(arc, arris.TrimArc)
            uses.append(_use(use, image=_arc(arc, center=(x, y, height), radius=radius)))
        loops.append(_loop(loop, tuple(uses)))
    return _with_region(regions, index, loops=tuple(loops))


def _reverse_loop(loop: arris.TrimLoop) -> arris.TrimLoop:
    reversed_uses = []
    for use in reversed(loop.uses):
        image = use.image
        if isinstance(image, arris.TrimArc):
            image = _arc(image, start=image.end, end=image.start, sweep=-image.sweep)
        else:
            image = Mock(spec=arris.TrimLine, start=image.end, end=image.start)
        reversed_uses.append(_use(use, image=image))
    return _loop(loop, tuple(reversed_uses))


@pytest.mark.parametrize("slug", ["plate-4001", "plate-4002", "plate-split-bore"])
def test_plate_exterior_uses_spatial_rims_even_where_cap_projection_rounds(slug: str) -> None:
    # The 4001 charts reconstruct the right center one representable step
    # above 4.001. The bore, including on the split control, is at 4.001.
    x = 4.002 if slug == "plate-4002" else 4.001
    assert prove_plate_exterior(_read_plate(slug)) == PlateExterior(
        (-10, -10, -1), (10, 10, 1), ((-x, 0, 1), (x, 0, 1))
    )


@pytest.fixture(scope="module")
def plate() -> _Regions:
    """Provide a reconciled plate with a full ring and a split ring on each cap."""
    return _read_plate("plate-split-bore")


def test_pair_cap_bores_independent_of_loop_position(plate: _Regions) -> None:
    top = _cap_index(plate, 1)
    first, second, outer = plate[top].loops
    assert (first.role, second.role, outer.role) == ("inner", "inner", "outer")
    reordered = _with_region(plate, top, loops=(outer, second, first))
    assert prove_plate_exterior(reordered) == PlateExterior(
        (-10, -10, -1), (10, 10, 1), ((-4.001, 0, 1), (4.001, 0, 1))
    )


@pytest.mark.parametrize("fault", ["outer-winding", "inner-winding", "open-split-ring"])
def test_refuse_wrong_cap_loop(plate: _Regions, fault: str) -> None:
    top = _cap_index(plate, 1)
    split, whole, outer = plate[top].loops
    assert len(split.uses) == 2
    assert (split.role, whole.role, outer.role) == ("inner", "inner", "outer")
    if fault == "outer-winding":
        outer = _reverse_loop(outer)
    elif fault == "inner-winding":
        whole = _reverse_loop(whole)
    else:
        first, second = split.uses
        # Both arcs lie on the same circle and have the correct winding, but
        # their endpoints cannot join when they trace the same semicircle.
        split = _loop(split, (first, _use(second, image=first.image)))
    assert prove_plate_exterior(_with_region(plate, top, loops=(split, whole, outer))) is None


@pytest.mark.parametrize("fault", ["bounds", "normal", "center", "radius"])
def test_refuse_mismatched_caps(plate: _Regions, fault: str) -> None:
    top = _cap_index(plate, 1)
    region = plate[top]
    if fault == "normal":
        kind = region.kind
        assert isinstance(kind, arris.TrimPlanar)
        wrong = _replace(kind, arris.TrimPlanar, "origin", normal_z=-1)
        altered = _with_region(
            plate, top, kind=wrong, loops=tuple(map(_reverse_loop, region.loops))
        )
    elif fault == "bounds":
        split, whole, outer = region.loops
        cap_uses = []
        for use in outer.uses:
            line = use.image
            assert isinstance(line, arris.TrimLine)
            # Keep the cap a closed rectangle. It is wider by one step on the right.
            start, end = (
                (math.nextafter(x, math.inf) if x == 10 else x, y, z)
                for x, y, z in (line.start, line.end)
            )
            cap_uses.append(_use(use, image=Mock(spec=arris.TrimLine, start=start, end=end)))
        altered = _with_region(plate, top, loops=(split, whole, _loop(outer, tuple(cap_uses))))
    else:
        x = math.nextafter(4.001, math.inf) if fault == "center" else 4.001
        radius = math.nextafter(1.0, math.inf) if fault == "radius" else 1.0
        altered = _with_cap_bores(plate, 1, ((-4.001, 0, 1), (x, 0, radius)))
    assert prove_plate_exterior(altered) is None


@pytest.mark.parametrize("fault", ["displaced", "reversed", "wall-opposite"])
def test_refuse_side_without_the_box_edges(plate: _Regions, fault: str) -> None:
    side, kind = next(
        (i, kind)
        for i, region in enumerate(plate)
        if isinstance(kind := region.kind, arris.TrimVerticalPlanar) and kind.normal_xy == (1, 0)
    )
    (loop,) = plate[side].loops
    if fault == "displaced":
        # Translate the support and all four trims as one rectangle.
        x = math.nextafter(kind.origin[0], math.inf)
        kind = _replace(kind, arris.TrimVerticalPlanar, "normal_xy", origin=(x, *kind.origin[1:]))
        uses = []
        for use in loop.uses:
            line = use.image
            assert isinstance(line, arris.TrimLine)
            image = Mock(spec=arris.TrimLine, start=(x, *line.start[1:]), end=(x, *line.end[1:]))
            uses.append(_use(use, image=image))
        loop = _loop(loop, tuple(uses))
    elif fault == "reversed":
        loop = _reverse_loop(loop)
    else:
        wall = next(region for region in plate if isinstance(region.kind, arris.TrimWall))
        first, *rest = loop.uses
        loop = _loop(loop, (_use(first, opposite=wall.loops[0].uses[0].position), *rest))
    assert prove_plate_exterior(_with_region(plate, side, kind=kind, loops=(loop,))) is None


@pytest.mark.parametrize(
    ("bores", "clear"),
    [
        pytest.param(((-4, 0, 1), (9, 0, 1)), False, id="outer-touch"),
        pytest.param(((-4, 0, 1), (0, 9, math.nextafter(1.0, math.inf))), False, id="outer-cross"),
        pytest.param(((-4, 0, 1), (9, 0, math.nextafter(1.0, 0.0))), True, id="outer-gap"),
        pytest.param(((0, 0, 2), (3, 4, 3)), False, id="diagonal-touch"),
        pytest.param(((0, 0, 2), (3, 4, math.nextafter(3.0, math.inf))), False, id="overlap"),
        pytest.param(((0, 0, 2), (3, 4, math.nextafter(3.0, 0.0))), True, id="inner-gap"),
        pytest.param(((-4, 0, 1), (4, 0, 0)), False, id="zero-radius"),
    ],
)
def test_clearance_is_strict_in_exact_world_coordinates(
    plate: _Regions, bores: tuple[_Bore, _Bore], clear: bool
) -> None:
    # In each one-step case the relevant sum rounds to the touching value.
    altered = _with_cap_bores(_with_cap_bores(plate, -1, bores), 1, bores)
    expected = PlateExterior((-10, -10, -1), (10, 10, 1), bores) if clear else None
    assert prove_plate_exterior(altered) == expected


def _banded_plate(*, angular: bool, axis_z: int = 1) -> str:
    lower, upper = (-2, 0) if axis_z > 0 else (0, 2)
    if angular:
        tools = f"""from arris import Loop, Segment
from arris.build import Sketch, Solid, Workplane

outline = Loop.path((1, 0), [Segment.arc((-1, 0), (0, 1)), Segment.arc((1, 0), (0, -1))])
lower_plane = Workplane.of((-4.001, 0, {lower}), (0, 0, {axis_z}), (0, 1, 0))
upper_plane = Workplane.of((-4.001, 0, {upper}), (0, 0, {axis_z}), (0, 1, 0))
lower = Sketch(lower_plane, outline).extrude(2)
upper = Sketch(upper_plane, outline).extrude(2)
"""
    else:
        tools = f"""from arris.build import Solid

lower = Solid.cylinder((-4.001, 0, {lower}), (0, 0, {axis_z}), 1, 2)
upper = Solid.cylinder((-4.001, 0, {upper}), (0, 0, {axis_z}), 1, 2)
"""
    return (
        tools
        + """plate = Solid.box((-10, -10, -1), (10, 10, 1))
right = Solid.cylinder((4.001, 0, -2), (0, 0, 1), 1, 4)
result = plate.cut(lower.fuse(upper), right)
"""
    )


@pytest.fixture(scope="module")
def proved_plate() -> PlateBoundary:
    """Prove the two unpartitioned bores of the frozen plate."""
    boundary = prove_plate_boundary(*_checked_readback(_fixture_program("plate-4001")))
    assert boundary is not None
    assert boundary == PlateBoundary(_PLATE_4001)
    return boundary


@pytest.mark.parametrize(
    ("program", "left_bands"),
    [
        pytest.param(_fixture_program("plate-split-bore"), [(-1, 1, -1)] * 2, id="angular"),
        pytest.param(_banded_plate(angular=False), [(-1, 0, -2), (0, 1, -2)], id="axial"),
        pytest.param(
            _banded_plate(angular=True), [(-1, 0, -1)] * 2 + [(0, 1, -1)] * 2, id="combined"
        ),
        pytest.param(
            _banded_plate(angular=True, axis_z=-1),
            [(-1, 0, 1)] * 2 + [(0, 1, 1)] * 2,
            id="combined-reversed-charts",
        ),
    ],
)
def test_inward_wall_subdivisions_match_the_unpartitioned_plate(
    proved_plate: PlateBoundary, program: str, left_bands: list[tuple[int, int, int]]
) -> None:
    readback = _checked_readback(program)
    _, _, _, evidence = readback
    assert evidence.complete
    assert (
        sorted(
            (wall.low, wall.high, wall.sweep)
            for region in evidence.regions
            if isinstance(wall := region.kind, arris.TrimWall) and wall.axis == (-4.001, 0)
        )
        == left_bands
    )
    split = prove_plate_boundary(*readback)
    assert split == proved_plate
    assert compare_proved_boundaries(split, proved_plate) is BoundaryGrade.MATCH
    assert compare_proved_boundaries(proved_plate, split) is BoundaryGrade.MATCH


@pytest.fixture(scope="module")
def banded_plate() -> _Regions:
    """Provide one reconciled bore split both axially and angularly."""
    regions = reconcile_plate_regions(*_checked_readback(_banded_plate(angular=True)))
    assert regions is not None
    assert prove_plate_shell(regions) == PlateBoundary(_PLATE_4001)
    return regions


def _upper_wall(regions: _Regions) -> int:
    return next(
        index
        for index, region in enumerate(regions)
        if isinstance(wall := region.kind, arris.TrimWall)
        and (wall.axis, wall.low, wall.start) == ((-4.001, 0), 0, (0, -1))
    )


@pytest.mark.parametrize("direction", [math.inf, -math.inf], ids=["gap", "overlap"])
def test_refuse_one_step_errors_on_half_of_one_bore_join(
    banded_plate: _Regions, direction: float
) -> None:
    index = _upper_wall(banded_plate)
    region = banded_plate[index]
    wall = region.kind
    assert isinstance(wall, arris.TrimWall)
    (loop,) = region.loops
    new_low = math.nextafter(wall.low, direction)
    uses = []
    for use in loop.uses:
        image = use.image
        if isinstance(image, arris.TrimLine):
            start, end = (
                (*point[:2], new_low if point[2] == wall.low else point[2])
                for point in (image.start, image.end)
            )
            image = _replace(image, arris.TrimLine, "start end", start=start, end=end)
        elif image.center[2] == wall.low:
            image = _arc(image, center=(*image.center[:2], new_low))
        uses.append(_use(use, image=image))

    # Change the band's bound and all three incident trim images together.
    changed = _replace(wall, arris.TrimWall, "axis radius high start sweep side", low=new_low)
    altered = _with_region(banded_plate, index, kind=changed, loops=(_loop(loop, tuple(uses)),))
    assert prove_plate_exterior(altered) == _PLATE_4001
    assert prove_plate_shell(altered) is None


@pytest.mark.parametrize("fault", ["outward-material", "reversed-loop"])
def test_refuse_wrong_wall_orientation(banded_plate: _Regions, fault: str) -> None:
    index = _upper_wall(banded_plate)
    region = banded_plate[index]
    wall = region.kind
    assert isinstance(wall, arris.TrimWall)
    (loop,) = region.loops
    if fault == "outward-material":
        wall = _replace(wall, arris.TrimWall, "axis radius low high start sweep", side="outward")
    altered = _with_region(banded_plate, index, kind=wall, loops=(_reverse_loop(loop),))
    assert prove_plate_exterior(altered) == _PLATE_4001
    assert prove_plate_shell(altered) is None


def test_refuse_exchanged_rims_between_bores() -> None:
    regions = _read_plate("plate-4001")
    rims = []
    for index, region in enumerate(regions):
        if isinstance(region.kind, arris.TrimWall):
            (loop,) = region.loops
            use_index, arc = next(
                (i, image)
                for i, use in enumerate(loop.uses)
                if isinstance(image := use.image, arris.TrimArc) and image.center[2] == -1
            )
            rims.append((index, use_index, arc))

    left, right = rims
    for (index, use_index, _), other in ((left, right), (right, left)):
        (loop,) = regions[index].loops
        uses = list(loop.uses)
        uses[use_index] = _use(uses[use_index], image=other[2])
        regions = _with_region(regions, index, loops=(_loop(loop, tuple(uses)),))
    assert prove_plate_exterior(regions) == _PLATE_4001
    assert prove_plate_shell(regions) is None


def test_refuse_extra_walls_on_either_unmatched_or_already_tiled_support(
    banded_plate: _Regions,
) -> None:
    duplicate = banded_plate[_upper_wall(banded_plate)]
    foreign = next(
        region for region in _read_plate("plate-4002") if isinstance(region.kind, arris.TrimWall)
    )
    for extra in (foreign, duplicate):
        altered = (*banded_plate, extra)
        assert prove_plate_exterior(altered) == _PLATE_4001
        assert prove_plate_shell(altered) is None


def test_equal_wall_area_can_hide_an_angular_gap_in_one_band(banded_plate: _Regions) -> None:
    index = _upper_wall(banded_plate)
    wall = banded_plate[index].kind
    assert isinstance(wall, arris.TrimWall)
    (opposite,) = (
        region
        for region in banded_plate
        if isinstance(other := region.kind, arris.TrimWall)
        and (other.axis, other.low, other.high, other.sweep)
        == (wall.axis, wall.low, wall.high, wall.sweep)
        and other.start == (-wall.start[0], -wall.start[1])
    )
    # Duplicate the complementary half in this band. Each patch still has
    # an exact loop and the total wall area and patch count are conserved.
    altered = (*banded_plate[:index], opposite, *banded_plate[index + 1 :])
    assert prove_plate_exterior(altered) == _PLATE_4001
    assert prove_plate_shell(altered) is None


def test_compare_plates_and_solid_cylinders_only_with_complete_proofs(
    proved_plate: PlateBoundary,
) -> None:
    other = prove_plate_boundary(*_checked_readback(_fixture_program("plate-4002")))
    assert other == PlateBoundary(
        PlateExterior((-10, -10, -1), (10, 10, 1), ((-4.002, 0, 1), (4.002, 0, 1)))
    )
    cylinder_readback = _checked_readback(_fixture_program("cylinder"))
    cylinders = prove_cylinder_collection(*cylinder_readback)
    assert cylinders is not None
    assert prove_plate_boundary(*cylinder_readback) is None
    signed_zero = PlateBoundary(replace(_PLATE_4001, bores=((-4.001, -0.0, 1), (4.001, 0, 1))))

    for boundary, expected in (
        (other, BoundaryGrade.DIFFERENT),
        (cylinders, BoundaryGrade.DIFFERENT),
        (signed_zero, BoundaryGrade.MATCH),
        (None, BoundaryGrade.UNDECIDED),
    ):
        assert compare_proved_boundaries(proved_plate, boundary) is expected
        assert compare_proved_boundaries(boundary, proved_plate) is expected
