"""Exercise the plate's planar proof with checked bodies and altered trim images."""

from __future__ import annotations

import math
from pathlib import Path
from unittest.mock import Mock

import arris
import pytest

from arris_gym import run
from arris_gym.describe._native import reconcile_plate_regions
from arris_gym.describe._plate import PlateExterior, prove_plate_exterior
from arris_gym.sandbox.outcome import Status

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/reconstruction"
type _Regions = tuple[arris.TrimRegion, ...]
type _Bore = tuple[float, float, float]


def _read_plate(slug: str) -> _Regions:
    result = run((_FIXTURES / slug / "program.py").read_text())
    assert result.status is Status.OK, result.message
    assert result.body is not None
    model = arris.Model()
    body = model.read_body(result.body.data).body
    report = model.check(body, "full")
    assert report.ok
    assert not report.unchecked
    regions = reconcile_plate_regions(
        model, body, model.write_body_json(body), model.world_trim_images(body)
    )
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
