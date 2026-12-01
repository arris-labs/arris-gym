"""ADR-0040's solid-stack cleanup and unified selection controls."""

from __future__ import annotations

import json

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import fixture_cases
from arris_gym import ExecResult, Status, cq, run
from arris_gym.census import CorpusProgram, reach
from arris_gym.fidelity import (
    DisagreementClass,
    DocAnchor,
    FidelityOutcome,
    OracleReport,
    Verdict,
    compare,
)

ROOT = fixture_cases.ROOT / "workplane-clean"
ORACLE = {
    row["path"]: OracleReport.model_validate(row["report"])
    for row in map(json.loads, (ROOT / "oracle.jsonl").read_text().splitlines())
}
PREFIX = "import cadquery as cq\n"
STOCK = 'cq.Workplane("XY").box(2, 4, 6)'
ADR = "docs/adr/0040-cq-workplane-clean-unifies-selection-on-the-current-solid.md"
FRAGMENTS = Verdict(
    disagreement=DisagreementClass.BY_DESIGN,
    evidence=DocAnchor(anchor=f"{ADR}#selector-controls"),
)


def fixture(slug: str) -> ExecResult:
    path = f"{slug}.py"
    result = run((ROOT / path).read_text(encoding="utf-8"), dialect="cq")
    assert result.program_sha256 == ORACLE[path].program_sha256
    return result


def assert_same_body(before: ExecResult, after: ExecResult) -> None:
    assert before.status is Status.OK, before.message
    assert after.status is Status.OK, after.message
    assert before.body is not None
    assert after.body is not None
    assert before.body.sha256 == after.body.sha256
    assert before.measures == after.measures


@pytest.mark.parametrize(
    ("slug", "solids", "genus", "volume", "area", "centroid", "bounds"),
    [
        ("cut", 1, 1, 60, 110, (0, 0, 0), ((-2, -2, -2), (2, 2, 2))),
        ("compound", 2, 0, 2, 12, (1, 0, 0), ((-0.5, -0.5, -0.5), (2.5, 0.5, 0.5))),
    ],
)
def test_cleanup_preserves_body_and_agrees_with_oracle(
    slug: str,
    solids: int,
    genus: int,
    volume: float,
    area: float,
    centroid: tuple[float, ...],
    bounds: tuple[tuple[float, ...], tuple[float, ...]],
) -> None:
    before, after = fixture(slug), fixture(f"{slug}-clean")
    assert_same_body(before, after)
    assert after.measures is not None
    measures = after.measures
    assert (measures.solids, measures.genus) == (solids, genus)
    for got, want in zip(
        (
            measures.volume,
            measures.area,
            *measures.centroid,
            *measures.bounds[0],
            *measures.bounds[1],
        ),
        (volume, area, *centroid, *bounds[0], *bounds[1]),
        strict=True,
    ):
        assert fixture_cases.close(got, want), (got, want)
    assert compare(before, ORACLE[f"{slug}.py"]).outcome is FidelityOutcome.AGREE
    assert compare(after, ORACLE[f"{slug}-clean.py"]).outcome is FidelityOutcome.AGREE


def test_split_face_cleanup_keeps_the_body_and_selects_only_boundary_edges() -> None:
    before, after = fixture("split-base"), fixture("split-clean")
    assert_same_body(before, after)
    assert after.measures is not None
    oracle = ORACLE["split-clean.py"]
    assert oracle.measures is not None
    assert after.measures.faces == 5
    assert oracle.measures.faces == 4
    assert compare(before, ORACLE["split-base.py"]).outcome is FidelityOutcome.AGREE
    assert compare(after, oracle).outcome is FidelityOutcome.AGREE

    blended = fixture("split-parallel")
    assert blended.status is Status.OK, blended.message
    assert compare(blended, ORACLE["split-parallel.py"]).outcome is FidelityOutcome.AGREE
    program = (ROOT / "split-parallel.py").read_text(encoding="utf-8")
    derived = run(program.replace(".clean()", ".clean().hole(0)"), dialect="cq")
    assert_same_body(blended, derived)


@pytest.mark.parametrize(
    ("slug", "call"),
    [("split-fragment", "Workplane.edges('>X')"), ("split-fragment-blend", "Workplane.chamfer")],
)
def test_cleanup_refuses_selections_that_need_a_joined_edge(slug: str, call: str) -> None:
    result = fixture(slug)
    assert result.status is Status.UNSUPPORTED_API
    assert result.message == f"{call} on a split unified face boundary"
    row = compare(result, ORACLE[f"{slug}.py"], verdict=FRAGMENTS)
    assert row.disagreement is DisagreementClass.BY_DESIGN


def test_marker_is_scoped_to_the_cleaned_solid_and_branch() -> None:
    plain = fixture("split-plain-parallel")
    program = (ROOT / "split-plain-parallel.py").read_text(encoding="utf-8")
    # Cleanup on a sibling or on the precursor to the cut leaves the cut
    # body on the raw-edge path.
    for candidate in (
        program.replace("result =", "base.clean()\nresult ="),
        program.replace(".cylinder(4, 5).cut(tool)", ".cylinder(4, 5).clean().cut(tool)"),
    ):
        got = run(candidate, dialect="cq")
        assert (got.status, got.message, got.body, got.refusal) == (
            plain.status,
            plain.message,
            plain.body,
            plain.refusal,
        )


def test_translation_retains_unified_edge_selection() -> None:
    program = (ROOT / "split-parallel.py").read_text(encoding="utf-8")
    moved = run(
        program.replace(".clean()", ".clean().translate((2, 3, 5))"),
        dialect="cq",
    )
    shifted = run(program + "result = result.translate((2, 3, 5))\n", dialect="cq")
    assert moved.status is Status.OK, moved.message
    assert shifted.status is Status.OK, shifted.message
    assert moved.measures is not None
    assert shifted.measures is not None
    actual, expected = moved.measures, shifted.measures
    assert actual.solids == expected.solids == 1
    assert actual.face_kinds == expected.face_kinds
    for got, want in zip(
        (actual.volume, actual.area, *actual.centroid, *actual.bounds[0], *actual.bounds[1]),
        (
            expected.volume,
            expected.area,
            *expected.centroid,
            *expected.bounds[0],
            *expected.bounds[1],
        ),
        strict=True,
    ):
        assert fixture_cases.close(got, want), (got, want)


def test_cleanup_derives_a_child_on_the_same_plane_with_pending_sections() -> None:
    program = (
        PREFIX
        + """\
stock = cq.Workplane("YZ", origin=(1, 2, 3)).box(6, 6, 4)
base = stock.transformed().circle(1).transformed(offset=cq.Vector(1, 0, 0)).box(2, 2, 2)
"""
    )
    before = run(program + "result = base.extrude(5)\n", dialect="cq")
    cleaned = run(
        program + "child = base.clean()\n"
        "assert child._parent is base\n"
        "assert child._plane is base._plane\n"
        "assert base._carried\n"
        "result = child.extrude(5)\n",
        dialect="cq",
    )
    assert_same_body(before, cleaned)


def test_cleanup_keeps_cylindrical_seam_placement() -> None:
    program = (
        PREFIX + 'base = cq.Workplane("XY", origin=(1, 2, 3)).cylinder(6, 4)\n'
        'result = base.clean().edges(">X").chamfer(0.25)\n'
    )
    result = run(program, dialect="cq")
    assert (result.status, result.message) == (
        Status.RUNTIME,
        "ValueError: Standard_Failure: There are no suitable edges for chamfer or fillet",
    )


@pytest.mark.parametrize(
    "receiver",
    [
        'cq.Workplane("XY")',
        "stock.transformed()",
        "stock.pushPoints([(1, 1)])",
        "stock.transformed().circle(1)",
        "stock.transformed().sketch().rect(1, 1).finalize()",
        'stock.faces(">Z")',
        'stock.edges(">Z")',
    ],
)
def test_cleanup_refuses_non_solid_stacks_even_with_ancestor_stock(receiver: str) -> None:
    result = run(f"{PREFIX}stock = {STOCK}\nresult = ({receiver}).clean()\n", dialect="cq")
    assert (result.status, result.message) == (
        Status.UNSUPPORTED_API,
        "Workplane.clean on a stack without a solid",
    )


@pytest.mark.parametrize(
    ("arguments", "form"),
    [
        ("", "Workplane.clean()"),
        ("True", "Workplane.clean(bool)"),
        ("clean=True", "Workplane.clean(clean=bool)"),
        ("None", "Workplane.clean(none)"),
    ],
)
def test_zero_argument_form_is_shared_by_the_census_and_runtime(arguments: str, form: str) -> None:
    program = f"{PREFIX}result = {STOCK}.clean({arguments})\n"
    subset = cq.subset()
    assert [
        declaration.positional
        for declaration in subset.forms
        if declaration.name == "Workplane.clean"
    ] == [()]
    assert subset.admits(form) is (not arguments)
    corpus = CorpusProgram(stem="clean", family="fixture", text=program)
    assert reach([corpus], subset).in_subset == int(not arguments)
    assert reach([corpus], fixture_cases.c1_subset()).in_subset == 0
    result = run(program, dialect="cq")
    if arguments:
        assert (result.status, result.message) == (Status.UNSUPPORTED_API, form)
    else:
        assert result.status is Status.OK, result.message


DIMENSION = st.integers(1, 24).map(lambda value: value / 4)
POSITION = st.integers(-20, 20).map(lambda value: value / 4)


@settings(max_examples=30, deadline=None)
@given(st.tuples(DIMENSION, DIMENSION, DIMENSION), st.tuples(POSITION, POSITION, POSITION))
def test_repeated_cleanup_keeps_placed_box_digest_and_measures(
    dimensions: tuple[float, float, float], origin: tuple[float, float, float]
) -> None:
    program = f'{PREFIX}result = cq.Workplane("YZ", origin={origin}).box{dimensions}'
    before = run(program, dialect="cq")
    once = run(program + ".clean()", dialect="cq")
    twice = run(program + ".clean().clean()", dialect="cq")
    assert_same_body(before, once)
    assert_same_body(once, twice)
