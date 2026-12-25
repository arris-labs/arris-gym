"""Challenge the shell proof with altered world trim images and supports."""

from __future__ import annotations

import math
from pathlib import Path
from unittest.mock import Mock

import arris
import pytest

from arris_gym import run
from arris_gym.describe._cylinder import CylinderBoundary, prove_cylinder_shell
from arris_gym.describe._native import reconcile_cylinder_regions
from arris_gym.sandbox.outcome import Status

_PROGRAM = (
    Path(__file__).resolve().parents[1] / "fixtures/reconstruction/cylinder-split-bands/program.py"
)


@pytest.fixture(scope="module")
def split_shell() -> tuple[arris.TrimRegion, ...]:
    """Provide one reconciled shell with four wall patches and two disk caps."""
    result = run(_PROGRAM.read_text())
    assert result.status is Status.OK, result.message
    assert result.body is not None
    model = arris.Model()
    body = model.read_body(result.body.data).body
    report = model.check(body, "full")
    assert report.ok
    assert not report.unchecked
    shells = reconcile_cylinder_regions(
        model, body, model.write_body_json(body), model.world_trim_images(body)
    )
    assert shells is not None
    (shell,) = shells
    assert prove_cylinder_shell(shell) == CylinderBoundary((0, 0), 2, 0, 3)
    return shell


def _replace[T](record: T, spec: type[T], fields: str, **changes: object) -> T:
    values = {name: getattr(record, name) for name in fields.split()}
    return Mock(spec=spec, **(values | changes))


def _region(
    region: arris.TrimRegion,
    kind: arris.TrimDisc | arris.TrimWall,
    uses: tuple[arris.TrimUse, ...],
) -> arris.TrimRegion:
    loop = _replace(region.loops[0], arris.TrimLoop, "role", uses=uses)
    return _replace(region, arris.TrimRegion, "shell face", kind=kind, loops=(loop,))


def _use(use: arris.TrimUse, image: arris.TrimArc | arris.TrimLine) -> arris.TrimUse:
    return _replace(use, arris.TrimUse, "position edge opposite", image=image)


def _arc(arc: arris.TrimArc, **changes: object) -> arris.TrimArc:
    return _replace(arc, arris.TrimArc, "center radius start end sweep", **changes)


def _wall(wall: arris.TrimWall, **changes: object) -> arris.TrimWall:
    return _replace(wall, arris.TrimWall, "axis radius low high start sweep side", **changes)


def _upper_patch(shell: tuple[arris.TrimRegion, ...]) -> int:
    return next(
        i
        for i, region in enumerate(shell)
        if isinstance(kind := region.kind, arris.TrimWall)
        and (kind.low, kind.start) == (1, (0, -1))
    )


@pytest.mark.parametrize("direction", [math.inf, -math.inf], ids=["gap", "overlap"])
def test_refuse_one_step_errors_on_one_half_of_an_axial_join(
    split_shell: tuple[arris.TrimRegion, ...], direction: float
) -> None:
    index = _upper_patch(split_shell)
    region = split_shell[index]
    wall = region.kind
    assert isinstance(wall, arris.TrimWall)
    new_low = math.nextafter(wall.low, direction)
    uses = []
    for use in region.loops[0].uses:
        image = use.image
        if isinstance(image, arris.TrimLine):
            image = _replace(
                image,
                arris.TrimLine,
                "start end",
                start=(*image.start[:2], new_low if image.start[2] == wall.low else image.start[2]),
                end=(*image.end[:2], new_low if image.end[2] == wall.low else image.end[2]),
            )
        elif image.center[2] == wall.low:
            image = _arc(image, center=(*image.center[:2], new_low))
        uses.append(_use(use, image))
    # Keep this patch's loop intact and move its lower rim by a single
    # representable step. The other angular half and the rest of the wall stay tiled.
    changed = _region(region, _wall(wall, low=new_low), tuple(uses))
    assert prove_cylinder_shell((*split_shell[:index], changed, *split_shell[index + 1 :])) is None


@pytest.mark.parametrize("fault", ["inward", "extra-winding", "wrong-incident-rim"])
def test_refuse_wrong_side_or_loop_on_one_wall_patch(
    split_shell: tuple[arris.TrimRegion, ...], fault: str
) -> None:
    index = _upper_patch(split_shell)
    region = split_shell[index]
    wall = region.kind
    assert isinstance(wall, arris.TrimWall)
    uses = region.loops[0].uses
    if fault == "inward":
        wall = _wall(wall, side="inward")
    elif fault == "extra-winding":
        wall = _wall(wall, sweep=4)
    else:
        # The complementary arc on the same rim has the same directed endpoints.
        use_index, use, arc = next(
            (i, use, image)
            for i, use in enumerate(uses)
            if isinstance(image := use.image, arris.TrimArc) and image.center[2] == wall.low
        )
        uses = (
            *uses[:use_index],
            _use(use, _arc(arc, sweep=-arc.sweep)),
            *uses[use_index + 1 :],
        )
    changed = _region(region, wall, uses)
    assert prove_cylinder_shell((*split_shell[:index], changed, *split_shell[index + 1 :])) is None


@pytest.mark.parametrize("fault", ["wrong-normal", "extra-winding", "open-rim"])
def test_refuse_caps_without_one_closed_outward_disk(
    split_shell: tuple[arris.TrimRegion, ...], fault: str
) -> None:
    index = next(
        i
        for i, region in enumerate(split_shell)
        if isinstance(kind := region.kind, arris.TrimDisc) and kind.center[2] == 0
    )
    region = split_shell[index]
    disk = region.kind
    assert isinstance(disk, arris.TrimDisc)
    first, second = uses = region.loops[0].uses
    if fault == "wrong-normal":
        disk = _replace(disk, arris.TrimDisc, "center radius", normal_z=1)
    elif fault == "extra-winding":
        uses = (*uses, *uses)
    else:
        # Each arc is still a clockwise semicircle, but the second repeats the first.
        arc = first.image
        assert isinstance(arc, arris.TrimArc)
        uses = (first, _use(second, arc))
    changed = _region(region, disk, uses)
    assert prove_cylinder_shell((*split_shell[:index], changed, *split_shell[index + 1 :])) is None
