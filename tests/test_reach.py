"""ADR-0012's static rule, from programs constructed one clause at a time."""

from __future__ import annotations

import doctest
import gzip
import hashlib
import json
import math
from dataclasses import FrozenInstanceError, replace

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError

import fixture_cases
from arris_gym import Status, cq, run
from arris_gym.census import (
    CorpusProgram,
    ProgramCensus,
    Reach,
    Unparsable,
    _reach,
    census_program,
    reach,
    reach_curve,
)
from arris_gym.cq import _subset

CASES = fixture_cases.load("reach")
SUBSET = cq.subset()


def program(text: str, stem: str = "p") -> CorpusProgram:
    return CorpusProgram(stem=stem, family="fixture", text=text)


@pytest.mark.parametrize("case", CASES, ids=[case.slug for case in CASES])
def test_a_reach_fixture_decides_the_static_rule(case: fixture_cases.Case) -> None:
    p = program(case.program, case.slug)
    expected = bool(case.expected["in_subset"])
    got = reach([p], SUBSET)
    assert got.programs == 1
    assert got.in_subset == int(expected)
    assert got.stems == ((case.slug,) if expected else ())
    assert reach([census_program(p)], SUBSET) == got


@pytest.mark.parametrize(
    ("sides", "sections", "twisted", "deferred"),
    [(48, 2, True, False), (49, 2, True, True), (52, 2, False, False), (4, 3, False, True)],
)
def test_literal_polygon_loft_limits_apply_to_text_and_saved_census(
    sides: int, sections: int, twisted: bool, deferred: bool
) -> None:
    program_text = 'import cadquery as cad\nr = cad.Workplane("XY")'
    for i in range(sections):
        phase = math.pi / (2 * sides) if twisted and i else 0.0
        outline = [
            (math.cos(j * math.tau / sides + phase), math.sin(j * math.tau / sides + phase))
            for j in range(sides)
        ]
        if i:
            program_text += ".workplane(offset=2)"
        program_text += f".polyline({outline!r}).close()"
    p = program(program_text + ".loft()")
    outcome = census_program(p)
    assert isinstance(outcome, ProgramCensus)
    assert outcome.deferred_polygon_loft is deferred
    saved = ProgramCensus.model_validate_json(outcome.model_dump_json())
    current = reach([p], SUBSET)
    assert reach([saved], SUBSET) == current
    assert current.stems == (() if deferred else ("p",))
    assert reach([saved], replace(SUBSET, defer_polygon_lofts=False)).stems == ("p",)
    smaller = replace(SUBSET, forms=tuple(f for f in SUBSET.forms if f.name != "Workplane.loft"))
    last = reach_curve([saved], smaller).steps[-1]
    assert (last.item, last.in_subset) == ("Workplane.loft()", int(not deferred))

    # An offset whose value is unknown is left to the runtime check.
    unknown_offset = program(p.text.replace("offset=2", "offset=height"))
    assert reach([unknown_offset], SUBSET).stems == ("p",)


def test_literal_loft_reach_counts_the_edges_after_close_snaps_the_endpoint() -> None:
    sections = []
    for phase, end_gap_y in ((0.0, 1e-7), (0.025, 2e-7)):
        outline = [
            (math.cos(i * math.tau / 48 + phase), math.sin(i * math.tau / 48 + phase))
            for i in range(48)
        ]
        x, y = outline[0]
        outline.append((x + 1e-7, y + end_gap_y))
        sections.append(f".polyline({outline!r}).close()")
    p = program(
        'import cadquery as cq\nr = cq.Workplane("XY")'
        + ".workplane(offset=2)".join(sections)
        + ".loft()"
    )
    outcome = census_program(p)
    assert isinstance(outcome, ProgramCensus)
    assert not outcome.deferred_polygon_loft
    assert reach([p], SUBSET).stems == ("p",)


@pytest.mark.parametrize(
    ("form", "admitted"),
    [
        ("cq.Workplane(str)", True),
        ("cq.Workplane(str; origin=tuple)", True),
        ("cq.Workplane(str; origin=list)", False),
        ("cq.Workplane(str; origin=num)", False),
        ("cq.Workplane(origin=tuple)", False),
        ("Workplane.workplane(offset=num)", True),
        ("Workplane.workplane(offset=expr)", True),
        ("Workplane.workplane()", True),
        ("Workplane.workplane(num)", False),
        ("Workplane.workplane(offset=bool)", False),
        ("Workplane.workplane(centerOption=str)", False),
        ("Workplane.workplane(invert=bool, offset=num)", False),
        ("cq.Workplane()", False),
        ("cq.Workplane(num)", False),
        ("Workplane.extrude(name)", True),
        ("Workplane.extrude(expr)", True),
        ("Workplane.extrude(call)", True),
        ("Workplane.extrude(bool)", False),
        ("Workplane.extrude(list)", False),
        ("Workplane.union(none)", True),
        ("Workplane.transformed(offset=call, rotate=name)", True),
        ("Workplane.transformed(offset=tuple)", False),
        ("Workplane.transformed(offset=bool)", False),
        ("Workplane.transformed(offset=call, offset=call)", False),
        ("Workplane.transformed(rotate=call, offset=call)", False),
        ("Workplane.transformed(offset=call; )", False),
        ("Workplane.transformed(offset=)", False),
        ("Workplane.extrude( num)", False),
        ("Workplane.extrude(num,)", False),
        ("Workplane.extrude(*list)", False),
        ("Workplane.extrude(**dict)", False),
        ("Workplane.extrude(num; both=bool)", True),
        ("Workplane.extrude(num; taper=num)", True),
        ("Workplane.extrude(num; taper=name)", True),
        ("Workplane.extrude(num; taper=bool)", False),
        ("Workplane.extrude(num; taper=none)", False),
        ("Workplane.extrude(num; both=bool, taper=num)", False),
        ("Workplane.extrude(num)ignored", False),
        ("Workplane.extrude(num", False),
        ("Workplane.extrude", False),
        ("cq.subset()", False),
        ("cq.Plane(normal=tuple, origin=tuple, xDir=tuple)", True),
        ("cq.Plane(normal=name, origin=expr, xDir=call)", True),
        ("cq.Plane()", False),
        ("cq.Plane(normal=tuple, origin=tuple)", False),
        ("cq.Plane(normal=list, origin=tuple, xDir=tuple)", False),
        ("cq.Plane(normal=tuple, origin=none, xDir=tuple)", False),
        ("cq.Plane(normal=tuple, origin=tuple, xDir=num)", False),
        ("cq.Plane(tuple, tuple, tuple)", False),
        ("cq.Workplane(call)", True),
        ("cq.Workplane(name)", True),
        ("cq.Workplane(tuple)", False),
        ("cq.Solid.makeCylinder(num, num, call)", True),
        ("cq.Solid.makeCylinder(num, num, name, call)", True),
        ("cq.Solid.makeCylinder(num, num)", False),
        ("cq.Solid.makeCylinder(num, num, tuple)", False),
        ("cq.Solid.makeCylinder(num, num, call, tuple)", False),
        ("cq.Solid.makeCylinder(num, num; pnt=call)", False),
        ("cq.Solid.makeCylinder(num, num, call, call, num)", False),
        ("cq.Solid.makeCone(num, num, num, call, call)", True),
        ("cq.Solid.makeCone(num, num, num, name, expr)", True),
        ("cq.Solid.makeCone(num, num, num)", False),
        ("cq.Solid.makeCone(num, bool, num, call, call)", False),
        ("cq.Solid.makeCone(num, num, num, tuple, call)", False),
        ("cq.Solid.makeCone(num, num, num, call; dir=call)", False),
        ("cq.Solid.makeCone(num, num, num, call, call, num)", False),
        ("Solid.fuse(call)", True),
        ("Solid.fuse(name, call, expr, call)", True),
        ("Solid.fuse()", False),
        ("Solid.fuse(call, call)", False),
        ("Solid.fuse(call, call, call)", False),
        ("Solid.fuse(call, call, call, call, call)", False),
        ("Solid.fuse(call; glue=bool)", False),
        ("Solid.fuse(tuple)", False),
        ("Solid.cut(name, call)", True),
        ("Solid.cut(call)", True),
        ("Solid.cut()", False),
        ("Solid.cut(tuple)", False),
        ("Solid.cut(call; tol=num)", False),
        ("Solid.cut(call, call, call)", False),
        ("Solid.cut(call, call; tol=num)", False),
        ("Solid.clean()", True),
        ("Solid.clean(call)", False),
        ("Solid.clean(tol=num)", False),
        ("Workplane.val()", True),
        ("Workplane.val(index=num)", False),
        ("Solid.BoundingBox()", True),
        ("Solid.BoundingBox(num)", False),
    ],
)
def test_admits_checks_literal_kinds_count_and_canonical_keywords(
    form: str, admitted: bool
) -> None:
    assert SUBSET.admits(form) is admitted


@pytest.mark.parametrize(
    ("argument", "live", "historical"),
    [
        ("", True, True),
        (", centered=False", True, False),
        (", centered=(True, False, True)", True, False),
        (", centered=(False,)", True, False),  # Only the outer kind is checked statically.
        (", centered=[True, False, True]", False, False),
        (", centered=0", False, False),
        (", False", False, False),
        (", (True, False, True)", False, False),
        (", combine=False", False, False),
        (", clean=False", False, False),
    ],
)
def test_box_centering_reach_keeps_the_historical_form_frozen(
    argument: str, live: bool, historical: bool
) -> None:
    p = program(f'import cadquery as cq\nresult = cq.Workplane("XY").box(2, 3, 4{argument})')
    assert reach([p], SUBSET).in_subset == int(live)
    assert reach([p], fixture_cases.c1_subset()).in_subset == int(historical)


@pytest.mark.parametrize(
    ("text", "form"),
    [
        (
            "import cadquery as cad\nresult = cad.Solid.makeCylinder(1, 6, cad.Vector(1, 1, 3))",
            "cq.Solid.makeCylinder(num, num, call)",
        ),
        (
            "from cadquery import Solid as Shape, Vector as Vec\n"
            "base = Vec(1, 1, 3)\naxis = Vec(0, 0, -1)\nr = Shape.makeCylinder(1, 6, base, axis)",
            "cq.Solid.makeCylinder(num, num, name, name)",
        ),
        (
            "from cadquery import Solid as Shape, Vector as Vec\n"
            "base = Vec(1, 1, 3)\naxis = Vec(0, 0, -1)\n"
            "result = Shape.makeCone(2, 1, 3, base + axis * 2, axis).scale(2)",
            "cq.Solid.makeCone(num, num, num, expr, name)",
        ),
    ],
)
def test_solid_factory_reach_covers_inline_calls_names_and_aliases(text: str, form: str) -> None:
    source = program(text)
    saved = census_program(source)
    assert isinstance(saved, ProgramCensus)
    assert (form, 1) in saved.forms
    assert reach([saved], SUBSET).stems == ("p",)
    assert reach([saved], fixture_cases.c1_subset()).stems == ()
    result = run(source.text, dialect="cq")
    assert result.status is Status.OK, result.message


@pytest.mark.parametrize(
    "solid",
    [
        "cq.Workplane('XY').box(2, 4, 6).val()",
        "cq.Solid.makeCylinder(1, 6, cq.Vector(1, 1, 3))",
        "cq.Solid.makeCone(2, 1, 3, cq.Vector(1, 1, 3), cq.Vector(0, 1, 0))",
    ],
)
@pytest.mark.parametrize("assign", [False, True])
@pytest.mark.parametrize(
    ("suffix", "form", "admitted"),
    [
        (".BoundingBox()", "Solid.BoundingBox()", True),
        (".BoundingBox(tolerance=0.1)", "Solid.BoundingBox(tolerance=num)", False),
        (".scale(2)", "Solid.scale(num)", True),
        (".translate((1, 2, 3))", "Solid.translate(tuple)", True),
        (".translate(cq.Vector(1, 2, 3))", "Solid.translate(call)", True),
        (".translate([1, 2, 3])", "Solid.translate(list)", False),
        (".rotate((0, 0, 0), (0, 0, 1), 90)", "Solid.rotate(tuple, tuple, num)", True),
        (".rotate((0, 0, 0), (0, 0, 1), True)", "Solid.rotate(tuple, tuple, bool)", False),
        (
            ".rotate((0, 0, 0), (0, 0, 1), angleDegrees=90)",
            "Solid.rotate(tuple, tuple; angleDegrees=num)",
            False,
        ),
        (
            ".rotate([0, 0, 0], (0, 0, 1), 90)",
            "Solid.rotate(list, tuple, num)",
            False,
        ),
        (".fuse(s).cut(s, s).BoundingBox()", "Solid.BoundingBox()", True),
        (".fuse(s, s, s, s).scale(2)", "Solid.scale(num)", True),
        (".fuse(s).cut(s)", "Solid.cut(name)", True),
        (".clean()", "Solid.clean()", True),
        (".clean(1)", "Solid.clean(num)", False),
        (".clean().scale(2).BoundingBox()", "Solid.BoundingBox()", True),
        (".BoundingBox().add(1)", "BoundBox.add(num)", False),
    ],
)
def test_solid_receiver_is_tracked_through_chains_and_assignments(
    solid: str, assign: bool, suffix: str, form: str, admitted: bool
) -> None:
    text = "import cadquery as cq\n"
    text += f"s = {solid}\nresult = s{suffix}" if assign else f"result = {solid}{suffix}"
    saved = census_program(program(text))
    assert isinstance(saved, ProgramCensus)
    assert (form, 1) in saved.forms
    assert reach([saved], SUBSET).stems == (("p",) if admitted else ())
    assert reach([saved], fixture_cases.c1_subset()).stems == ()


def test_selectors_are_required_even_after_a_call_form_is_admitted() -> None:
    p = program("import cadquery as cq\nresult = cq.Workplane('XY').faces('>Z')")
    with_faces = SUBSET
    assert with_faces.admits("Workplane.faces(str)")
    assert reach([p], replace(with_faces, selectors=())).in_subset == 0
    assert reach([p], replace(with_faces, selectors=(">Z",))).in_subset == 1
    assert reach([p], replace(with_faces, selectors=("<Z",))).in_subset == 0


def test_unknown_receiver_cannot_be_admitted_by_a_declaration() -> None:
    p = program("result = unknown(1)")
    with_unknown = replace(SUBSET, forms=(*SUBSET.forms, cq.CensusForm("?.unknown", (("num",),))))
    assert reach([p], with_unknown).in_subset == 0


def test_end_forms_are_data_and_show_object_names_are_a_family() -> None:
    for text in ("r = 1", "r: int = 1", "result = 1", "show_object(shown)", "show_object(1 + 1)"):
        assert reach([program(text)], SUBSET).in_subset == 1
        assert reach([program(text)], replace(SUBSET, end_forms=())).in_subset == 0
    # Merely resembling the census's name or expression spellings is insufficient.
    parsed = census_program(program("show_object(shown)"))
    assert isinstance(parsed, ProgramCensus)
    for malformed in ("show_object()", "show_object(a.b)", "show_object(x)junk"):
        assert reach([parsed.model_copy(update={"end_form": malformed})], SUBSET).in_subset == 0


def test_r_end_form_does_not_admit_bare_annotations_or_trailing_statements() -> None:
    for text in ("r: int", "r = 1\npass"):
        assert reach([program(text)], SUBSET).in_subset == 0


def test_reach_counts_unparsable_and_refuses_a_duplicate_stem() -> None:
    good, bad = program("result = 1", "a"), program("(", "b")
    assert reach([good, bad], SUBSET) == Reach(programs=2, in_subset=1, stems=("a",))
    assert reach([], SUBSET) == Reach(programs=0, in_subset=0, stems=())
    with pytest.raises(ValueError, match="stem"):
        reach([good, Unparsable(stem="a", kind="SyntaxError", message="bad")], SUBSET)


@pytest.mark.parametrize(
    ("total", "count", "stems"),
    [(-1, 0, ()), (1, -1, ()), (0, 1, ("a",)), (2, 1, ()), (2, 2, ("b", "a")), (2, 2, ("a", "a"))],
)
def test_reach_refuses_contradictory_counts_or_stems(
    total: int, count: int, stems: tuple[str, ...]
) -> None:
    with pytest.raises(ValidationError):
        Reach(programs=total, in_subset=count, stems=stems)


def test_records_and_nested_declarations_are_frozen() -> None:
    kinds = ["num"]
    positions = [kinds]
    keywords = [("height", kinds)]
    declaration = cq.CensusForm("a", positions, keywords)  # type: ignore[arg-type]
    forms = [declaration]
    selectors = [">Z"]
    ends = ["result = …"]
    subset = cq.Subset(forms, selectors, ends)  # type: ignore[arg-type]
    kinds.append("bool")
    positions.clear()
    keywords.clear()
    forms.clear()
    selectors.clear()
    ends.clear()
    assert subset.forms[0].positional == (("num",),)
    assert subset.forms[0].keywords == (("height", ("num",)),)
    assert subset.selectors == (">Z",)
    assert subset.end_forms == ("result = …",)
    with pytest.raises(FrozenInstanceError):
        subset.forms = ()  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        declaration.name = "changed"  # type: ignore[misc]
    with pytest.raises(ValidationError):
        reach([], subset).programs = 1
    with pytest.raises(ValueError, match="keyword"):
        cq.CensusForm("a", keywords=(("x", ("num",)), ("x", ("str",))))
    with pytest.raises(ValueError, match="form"):
        cq.Subset((declaration, declaration))
    with pytest.raises(ValueError, match="selector"):
        cq.Subset((), selectors=(">Z", ">Z"))
    with pytest.raises(ValueError, match="end form"):
        cq.Subset((), end_forms=("empty", "empty"))


VALUES = {
    "str": "'>Z'",
    "num": "2",
    "bool": "True",
    "none": "None",
    "tuple": "(0, 1)",
    "list": "[(0, 0), (1, 0), (0, 1)]",
    "call": "cq.Vector(0, 0, 0)",
    "name": "dimension",
    "expr": "dimension + 1",
}


@st.composite
def declared_programs(draw: st.DrawFn) -> tuple[CorpusProgram, cq.CensusForm]:
    # A Plane argument only has dynamic census kinds, which the named form
    # also admits. Its separate declaration is tested below.
    removable = [form for form in SUBSET.forms if form.positional != (("Plane",),)]
    removed = draw(st.sampled_from(removable))
    chosen = [removed, *draw(st.lists(st.sampled_from(SUBSET.forms), max_size=11))]
    shared_default = any(
        other != removed and (other.name, other.positional) == (removed.name, removed.positional)
        for other in SUBSET.forms
    )
    lines = ["import cadquery as cq", "dimension = 2", "wp = cq.Workplane('XY')"]
    if any(form.name.startswith("Sketch.") for form in chosen):
        lines.append("sk = wp.sketch()")
    values = {
        **VALUES,
        "Plane": "plane",
        "Wire": "wire",
        "Vector": "cq.Vector(0, 0, 1)",
        "Solid": "wp.box(2, 4, 6).val()",
    }
    for declaration in chosen:
        # A selector is a literal for the census; a name or expression is no selector.
        dynamic = (
            () if declaration.name in ("Workplane.faces", "Workplane.edges") else ("name", "expr")
        )
        args = [
            values[draw(st.sampled_from((*kinds, *dynamic)))]
            for kinds in (slot or tuple(VALUES) for slot in declaration.positional)
        ]
        args += [
            f"{key}={values[draw(st.sampled_from((*kinds, 'name', 'expr')))]}"
            for key, kinds in declaration.keywords
            if (
                key in declaration.required_keywords
                or (declaration == removed and shared_default)
                or draw(st.booleans())
            )
        ]
        callee = declaration.name.replace("Workplane.", "wp.").replace("Sketch.", "sk.")
        if declaration.name.startswith("Solid."):
            callee = declaration.name.replace("Solid.", "wp.val().")
        if declaration.name.startswith("Vector."):
            callee = declaration.name.replace("Vector.", "cq.Vector(0, 0, 1).")
        lines.append(f"{callee}({', '.join(args)})")
    lines.append("result = wp")
    return program("\n".join(lines)), removed


@given(declared_programs())
def test_declared_forms_are_in_subset_and_removing_one_excludes_the_program(
    drawn: tuple[CorpusProgram, cq.CensusForm],
) -> None:
    p, removed = drawn
    assert reach([p], SUBSET).in_subset == 1
    reduced = replace(SUBSET, forms=tuple(f for f in SUBSET.forms if f != removed))
    assert reach([p], reduced).in_subset == 0


def test_plain_extrude_reaches_through_either_keyword_declaration() -> None:
    """Both optional keyword sets also admit the call with no keywords."""
    forms = [form for form in SUBSET.forms if form.name == "Workplane.extrude"]
    assert len(forms) == 2
    for form in forms:
        assert replace(SUBSET, forms=(form,)).admits("Workplane.extrude(num)")


def test_explicit_workplane_declaration_admits_dynamic_plane_without_keywords() -> None:
    declaration = cq.CensusForm("cq.Workplane", (("Plane",),))
    assert declaration in SUBSET.forms
    explicit = cq.Subset((declaration,))
    for kind in ("name", "expr", "call"):
        assert explicit.admits(f"cq.Workplane({kind})")
    assert not explicit.admits("cq.Workplane(str)")
    assert not explicit.admits("cq.Workplane(name; origin=tuple)")
    assert not explicit.admits("cq.Workplane(name; obj=name)")


@pytest.mark.parametrize("bound", [False, True])
def test_explicit_plane_program_reaches_with_direct_or_bound_argument(bound: bool) -> None:
    text = "from cadquery import Plane, Workplane\n"
    plane = "Plane(origin=(2, 3, 5), xDir=(0, 2, 0), normal=(3, 0, 4))"
    if bound:
        text += f"plane = {plane}\n"
        plane = "plane"
    text += f"result = Workplane({plane}).center(2, -1).rect(4, 6).extrude(5)\n"
    assert reach([program(text)], SUBSET).in_subset == 1
    assert reach([program(text)], fixture_cases.c1_subset()).in_subset == 0
    result = run(text, dialect="cq")
    assert result.status is Status.OK, result.message


@given(st.lists(st.tuples(st.booleans(), st.text(max_size=40)), max_size=10))
def test_reach_order_and_json_round_trip(rows: list[tuple[bool, str]]) -> None:
    programs = [
        program("result = 1" if admitted else text, f"p{i}")
        for i, (admitted, text) in enumerate(rows)
    ]
    report = reach(programs, SUBSET)
    assert reach(reversed(programs), SUBSET) == report
    assert Reach.model_validate_json(report.model_dump_json()) == report


def test_all_300_slice_programs_are_in_subset_offline() -> None:
    root = fixture_cases.ROOT / "c1"
    data = gzip.decompress((root / "reach-programs.jsonl.gz").read_bytes())
    assert hashlib.sha256(data).hexdigest() == (
        "242c6a43bb55ac6bdcc692b90e5f5c295f54a1d03f3b1e7ad6c6a59d29fc45cb"
    )
    records = [json.loads(line) for line in data.splitlines()]
    rows = [ProgramCensus.model_validate(record["census"]) for record in records]
    stems = tuple(
        sorted(
            line
            for line in (root / "slice.txt").read_text().splitlines()
            if line and not line.startswith("#")
        )
    )
    assert len(stems) == 300
    assert tuple(sorted(row.stem for row in rows)) == stems
    assert all(
        record["source"] == "BenchCAD/BenchCAD" and record["licence"] == "CC-BY-4.0"
        for record in records
    )
    fidelity = json.loads((root / "fidelity.json").read_text())
    assert {record["census"]["stem"]: record["program_sha256"] for record in records} == {
        entry["name"]: entry["row"]["program_sha256"] for entry in fidelity["entries"]
    }
    assert reach(rows, SUBSET) == Reach(programs=300, in_subset=300, stems=stems)


def test_public_examples_run() -> None:
    assert doctest.testmod(_subset).failed == 0
    assert doctest.testmod(_reach).failed == 0


def test_programs_see_the_public_cadquery_names() -> None:
    text = """
import cadquery as cq
assert sorted(name for name in vars(cq) if not name.startswith('_')) == [
    'BoundBox', 'Plane', 'Solid', 'UnsupportedApi', 'Vector', 'Wire', 'Workplane'
]
assert cq.__name__ == 'arris_gym.cq'
try:
    cq._missing
except AttributeError:
    pass
else:
    raise AssertionError('private lookup changed')
# This module is mutable, as before; it is not a security boundary.
cq.metadata = 'a program may bind attributes'
assert cq.metadata == 'a program may bind attributes'
result = cq.Workplane('XY').box(1, 2, 3)
"""
    assert run(text, dialect="cq").status is Status.OK
    for name in ("subset", "Subset", "CensusForm"):
        got = run(f"import cadquery as cq\ncq.{name}()", dialect="cq")
        assert got.status is Status.UNSUPPORTED_API
        assert got.message == f"cq.{name}"


def test_decorators_copy_the_same_declaration_the_subset_reads() -> None:
    # Constructors build no model; their runtime and static literal checks
    # must agree, including bool's distinction from num.
    by_name = {form.name: form for form in cq.subset().forms}
    assert by_name["cq.Vector"] is vars(cq.Vector.__init__)["__census_form__"]
    assert by_name["cq.Plane"] is vars(cq.Plane.__init__)["__census_form__"]
    workplane_forms = [form for form in SUBSET.forms if form.name == "cq.Workplane"]
    workplane_init = vars(cq.Workplane.__init__)
    expected = (workplane_init["__census_form__"], *workplane_init["__census_alternatives__"])
    assert len(workplane_forms) == len(expected) == 3
    for form in expected:
        assert any(form is declared for declared in workplane_forms)
    for value, kind in ((True, "bool"), (1, "num"), ("XY", "str"), (None, "none")):
        fits = SUBSET.admits(f"cq.Vector({kind}, num, num)")
        if fits:
            vector = cq.Vector(value, 0, 0)  # type: ignore[arg-type]
            assert vector.x == 1
        else:
            with pytest.raises(cq.UnsupportedApi):
                cq.Vector(value, 0, 0)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("arg", "kind"), [("factor", "name"), ("factor / 2", "expr"), ("float(2)", "call")]
)
def test_scale_retains_solid_receiver_through_an_imported_factory_alias(
    arg: str, kind: str
) -> None:
    source = program(
        "from cadquery import Solid as Shape, Vector as Vec\n"
        "part = Shape.makeCylinder(1, 6, Vec(1, 1, 3))\n"
        "factor = 2\n"
        f"scaled = part.scale({arg})\n"
        "bounds = scaled.BoundingBox()\n"
        "result = scaled\n"
    )
    saved = census_program(source)
    assert isinstance(saved, ProgramCensus)
    assert (f"Solid.scale({kind})", 1) in saved.forms
    assert ("Solid.BoundingBox()", 1) in saved.forms
    assert reach([saved], SUBSET).stems == ("p",)
    result = run(source.text, dialect="cq")
    assert result.status is Status.OK, result.message


@pytest.mark.parametrize(
    ("arg", "kind"), [("shift", "name"), ("-bounds.center", "expr"), ("Vec(1, 2, 3)", "call")]
)
def test_translation_retains_solid_receiver_with_dynamic_displacements(arg: str, kind: str) -> None:
    source = program(
        "from cadquery import Solid as Shape, Vector as Vec\n"
        "part = Shape.makeCylinder(1, 6, Vec(1, 1, 3))\n"
        "bounds = part.BoundingBox()\n"
        "shift = (1, 2, 3)\n"
        f"moved = part.translate({arg})\n"
        "check = moved.BoundingBox()\n"
        "result = moved\n"
    )
    saved = census_program(source)
    assert isinstance(saved, ProgramCensus)
    assert (f"Solid.translate({kind})", 1) in saved.forms
    assert ("Solid.BoundingBox()", 2) in saved.forms
    assert reach([saved], SUBSET).stems == ("p",)
    result = run(source.text, dialect="cq")
    assert result.status is Status.OK, result.message


@pytest.mark.parametrize(
    ("arguments", "form", "admitted", "status"),
    [
        ("", "", False, Status.UNSUPPORTED_API),
        ('"XY"', "str", True, Status.OK),
        ('"XY", origin=(1, 2, 3)', "str; origin=tuple", True, Status.OK),
        ("origin=(1, 2, 3)", "origin=tuple", False, Status.UNSUPPORTED_API),
        ("obj=source", "obj=name", True, Status.OK),
        ("obj=source.scale(2)", "obj=call", True, Status.OK),
        ("obj=source if True else None", "obj=expr", True, Status.OK),
        ("obj=None", "obj=none", False, Status.UNSUPPORTED_API),
        ("obj=unset", "obj=name", True, Status.UNSUPPORTED_API),
        ("obj=cq.Vector(1, 2, 3)", "obj=call", True, Status.UNSUPPORTED_API),
        ("obj=Solid()", "obj=call", True, Status.UNSUPPORTED_API),
        (
            "ExplicitPlane(origin=(0, 0, 0), xDir=(1, 0, 0), normal=(0, 0, 1))",
            "call",
            True,
            Status.OK,
        ),
        ("FakePlane()", "call", True, Status.UNSUPPORTED_API),
        ("source", "name", True, Status.UNSUPPORTED_API),
        ('"XY", obj=source', "str; obj=name", False, Status.UNSUPPORTED_API),
        ("obj=source, origin=(1, 2, 3)", "obj=name, origin=tuple", False, Status.UNSUPPORTED_API),
    ],
)
def test_workplane_constructor_alternatives_share_static_and_runtime_forms(
    arguments: str, form: str, admitted: bool, status: Status
) -> None:
    text = (
        "import cadquery as cq\n"
        "from cadquery import Workplane as Plane\n"
        "class Solid: pass\n"
        "class ExplicitPlane(cq.Plane): pass\n"
        "FakePlane = type('Plane', (), {})\n"
        "source = cq.Workplane('YZ').box(2, 4, 6).val()\n"
        "unset = None\n"
        f"wrapped = Plane({arguments})\n"
        "result = source\n"
    )
    saved = census_program(program(text))
    assert isinstance(saved, ProgramCensus)
    assert dict(saved.forms)[f"cq.Workplane({form})"] == (2 if form == "str" else 1)
    assert SUBSET.admits(f"cq.Workplane({form})") == admitted
    result = run(text, dialect="cq")
    assert result.status is status, result.message


def test_census_form_keeps_old_constructor_and_validates_required_keywords() -> None:
    old = cq.CensusForm("a", (("num",),), (("a", ("num",)),))
    assert old.required_keywords == ()
    assert cq.Subset((old,)).admits("a(num)")

    required = ["b", "a"]
    with_required = cq.CensusForm(
        "a",
        (),
        (("a", ("num",)), ("b", ("str",))),
        required_keywords=required,  # type: ignore[arg-type]
    )
    required.clear()
    assert with_required.required_keywords == ("a", "b")
    subset = cq.Subset((with_required,))
    assert subset.admits("a(a=call, b=str)")
    assert not subset.admits("a(a=num)")
    assert not subset.admits("a(b=str)")
    assert not subset.admits("a()")
    assert not subset.admits("a(a=num, b=bool)")
    with pytest.raises(ValueError, match="required keyword"):
        cq.CensusForm("a", required_keywords=("absent",))
    with pytest.raises(ValueError, match="required keyword"):
        cq.CensusForm("a", keywords=(("a", ("num",)),), required_keywords=("a", "a"))


@pytest.mark.parametrize(
    ("expression", "forms", "admitted", "status"),
    [
        ("base + 2", ("Vector.__add__(num)",), False, Status.UNSUPPORTED_API),
        ("axis * 1j", ("Vector.__mul__(literal)",), False, Status.UNSUPPORTED_API),
        ("axis * -1j", ("Vector.__mul__(literal)",), False, Status.UNSUPPORTED_API),
        ("axis * b'2'", ("Vector.__mul__(literal)",), False, Status.UNSUPPORTED_API),
        ("axis * {2}", ("Vector.__mul__(literal)",), False, Status.UNSUPPORTED_API),
        ("axis * '2'", ("Vector.__mul__(str)",), False, Status.UNSUPPORTED_API),
        ("axis * (1, 2)", ("Vector.__mul__(tuple)",), False, Status.UNSUPPORTED_API),
        ("-axis * -2", ("Vector.__mul__(num)",), True, Status.OK),
        (
            "(base + axis) * factor",
            ("Vector.__add__(name)", "Vector.__mul__(name)"),
            True,
            Status.OK,
        ),
        ("axis * (factor + 2)", ("Vector.__mul__(expr)",), True, Status.OK),
        ("axis * float(factor)", ("Vector.__mul__(call)",), True, Status.OK),
        ("axis * bad", ("Vector.__mul__(name)",), True, Status.UNSUPPORTED_API),
    ],
)
def test_vector_operator_syntax_shares_literal_forms_with_the_worker(
    expression: str, forms: tuple[str, ...], admitted: bool, status: Status
) -> None:
    source = program(
        "from cadquery import Solid as Shape, Vector as Vec\n"
        "base = Vec(5, -2, 1)\n"
        "axis = Vec(1, 2, 3)\n"
        "factor = 2 * False + 1\n"
        "bad = False\n"
        f"pnt = {expression}\n"
        "result = Shape.makeCone(2, 1, 3, pnt, axis)\n"
    )
    saved = census_program(source)
    assert isinstance(saved, ProgramCensus)
    assert tuple(form for form, _ in saved.forms if form.startswith("Vector.__")) == forms
    assert (reach([saved], SUBSET).stems == ("p",)) is admitted
    result = run(source.text, dialect="cq")
    assert result.status is status, result.message


def test_reach_refuses_a_literal_boolean_in_a_nested_vector_expression() -> None:
    source = program(
        (
            fixture_cases.ROOT / "regression" / "census-vector-bool-multiplication" / "program.py"
        ).read_text(encoding="utf-8")
    )
    saved = census_program(source)
    assert isinstance(saved, ProgramCensus)
    assert ("Vector.__add__(expr)", 1) in saved.forms
    assert ("Vector.__mul__(bool)", 1) in saved.forms
    assert reach([saved], SUBSET).stems == ()


def test_census_follows_assigned_cone_and_vector_factory_spellings() -> None:
    source = program(
        "import cadquery as cq\n"
        "make_cone = cq.Solid.makeCone\n"
        "cone = make_cone\n"
        "vector = cq.Vector\n"
        "base = vector(5, -2, 1)\n"
        "axis = vector(1, 2, 3)\n"
        "direction = axis * 2\n"
        "part = cone(2, 1, 3, base + direction, direction)\n"
        "result = part.translate(base)\n"
    )
    saved = census_program(source)
    assert isinstance(saved, ProgramCensus)
    assert ("Vector.__mul__(num)", 1) in saved.forms
    assert ("Vector.__add__(name)", 1) in saved.forms
    assert ("Solid.translate(name)", 1) in saved.forms
    assert reach([saved], SUBSET).stems == ("p",)
    result = run(source.text, dialect="cq")
    assert result.status is Status.OK, result.message


def test_census_tracks_the_bounds_centre_as_a_vector() -> None:
    source = program(
        "import cadquery as cq\n"
        "part = cq.Workplane('XY').box(2, 4, 6).val()\n"
        "centre = part.BoundingBox().center\n"
        "result = part.translate(centre * False)\n"
    )
    saved = census_program(source)
    assert isinstance(saved, ProgramCensus)
    assert ("Vector.__mul__(bool)", 1) in saved.forms
    assert reach([saved], SUBSET).stems == ()
    result = run(source.text, dialect="cq")
    assert result.status is Status.UNSUPPORTED_API


@pytest.mark.parametrize(
    ("expression", "admitted"),
    [
        ("Path.makePolygon(vertices)", True),
        ("Path.makePolygon([])", True),
        ("Path.makePolygon(())", False),
        ("Path.makePolygon(listOfVertices=vertices)", False),
        ("Path.makeHelix(2, 10, 3)", False),
        ("cq.Wire.makeHelix(2, 10, 3)", False),
    ],
)
def test_polygon_declaration_does_not_admit_other_wire_forms(
    expression: str, admitted: bool
) -> None:
    source = f"import cadquery as cq\nfrom cadquery import Wire as Path\nresult = {expression}"
    assert reach([program(source)], SUBSET).in_subset == int(admitted)


@pytest.mark.parametrize(
    ("expression", "admitted"),
    [
        ("Shape.extrudeLinear(wire, [], Vec(0, 2, 0)).clean()", True),
        ("Shape.extrudeLinear(wire, (), Vec(0, 2, 0))", False),
        ("Shape.extrudeLinear(wire, [], (0, 2, 0))", False),
        ("Shape.extrudeLinear(wire, [], Vec(0, 2, 0), taper=3)", False),
    ],
)
def test_extrusion_reach_follows_the_positional_declaration(
    expression: str, admitted: bool
) -> None:
    source = f"from cadquery import Solid as Shape, Vector as Vec\nresult = {expression}"
    assert reach([program(source)], SUBSET).in_subset == int(admitted)


@pytest.mark.parametrize(
    ("expression", "admitted"),
    [
        ("Shape.makeBox(2, 3, 4, Vec(-3, 5, 7)).BoundingBox()", True),
        ("Shape.makeBox(2, 3, 4)", False),
        ("Shape.makeBox(2, 3, 4, (0, 0, 0))", False),
        ("Shape.makeBox(2, 3, 4, point, direction)", False),
        ("Shape.makeBox(2, 3, 4, point, dir=direction)", False),
        ("cq.Worker.makeBox(2, 3, 4, point)", False),
    ],
)
def test_placed_box_reach_follows_the_positional_declaration(
    expression: str, admitted: bool
) -> None:
    source = (
        "import cadquery as cq\nfrom cadquery import Solid as Shape, Vector as Vec\n"
        f"result = {expression}"
    )
    assert reach([program(source)], SUBSET).in_subset == int(admitted)
