"""Exercise deferred cylinder proofs through isolated execution and comparison."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from arris_gym import Status, run
from arris_gym.describe._compare import compare
from arris_gym.describe._records import BoundaryGrade
from arris_gym.sandbox._comparison import ComparisonFrame
from arris_gym.sandbox._zygote import Zygote

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "reconstruction"
_REGRESSIONS = _FIXTURES.parent / "regression"


def _body(program: Path) -> bytes:
    result = run(program.read_text())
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


@pytest.mark.parametrize(
    ("slug", "grade"),
    [
        ("cylinder-turned-seam", BoundaryGrade.MATCH),
        ("cylinder-reversed-axis", BoundaryGrade.MATCH),
        ("cylinder-shifted", BoundaryGrade.DIFFERENT),
        ("cylinder-shorter", BoundaryGrade.DIFFERENT),
        ("cylinder-next-radius", BoundaryGrade.DIFFERENT),
        ("cylinder-extra-material", BoundaryGrade.DIFFERENT),
    ],
)
@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="arris 0.14.0 has no exact periodic trim proof"
)
def test_cylinder_admission_controls(
    zygote: Zygote, cylinder: bytes, slug: str, grade: BoundaryGrade
) -> None:
    candidate = _body(_FIXTURES / slug / "program.py")
    assert candidate != cylinder
    expected = ComparisonFrame(grade=grade, candidate_failure=None, target_failure=None)
    grades = compare(zygote, candidate, cylinder), compare(zygote, cylinder, candidate)
    assert grades == (expected, expected)


@pytest.mark.parametrize(
    "program",
    [
        _FIXTURES / "cylinder/program.py",
        _REGRESSIONS / "arris-cylinder-angular-trim/program.py",
        _REGRESSIONS / "arris-cylinder-axial-subdivision/program.py",
        _FIXTURES / "tied-caps/program.py",
    ],
    ids=["full-turn", "angular-subdivision", "axial-subdivision", "tied-caps"],
)
def test_unproved_cylinder_boundaries_receive_undecided(
    zygote: Zygote, cylinder: bytes, program: Path
) -> None:
    candidate = _body(program)
    expected = ComparisonFrame(
        grade=BoundaryGrade.UNDECIDED, candidate_failure=None, target_failure=None
    )
    assert compare(zygote, candidate, cylinder) == expected
    assert compare(zygote, cylinder, candidate) == expected


@pytest.mark.parametrize(
    "slug", ["arris-cylinder-angular-trim", "arris-cylinder-axial-subdivision"]
)
@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="exact subdivided cylinder boundary remains unproved"
)
def test_subdivision_preserves_exact_cylinder_boundary(
    zygote: Zygote, cylinder: bytes, slug: str
) -> None:
    candidate = _body(_REGRESSIONS / slug / "program.py")
    expected = ComparisonFrame(
        grade=BoundaryGrade.MATCH, candidate_failure=None, target_failure=None
    )
    grades = compare(zygote, candidate, cylinder), compare(zygote, cylinder, candidate)
    assert grades == (expected, expected)
