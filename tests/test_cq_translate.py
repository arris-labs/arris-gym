"""World-space translation through the body worker and pinned oracle (ADR-0037)."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import arris_gym as ag
import fixture_cases
from arris_gym.census import CorpusProgram, reach
from arris_gym.fidelity import FidelityOutcome, OracleReport, OracleStatus, compare

_ROOT = fixture_cases.ROOT / "translate"
_CQ = "import cadquery as cq\n"
_BOX = 'cq.Workplane("YZ", origin=(1, 2, 3)).box(4, 6, 2)'
_DISPLACEMENT = (7, -5, 3)
_PLANES = {"XY": (0, 1, 2), "YZ": (2, 0, 1), "XZ": (0, 2, 1), "ZX": (1, 2, 0)}
_COORDINATES = st.tuples(*(st.integers(-12, 12) for _ in range(3)))


@pytest.mark.parametrize("case", fixture_cases.load("translate"), ids=lambda case: case.slug)
def test_translation_controls(case: fixture_cases.Case) -> None:
    result = fixture_cases.run(case)
    oracle = OracleReport.model_validate_json((_ROOT / case.slug / "oracle.json").read_text())
    assert result.program_sha256 == oracle.program_sha256
    assert fixture_cases.check(result, case.expected) == []
    if case.expected["status"] == "ok":
        assert result.measures is not None
        assert result.measures.solids == result.measures.shells
        assert compare(result, oracle).outcome is FidelityOutcome.AGREE
    elif case.expected["status"] == "unsupported_api":
        assert result.body is None
        assert oracle.status is OracleStatus.OK
        measures = oracle.measures
        assert measures is not None
        assert measures.faces == 6
        assert measures.solids == 1
        actual = (
            measures.volume,
            measures.area,
            *measures.centroid,
            *measures.bounds[0],
            *measures.bounds[1],
        )
        expected = (48, 88, 8, -3, 3, 7, -5, 0, 9, -1, 6)
        assert all(fixture_cases.close(a, e) for a, e in zip(actual, expected, strict=True))
    else:
        assert oracle.status is OracleStatus.RUNTIME
        assert oracle.message == (
            "OCP.OCP.Standard.Standard_Failure: There are no suitable edges for chamfer or fillet"
        )


@pytest.mark.parametrize("plane", _PLANES)
@settings(max_examples=12, deadline=None)
@given(
    sizes=st.tuples(*(st.integers(1, 8) for _ in range(3))),
    origin=_COORDINATES,
    steps=_COORDINATES,
)
def test_a_box_moves_by_world_displacement_on_each_named_plane(
    plane: str,
    sizes: tuple[int, int, int],
    origin: tuple[int, int, int],
    steps: tuple[int, int, int],
) -> None:
    # Quarters include fractional and negative displacements with exact inputs.
    displacement = tuple(value / 4 for value in steps)
    source = _CQ + f"result = cq.Workplane({plane!r}, origin={origin!r}).box{sizes!r}"
    programs = [f"{source}.translate({vec!r})\n" for vec in (displacement, list(displacement))]
    results = ag.run_many(programs, dialect="cq")
    centroid = [a + b for a, b in zip(origin, displacement, strict=True)]
    a, b, c = sizes
    half_extents = [sizes[axis] / 2 for axis in _PLANES[plane]]
    expected: dict[str, object] = {
        "dialect": "cq",
        "status": "ok",
        "violations": [],
        "measures": {
            "volume": a * b * c,
            "area": 2 * (a * b + a * c + b * c),
            "centroid": centroid,
            "bounds": [
                [at - extent for at, extent in zip(centroid, half_extents, strict=True)],
                [at + extent for at, extent in zip(centroid, half_extents, strict=True)],
            ],
            "faces": 6,
            "face_kinds": [["plane", 6]],
            "shells": 1,
            "genus": 0,
        },
    }
    for result in results:
        assert fixture_cases.check(result, expected) == [], result.message
        assert result.measures is not None
        assert result.measures.solids == 1
    as_tuple, as_list = results
    assert as_tuple.body is not None
    assert as_list.body is not None
    assert as_tuple.body.sha256 == as_list.body.sha256


def test_rounded_draft_retains_its_cap_rim_for_edge_selection() -> None:
    program = (_ROOT / "draft-rim.py").read_text()
    displacement = (5, -3, 4)
    original_program = program.replace(f".translate({displacement})", "")
    assert original_program != program
    original, moved = ag.run_many([original_program, program], dialect="cq")
    oracle = OracleReport.model_validate_json((_ROOT / "draft-rim.oracle.json").read_text())
    assert moved.program_sha256 == oracle.program_sha256
    assert moved.status is original.status is ag.Status.OK, moved.message
    assert compare(moved, oracle).outcome is FidelityOutcome.AGREE
    before, after = original.measures, moved.measures
    assert before is not None
    assert after is not None
    assert before.faces == after.faces
    assert before.face_kinds == after.face_kinds
    assert before.solids == after.solids == 1
    assert before.genus == after.genus == 0
    assert fixture_cases.close(before.volume, after.volume)
    assert fixture_cases.close(before.area, after.area)
    positions = [(before.centroid, after.centroid), *zip(before.bounds, after.bounds, strict=True)]
    for at, moved_at in positions:
        assert all(
            fixture_cases.close(y, x + step)
            for x, y, step in zip(at, moved_at, displacement, strict=True)
        )


@pytest.mark.parametrize(
    ("args", "form", "admitted"),
    [
        ("(7, -5, 3)", "Workplane.translate(tuple)", True),
        ("[7, -5, 3]", "Workplane.translate(list)", True),
        ("vec=(7, -5, 3)", "Workplane.translate(vec=tuple)", False),
        ("vec=[7, -5, 3]", "Workplane.translate(vec=list)", False),
        ("7, -5, 3", "Workplane.translate(num, num, num)", False),
        ("", "Workplane.translate()", False),
    ],
)
def test_census_and_worker_agree_on_the_positional_displacement_forms(
    args: str, form: str, admitted: bool
) -> None:
    program = _CQ + f"result = {_BOX}.translate({args})\n"
    item = CorpusProgram(stem="translation", family="constructed", text=program)
    declarations = ag.cq.subset()
    assert declarations.admits(form) is admitted
    assert reach([item], declarations).in_subset == int(admitted)
    assert reach([item], fixture_cases.c1_subset()).in_subset == 0
    result = ag.run(program, dialect="cq")
    if admitted:
        assert result.status is ag.Status.OK, result.message
    else:
        assert result.status is ag.Status.UNSUPPORTED_API
        assert result.message == form


def test_census_matches_a_dynamic_argument_before_the_worker_knows_its_kind() -> None:
    program = _CQ + f"result = {_BOX}.translate(cq.Vector(7, -5, 3))\n"
    item = CorpusProgram(stem="translation", family="constructed", text=program)
    assert reach([item], ag.cq.subset()).in_subset == 1
    result = ag.run(program, dialect="cq")
    assert result.status is ag.Status.UNSUPPORTED_API
    assert result.message == "Workplane.translate(call)"


@pytest.mark.parametrize(
    ("vec", "description"),
    [
        ("()", "tuple with 0 numbers"),
        ("(1, 2)", "tuple with 2 numbers"),
        ("(1, 2, 3, 4)", "tuple with 4 numbers"),
        ("(1, 2, True)", "tuple with tuple of non-numbers"),
        ('(1, 2, "3")', "tuple with tuple of non-numbers"),
        ("[]", "list with 0 numbers"),
        ("[1, 2, 3, 4]", "list with 4 numbers"),
        ("[1, 2, True]", "list with list of non-numbers"),
        ('[1, 2, "3"]', "list with list of non-numbers"),
    ],
)
def test_malformed_displacements_are_refused_by_the_worker(vec: str, description: str) -> None:
    program = _CQ + f"result = {_BOX}.translate({vec})\n"
    item = CorpusProgram(stem="translation", family="constructed", text=program)
    assert reach([item], ag.cq.subset()).in_subset == 1
    result = ag.run(program, dialect="cq")
    assert result.status is ag.Status.UNSUPPORTED_API
    assert result.message == f"Workplane.translate({description})"
    assert result.body is None


@pytest.mark.parametrize(
    "stack",
    [
        'cq.Workplane("XY")',
        f"{_BOX}.workplane()",
        f"{_BOX}.moveTo(1, 2)",
        f"{_BOX}.workplane().circle(0.5)",
        f"{_BOX}.moveTo(1, 2).lineTo(2, 3)",
        f'{_BOX}.faces(">Z")',
        f'{_BOX}.edges(">Z")',
    ],
)
@pytest.mark.parametrize("vec", [_DISPLACEMENT, list(_DISPLACEMENT)])
def test_translation_requires_a_solid_on_the_current_stack(
    stack: str, vec: tuple[int, int, int] | list[int]
) -> None:
    result = ag.run(_CQ + f"result = {stack}.translate({vec!r})\n", dialect="cq")
    assert result.status is ag.Status.UNSUPPORTED_API
    assert result.message == "Workplane.translate on a stack without a solid"
    assert result.body is None


@pytest.mark.parametrize("value", ["nan", "inf", "-inf"])
@pytest.mark.parametrize("brackets", [("(", ")"), ("[", "]")])
def test_nonfinite_displacement_keeps_the_kernels_typed_refusal(
    value: str, brackets: tuple[str, str]
) -> None:
    opening, closing = brackets
    vec = f"{opening}0, float({value!r}), 0{closing}"
    result = ag.run(_CQ + f"result = {_BOX}.translate({vec})\n", dialect="cq")
    assert result.status is ag.Status.ARRIS_REFUSAL
    assert result.refusal is not None
    assert result.refusal.kind == "OpDegenerateError"
    assert (
        result.message == result.refusal.message == "degenerate result: translation is not finite"
    )
    assert result.refusal.entities == ()
    assert result.body is None


@pytest.mark.parametrize("vec", [_DISPLACEMENT, list(_DISPLACEMENT)])
def test_the_moved_workplane_keeps_the_caller_as_parent(
    vec: tuple[int, int, int] | list[int],
) -> None:
    source = ag.cq.Workplane("YZ", origin=(1, 2, 3)).box(4, 6, 2)
    moved = source.translate(vec)
    assert moved._parent is source


def test_the_last_shown_translated_solid_is_the_workers_result() -> None:
    program = (
        _CQ + f"source = {_BOX}\n"
        f"moved = source.translate({_DISPLACEMENT})\n"
        "show_object(source)\nshow_object(moved)\nresult = source\nr = source\n"
    )
    result = ag.run(program, dialect="cq")
    assert result.status is ag.Status.OK, result.message
    assert result.measures is not None
    assert result.measures.centroid == pytest.approx((8, -3, 6))
