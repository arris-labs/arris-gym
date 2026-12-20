"""Grade authored cylinder controls through isolated execution and comparison."""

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


def _body(slug: str) -> bytes:
    result = run((_FIXTURES / slug / "program.py").read_text())
    assert result.status is Status.OK, result.message
    assert result.body is not None
    return result.body.data


@pytest.fixture(scope="module")
def cylinder() -> bytes:
    """The original radius 2 mm cylinder with caps at 0 and 3 mm."""
    return _body("cylinder")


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
        ("cylinder-split", BoundaryGrade.MATCH),
        ("cylinder-shifted", BoundaryGrade.DIFFERENT),
        ("cylinder-shorter", BoundaryGrade.DIFFERENT),
        ("cylinder-next-radius", BoundaryGrade.DIFFERENT),
        ("cylinder-extra-material", BoundaryGrade.DIFFERENT),
        ("tied-caps", BoundaryGrade.UNDECIDED),
    ],
)
def test_cylinder_controls(
    zygote: Zygote, cylinder: bytes, slug: str, grade: BoundaryGrade
) -> None:
    candidate = _body(slug)
    assert candidate != cylinder
    expected = ComparisonFrame(grade=grade, candidate_failure=None, target_failure=None)
    assert compare(zygote, candidate, cylinder) == expected
    assert compare(zygote, cylinder, candidate) == expected
