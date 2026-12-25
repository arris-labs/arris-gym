"""Check plate agreement and differences through the comparison worker."""

from __future__ import annotations

import math
from collections.abc import Iterator
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from arris_gym import Status, run
from arris_gym.describe._compare import compare
from arris_gym.describe._records import BoundaryGrade
from arris_gym.sandbox._comparison import ComparisonFrame, IncompleteTrim
from arris_gym.sandbox._zygote import Zygote

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
_RECONSTRUCTION = _FIXTURES / "reconstruction"
_REGRESSIONS = _FIXTURES / "regression"
_PLATE = _RECONSTRUCTION / "plate-4001/program.py"
type _Triple = tuple[float, float, float]
type _PlateDimensions = tuple[_Triple, _Triple, _Triple, _Triple]
_QUARTER_MM = 0.25


def _build(program: str) -> bytes:
    result = run(program)
    assert result.status is Status.OK, result.message
    assert result.body is not None
    return result.body.data


@pytest.fixture(scope="module")
def worker() -> Iterator[Zygote]:
    """Reuse the comparison worker's parent process across control pairs."""
    with Zygote() as worker:
        yield worker


@pytest.fixture(scope="module")
def plate() -> bytes:
    """Build the authored plate with two through bores."""
    return _build(_PLATE.read_text())


def _expect_pair(
    worker: Zygote,
    first: bytes,
    second: bytes,
    grade: BoundaryGrade,
    *,
    first_incomplete: IncompleteTrim | None = None,
) -> None:
    assert compare(worker, first, second) == ComparisonFrame(
        grade=grade,
        candidate_failure=None,
        target_failure=None,
        candidate_incomplete_trim=first_incomplete,
    )
    assert compare(worker, second, first) == ComparisonFrame(
        grade=grade,
        candidate_failure=None,
        target_failure=None,
        target_incomplete_trim=first_incomplete,
    )


@pytest.mark.parametrize(
    ("slug", "grade"),
    [
        ("plate-4001", BoundaryGrade.MATCH),
        ("plate-split-bore", BoundaryGrade.MATCH),
        ("plate-4002", BoundaryGrade.DIFFERENT),
        ("cylinder", BoundaryGrade.DIFFERENT),
    ],
)
def test_plate_comparison_controls(
    worker: Zygote, plate: bytes, slug: str, grade: BoundaryGrade
) -> None:
    candidate = _build((_RECONSTRUCTION / slug / "program.py").read_text())
    if slug != "plate-4001":
        assert candidate != plate
    _expect_pair(worker, candidate, plate, grade)


def test_plate_matches_after_reordering_cuts(worker: Zygote, plate: bytes) -> None:
    reordered = _build(_PLATE.read_text().replace("cut(left, right)", "cut(right, left)"))
    assert reordered != plate
    _expect_pair(worker, reordered, plate, BoundaryGrade.MATCH)


def test_adjacent_world_bores_differ_with_the_same_rounded_cap_center(
    worker: Zygote, plate: bytes
) -> None:
    center = 4.001
    adjacent = math.nextafter(center, math.inf)
    # Both caps have their chart origin at x = -10. The forward encoding
    # from either world center gives the same stored chart coordinate.
    assert center - (-10.0) == adjacent - (-10.0)
    shifted = _build(_PLATE.read_text().replace("(4.001, 0, -2)", f"({adjacent!r}, 0, -2)"))
    assert shifted != plate
    _expect_pair(worker, shifted, plate, BoundaryGrade.DIFFERENT)


@pytest.mark.parametrize(("slug", "face"), [("plate-blind-bore", 6), ("plate-cavity", 4)])
def test_plate_witness_proves_difference_and_keeps_incomplete_trim(
    worker: Zygote, plate: bytes, slug: str, face: int
) -> None:
    candidate = _build((_RECONSTRUCTION / slug / "program.py").read_text())
    _expect_pair(
        worker,
        candidate,
        plate,
        BoundaryGrade.DIFFERENT,
        first_incomplete=IncompleteTrim(reason="boundary", entity=("Face", face)),
    )


def test_single_bore_reproducer_remains_undecided(worker: Zygote, plate: bytes) -> None:
    candidate = _build((_REGRESSIONS / "arris-bore-cap-trim-center/program.py").read_text())
    _expect_pair(worker, candidate, plate, BoundaryGrade.UNDECIDED)
    _expect_pair(worker, candidate, candidate, BoundaryGrade.UNDECIDED)


@pytest.mark.parametrize(
    ("slug", "reason", "entity"),
    [
        ("arris-cylinder-axial-subdivision-mixed-axes", "boundary", ("Face", 2)),
        ("arris-cylinder-split-bands-mixed-axes", "support", ("Edge", 5)),
    ],
)
def test_mixed_axis_trims_remain_undecided(
    worker: Zygote, slug: str, reason: str, entity: tuple[str, int]
) -> None:
    candidate = _build((_REGRESSIONS / slug / "program.py").read_text())
    cylinder = _build((_RECONSTRUCTION / "cylinder/program.py").read_text())
    _expect_pair(
        worker,
        candidate,
        cylinder,
        BoundaryGrade.UNDECIDED,
        first_incomplete=IncompleteTrim(reason=reason, entity=entity),
    )


@st.composite
def _dyadic_plate(draw: st.DrawFn) -> _PlateDimensions:
    # Work in quarter-mm steps. Keep at least 1 mm clearance even after a
    # single coordinate changes: the bores sit at least 6 mm apart along X.
    left, front, low = (draw(st.integers(-32, 32)) for _ in range(3))
    right = left + draw(st.integers(64, 88))
    back = front + draw(st.integers(36, 64))
    high = low + draw(st.integers(4, 20))
    first = (
        left + draw(st.integers(13, 20)),
        front + draw(st.integers(13, 23)),
        draw(st.integers(2, 8)),
    )
    second = (
        right - draw(st.integers(13, 20)),
        front + draw(st.integers(13, 23)),
        draw(st.integers(2, 8)),
    )

    def millimetres(steps: tuple[int, int, int]) -> _Triple:
        x, y, z = (value * _QUARTER_MM for value in steps)
        return x, y, z

    return (
        millimetres((left, front, low)),
        millimetres((right, back, high)),
        millimetres(first),
        millimetres(second),
    )


def _plate_program(dimensions: _PlateDimensions, *, reverse: bool = False) -> str:
    low, high, first, second = dimensions
    height = high[2] - low[2]
    bottom = low[2] - height
    first_x, first_y, first_radius = first
    second_x, second_y, second_radius = second
    tools = "second, first" if reverse else "first, second"
    return (
        "from arris.build import Solid\n"
        f"plate = Solid.box({low!r}, {high!r})\n"
        f"first = Solid.cylinder({(first_x, first_y, bottom)!r}, (0, 0, 1), "
        f"{first_radius!r}, {3 * height!r})\n"
        f"second = Solid.cylinder({(second_x, second_y, bottom)!r}, (0, 0, 1), "
        f"{second_radius!r}, {3 * height!r})\n"
        f"result = plate.cut({tools})\n"
    )


@settings(max_examples=10, deadline=None)
@given(dimensions=_dyadic_plate())
def test_dyadic_plates_match_reordered_cuts_and_detect_each_changed_coordinate(
    worker: Zygote, dimensions: _PlateDimensions
) -> None:
    original = _build(_plate_program(dimensions))
    reordered = _build(_plate_program(dimensions, reverse=True))
    _expect_pair(worker, original, reordered, BoundaryGrade.MATCH)

    for point, triple in enumerate(dimensions):
        for coordinate in range(len(triple)):
            changed = list(dimensions)
            x, y, z = (
                value + _QUARTER_MM if index == coordinate else value
                for index, value in enumerate(triple)
            )
            changed[point] = (x, y, z)
            low, high, first, second = changed
            different = _build(_plate_program((low, high, first, second)))
            _expect_pair(worker, original, different, BoundaryGrade.DIFFERENT)
