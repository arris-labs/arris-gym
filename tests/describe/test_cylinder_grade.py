"""Exercise cylinder proofs and undecided controls through isolated comparison."""

from __future__ import annotations

import math
from collections.abc import Iterator
from fractions import Fraction
from pathlib import Path

import arris
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from arris_gym import Status, run
from arris_gym.describe._compare import compare
from arris_gym.describe._cylinder import CylinderBoundary, _separated_collection
from arris_gym.describe._records import BoundaryGrade
from arris_gym.sandbox._comparison import ComparisonFrame, IncompleteTrim
from arris_gym.sandbox._zygote import Zygote

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "reconstruction"
_REGRESSIONS = _FIXTURES.parent / "regression"


def _body(program: Path) -> bytes:
    return _build(program.read_text())


def _build(program: str) -> bytes:
    result = run(program)
    assert result.status is Status.OK, result.message
    assert result.body is not None
    return result.body.data


@pytest.fixture(scope="module")
def cylinder() -> bytes:
    """The original radius 2 mm cylinder with caps at 0 and 3 mm."""
    return _body(_FIXTURES / "cylinder/program.py")


@pytest.fixture(scope="module")
def zygote() -> Iterator[Zygote]:
    """Reuse the comparison worker's parent process across control pairs."""
    with Zygote() as worker:
        yield worker


def _expect_pair(worker: Zygote, first: bytes, second: bytes, grade: BoundaryGrade) -> None:
    expected = ComparisonFrame(grade=grade, candidate_failure=None, target_failure=None)
    assert compare(worker, first, second) == expected
    assert compare(worker, second, first) == expected


@pytest.mark.parametrize(
    ("program", "grade"),
    [
        *(
            pytest.param(_FIXTURES / slug / "program.py", BoundaryGrade.MATCH, id=slug)
            for slug in (
                "cylinder",
                "cylinder-turned-seam",
                "cylinder-reversed-axis",
                "cylinder-split",
                "cylinder-split-bands",
            )
        ),
        *(
            pytest.param(_REGRESSIONS / slug / "program.py", BoundaryGrade.MATCH, id=slug)
            for slug in ("arris-cylinder-angular-trim", "arris-cylinder-axial-subdivision")
        ),
        *(
            pytest.param(_FIXTURES / slug / "program.py", BoundaryGrade.DIFFERENT, id=slug)
            for slug in (
                "cylinder-shifted",
                "cylinder-shorter",
                "cylinder-next-radius",
                "cylinder-extra-material",
            )
        ),
        *(
            pytest.param(_FIXTURES / slug / "program.py", BoundaryGrade.UNDECIDED, id=slug)
            for slug in ("plate-4001", "plate-4002", "plate-split-bore")
        ),
    ],
)
def test_cylinder_admission_controls(
    zygote: Zygote, cylinder: bytes, program: Path, grade: BoundaryGrade
) -> None:
    candidate = _body(program)
    if program.parent.name != "cylinder":
        assert candidate != cylinder
    _expect_pair(zygote, candidate, cylinder, grade)


@pytest.fixture(
    scope="module",
    params=[
        pytest.param(
            ("arris-cylinder-axial-subdivision-mixed-axes", "boundary", ("Face", 2)),
            id="native",
        ),
        pytest.param(
            ("arris-cylinder-split-bands-mixed-axes", "support", ("Edge", 5)),
            id="extruded",
        ),
    ],
)
def mixed_axes_cylinder(request: pytest.FixtureRequest) -> tuple[bytes, IncompleteTrim]:
    """Build a cylinder whose wall charts have opposite axes in adjacent bands."""
    slug, reason, entity = request.param
    return _body(_REGRESSIONS / slug / "program.py"), IncompleteTrim(reason=reason, entity=entity)


@pytest.mark.parametrize("as_candidate", [True, False], ids=["candidate", "target"])
@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="arris 0.15.0 leaves cylinder trims between opposite wall chart axes uncertified",
)
def test_mixed_axes_cylinder_matches_unpartitioned_boundary(
    zygote: Zygote,
    cylinder: bytes,
    mixed_axes_cylinder: tuple[bytes, IncompleteTrim],
    as_candidate: bool,
) -> None:
    mixed_axes, _ = mixed_axes_cylinder
    candidate, target = (mixed_axes, cylinder) if as_candidate else (cylinder, mixed_axes)
    reply = compare(zygote, candidate, target)
    assert isinstance(reply, ComparisonFrame)
    assert reply.grade is BoundaryGrade.MATCH


def test_mixed_axes_cylinder_reports_incomplete_trim(
    zygote: Zygote, cylinder: bytes, mixed_axes_cylinder: tuple[bytes, IncompleteTrim]
) -> None:
    mixed_axes, diagnostic = mixed_axes_cylinder
    assert mixed_axes != cylinder
    model = arris.Model()
    body = model.read_body(mixed_axes).body
    report = model.check(body, "full")
    assert report.ok
    assert not report.unchecked
    assert compare(zygote, mixed_axes, cylinder) == ComparisonFrame(
        grade=BoundaryGrade.UNDECIDED,
        candidate_failure=None,
        target_failure=None,
        candidate_incomplete_trim=diagnostic,
    )
    assert compare(zygote, cylinder, mixed_axes) == ComparisonFrame(
        grade=BoundaryGrade.UNDECIDED,
        candidate_failure=None,
        target_failure=None,
        target_incomplete_trim=diagnostic,
    )


@pytest.mark.parametrize("extra_origin", [(3, 4, 0), (0, 0, 4)])
def test_reordered_strictly_separated_components(
    zygote: Zygote, extra_origin: tuple[int, int, int]
) -> None:
    program = f"""from arris.build import Solid
first = Solid.cylinder((0, 0, 0), (0, 0, 1), 2, 3)
second = Solid.cylinder({extra_origin!r}, (0, 0, 1), 2, 3)
"""
    forward = _build(program + "result = first.fuse(second)")
    backward = _build(program + "result = second.fuse(first)")
    assert forward != backward
    _expect_pair(zygote, forward, backward, BoundaryGrade.MATCH)


@pytest.mark.parametrize(
    "other",
    [
        pytest.param(CylinderBoundary((3, 4), 3, 0, 3), id="side-touch"),
        pytest.param(CylinderBoundary((0, 0), 2, 3, 6), id="cap-touch"),
        pytest.param(CylinderBoundary((0, 0), 1, 1, 2), id="nested"),
        pytest.param(CylinderBoundary((2, 0), 2, 1, 4), id="overlap"),
    ],
)
def test_collection_refuses_nonseparated_shells(other: CylinderBoundary) -> None:
    # A Boolean union can change topology at contact. Challenge the collection
    # rule with exact boundaries of individual shells before any union.
    original = CylinderBoundary((0, 0), 2, 0, 3)
    separate = CylinderBoundary((-8, 0), 1, 0, 3)
    assert _separated_collection([separate, original, other]) is None
    assert _separated_collection([other, original, separate]) is None


def test_collection_requires_components_and_preserves_a_dyadic_gap() -> None:
    assert _separated_collection([]) is None
    original = CylinderBoundary((0, 0), 1, 0, 3)
    right = CylinderBoundary((3, 0), math.nextafter(2.0, 0.0), 0, 3)
    # Binary64 addition rounds the exact sum of the radii up to 3.
    assert original.radius + right.radius == 3
    assert _separated_collection([right, original]) == (original, right)


def _cylinder_program(
    x: float, y: float, radius: float, low: float, high: float, *, reverse: bool = False
) -> str:
    origin = (x, y, high if reverse else low)
    axis_z = -1 if reverse else 1
    return (
        "from arris.build import Solid\n"
        f"result = Solid.cylinder({origin!r}, (0, 0, {axis_z}), {radius!r}, {high - low!r})"
    )


def test_combined_splits_with_reversed_wall_charts(zygote: Zygote, cylinder: bytes) -> None:
    reversed_bands = _build(
        """from arris import Loop, Segment
from arris.build import Sketch, Workplane
outline = Loop.path((2, 0), [Segment.arc((-2, 0), (0, 2)), Segment.arc((2, 0), (0, -2))])
lower = Sketch(Workplane.of((0, 0, 1), (0, 0, -1), (0, 1, 0)), outline).extrude(1)
upper = Sketch(Workplane.of((0, 0, 3), (0, 0, -1), (0, 1, 0)), outline).extrude(2)
result = lower.fuse(upper)
"""
    )
    model = arris.Model()
    body = model.read_body(reversed_bands).body
    evidence = model.world_trim_images(body)
    assert evidence.complete
    assert sorted(
        (wall.low, wall.high, wall.start, wall.sweep)
        for region in evidence.regions
        if isinstance(wall := region.kind, arris.TrimWall)
    ) == [(0, 1, (0, -1), -1), (0, 1, (0, 1), -1), (1, 3, (0, -1), -1), (1, 3, (0, 1), -1)]
    _expect_pair(zygote, reversed_bands, cylinder, BoundaryGrade.MATCH)


def test_signed_zero_coordinates_compare_equal(zygote: Zygote, cylinder: bytes) -> None:
    signed_zero = _build(_cylinder_program(-0.0, -0.0, 2, -0.0, 3))
    assert signed_zero != cylinder
    _expect_pair(zygote, signed_zero, cylinder, BoundaryGrade.MATCH)


@pytest.mark.parametrize("operation", ["radial-endpoint", "axial-span"])
def test_rounding_a_spatial_sum_leaves_grade_undecided(
    zygote: Zygote, cylinder: bytes, operation: str
) -> None:
    if operation == "radial-endpoint":
        radius = math.nextafter(2.0, math.inf)
        assert Fraction(2 + radius) != Fraction(2) + Fraction(radius)
        program = _cylinder_program(2, 0, radius, 0, 3)
    else:
        assert Fraction(1.1 - 0.1) != Fraction(1.1) - Fraction(0.1)
        program = _cylinder_program(0, 0, 2, 0.1, 1.1)
    rounded = _build(program)
    model = arris.Model()
    body = model.read_body(rounded).body
    report = model.check(body, "full")
    assert report.ok
    assert not report.unchecked
    evidence = model.world_trim_images(body)
    assert not evidence.complete
    assert evidence.reason == "arithmetic"
    entity = evidence.entity
    assert entity is not None
    diagnostic = IncompleteTrim(reason="arithmetic", entity=(type(entity).__name__, entity.index))
    for candidate, target, side in (
        (rounded, cylinder, "candidate"),
        (cylinder, rounded, "target"),
    ):
        reply = compare(zygote, candidate, target)
        assert isinstance(reply, ComparisonFrame)
        assert reply.grade is BoundaryGrade.UNDECIDED
        assert getattr(reply, f"{side}_incomplete_trim") == diagnostic


@pytest.mark.parametrize("changed", range(5), ids=["x", "y", "radius", "low", "high"])
@settings(max_examples=12, deadline=None)
@given(
    x=st.integers(-16, 16),
    y=st.integers(-16, 16),
    radius=st.integers(2, 16),
    low=st.integers(-16, 16),
    height=st.integers(2, 16),
)
def test_dyadic_cylinder_builds_and_single_coordinate_changes(
    zygote: Zygote, changed: int, x: int, y: int, radius: int, low: int, height: int
) -> None:
    dimensions = [x / 4, y / 4, radius / 4, low / 4, (low + height) / 4]
    original = _build(_cylinder_program(*dimensions))
    reversed_axis = _build(_cylinder_program(*dimensions, reverse=True))
    _expect_pair(zygote, original, reversed_axis, BoundaryGrade.MATCH)
    # Exact quarter-mm inputs keep all cap heights and cardinal endpoints representable.
    dimensions[changed] += 0.25
    different = _build(_cylinder_program(*dimensions))
    _expect_pair(zygote, original, different, BoundaryGrade.DIFFERENT)


def test_tied_caps_stay_undecided_with_the_incomplete_face(zygote: Zygote, cylinder: bytes) -> None:
    tied_caps = _body(_FIXTURES / "tied-caps/program.py")
    diagnostic = IncompleteTrim(reason="boundary", entity=("Face", 0))
    assert compare(zygote, tied_caps, cylinder) == ComparisonFrame(
        grade=BoundaryGrade.UNDECIDED,
        candidate_failure=None,
        target_failure=None,
        candidate_incomplete_trim=diagnostic,
    )
    assert compare(zygote, cylinder, tied_caps) == ComparisonFrame(
        grade=BoundaryGrade.UNDECIDED,
        candidate_failure=None,
        target_failure=None,
        target_incomplete_trim=diagnostic,
    )
    complete = compare(zygote, cylinder, cylinder)
    assert isinstance(complete, ComparisonFrame)
    assert not {
        "candidate_incomplete_trim",
        "target_incomplete_trim",
        "candidate_trim_refusal",
        "target_trim_refusal",
    }.intersection(complete.model_dump())
