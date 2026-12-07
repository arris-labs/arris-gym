"""World-space translation through the body worker and pinned oracle (ADR-0037)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

import arris_gym as ag
import fixture_cases
from arris_gym.census import CorpusProgram, reach
from arris_gym.cq._workplane import _TranslatedRectangle
from arris_gym.fidelity import FidelityOutcome, OracleReport, OracleStatus, compare

_ROOT = fixture_cases.ROOT / "translate"
_RECTANGLE_FIXTURE = fixture_cases.ROOT / "regression/cq-translate-pending-rectangle"
_VECTOR_PROBE = _ROOT / "vector-probe"
_CQ = "import cadquery as cq\n"
_BOX = 'cq.Workplane("YZ", origin=(1, 2, 3)).box(4, 6, 2)'
_PLAIN_RECTANGLE = 'cq.Workplane("XZ").rect(2, 4)'
_STOCK_RECTANGLE = 'cq.Workplane("XY").box(4, 4, 2).faces(">Z").workplane().rect(2, 2)'
_GUARDED_CONTEXTS: list[tuple[str, str]] = json.loads(
    (_RECTANGLE_FIXTURE / "guarded-contexts.json").read_text()
)
_DISPLACEMENT = (7, -5, 3)
_DISPLACEMENT_FORMS = ("(7, -5, 3)", "[7, -5, 3]", "cq.Vector(7, -5, 3)")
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


@pytest.mark.parametrize(
    ("slug", "expected_path", "solids"),
    [
        ("box", _ROOT / "box-moved/expected.json", 1),
        ("compound", _ROOT / "compound/expected.json", 2),
        ("rectangle", _RECTANGLE_FIXTURE / "expected.json", 1),
    ],
)
def test_vector_and_tuple_match_the_locked_oracle_and_construction(
    slug: str, expected_path: Path, solids: int
) -> None:
    expected = json.loads(expected_path.read_text())
    reports = json.loads((_VECTOR_PROBE / "oracle.json").read_text())
    stems = (f"{slug}-vector", f"{slug}-tuple")
    vector, tuple_ = ag.run_many(
        [(_VECTOR_PROBE / f"{stem}.py").read_text() for stem in stems], dialect="cq"
    )
    oracle_vector, oracle_tuple = (OracleReport.model_validate(reports[stem]) for stem in stems)
    assert oracle_vector.step_sha256 is not None
    assert oracle_vector.step_sha256 == oracle_tuple.step_sha256
    for result, oracle in ((vector, oracle_vector), (tuple_, oracle_tuple)):
        assert result.program_sha256 == oracle.program_sha256
        assert fixture_cases.check(result, expected) == [], result.message
        assert result.measures is not None
        assert result.measures.solids == solids
        assert compare(result, oracle).outcome is FidelityOutcome.AGREE
    assert vector.body is not None
    assert tuple_.body is not None
    assert vector.body.sha256 == tuple_.body.sha256


@pytest.mark.parametrize("plane", _PLANES)
@settings(max_examples=12, deadline=None)
@example(sizes=(2, 4, 6), origin=(1, 2, 3), steps=(0, 0, 0))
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
    arguments = (repr(displacement), repr(list(displacement)), f"cq.Vector{displacement!r}")
    programs = [f"{source}.translate({argument})\n" for argument in arguments]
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
    as_tuple, as_list, as_vector = results
    assert as_tuple.body is not None
    assert as_list.body is not None
    assert as_vector.body is not None
    assert as_tuple.body.sha256 == as_list.body.sha256 == as_vector.body.sha256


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
        ("cq.Vector(7, -5, 3)", "Workplane.translate(call)", True),
        ("vec=(7, -5, 3)", "Workplane.translate(vec=tuple)", False),
        ("vec=[7, -5, 3]", "Workplane.translate(vec=list)", False),
        ("vec=cq.Vector(7, -5, 3)", "Workplane.translate(vec=call)", False),
        ("cq.Vector(7, -5, 3), 0", "Workplane.translate(call, num)", False),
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
    program = _CQ + f'result = {_BOX}.translate(cq.Workplane("XY"))\n'
    item = CorpusProgram(stem="translation", family="constructed", text=program)
    assert reach([item], ag.cq.subset()).in_subset == 1
    result = ag.run(program, dialect="cq")
    assert result.status is ag.Status.UNSUPPORTED_API
    assert result.message == "Workplane.translate(call)"


def test_translate_reads_the_stored_components_of_a_vector_subclass() -> None:
    program = (
        _CQ
        + """
class Displacement(cq.Vector):
    @property
    def x(self):
        raise AssertionError("translation should read the stored components")
"""
        + f"result = {_BOX}.translate(Displacement(7, -5, 3))\n"
    )
    (subclass, plain) = ag.run_many(
        [program, _CQ + f"result = {_BOX}.translate(cq.Vector(7, -5, 3))\n"], dialect="cq"
    )
    assert subclass.status is plain.status is ag.Status.OK, subclass.message
    assert subclass.body is not None
    assert plain.body is not None
    assert subclass.body.sha256 == plain.body.sha256


def test_translate_refuses_a_vector_impostor() -> None:
    program = (
        _CQ
        + """
class Vector:
    _xyz = (7, -5, 3)

    @property
    def __class__(self):
        return cq.Vector
"""
        + f"result = {_BOX}.translate(Vector())\n"
    )
    result = ag.run(program, dialect="cq")
    assert result.status is ag.Status.UNSUPPORTED_API
    assert result.message == "Workplane.translate(call)"
    assert result.body is None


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
@pytest.mark.parametrize("source", [_BOX, _PLAIN_RECTANGLE])
def test_malformed_displacements_are_refused_by_the_worker(
    vec: str, description: str, source: str
) -> None:
    program = _CQ + f"result = {source}.translate({vec})\n"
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
        f"{_BOX}.workplane().rect(3, 3).rect(2, 2)",
        f"{_BOX}.workplane().rect(3, 3).workplane(offset=1).rect(2, 2)",
        f"{_BOX}.workplane().rect(3, 3).center(5, 0).rect(2, 2)",
        f"{_BOX}.workplane().pushPoints([(0, 0)]).rect(2, 2)",
        f"{_BOX}.workplane().sketch().rect(2, 2).finalize()",
        f"{_BOX}.moveTo(1, 2).lineTo(2, 3)",
        f'{_BOX}.faces(">Z")',
        f'{_BOX}.edges(">Z")',
    ],
)
@pytest.mark.parametrize("vec", _DISPLACEMENT_FORMS)
def test_translation_refuses_other_current_stacks(stack: str, vec: str) -> None:
    result = ag.run(_CQ + f"result = {stack}.translate({vec})\n", dialect="cq")
    assert result.status is ag.Status.UNSUPPORTED_API
    assert result.message == "Workplane.translate on a stack without a solid"
    assert result.body is None


def test_translated_rectangle_matches_the_pinned_xz_control() -> None:
    program = (_RECTANGLE_FIXTURE / "program.py").read_text()
    result = ag.run(program, dialect="cq")
    oracle = OracleReport.model_validate_json((_RECTANGLE_FIXTURE / "oracle.json").read_text())
    controls = json.loads((_RECTANGLE_FIXTURE / "oracle-controls/reports.json").read_text())
    untranslated = OracleReport.model_validate(controls["untranslated.py"])
    assert result.program_sha256 == oracle.program_sha256
    assert oracle.step_sha256 is not None
    assert oracle.step_sha256 == untranslated.step_sha256
    assert compare(result, oracle).outcome is FidelityOutcome.AGREE


@pytest.mark.parametrize("vec", [[7, -5, 3], ag.cq.Vector(7, -5, 3)])
def test_translated_rectangle_keeps_its_pending_wire_and_both_planes(
    vec: list[int] | ag.cq.Vector,
) -> None:
    plane = ag.cq.Workplane("XZ").transformed(offset=ag.cq.Vector(0, 0, 2**40))
    plane = plane.transformed(offset=ag.cq.Vector(0, 0, -(2**40)))
    source = plane.rect(2, 4)
    (pending,) = source._visible_wires()
    moved = source.translate(vec)
    (stacked,) = moved._stack
    assert isinstance(stacked, _TranslatedRectangle)
    assert stacked.visible.plane.point(0, 0) == (7, -5, 3)
    assert stacked.visible.plane.x == pending.sketch.plane.x
    assert stacked.visible.plane.y == pending.sketch.plane.y
    assert stacked.visible.plane.z == pending.sketch.plane.z
    assert pending.sketch.plane.point(0, 0) == (0, 0, 0)
    assert stacked.pending.sketch is pending.sketch
    assert source._visible_wires() == (pending,)
    assert moved._visible_wires() == ()
    assert moved._carried == ()
    assert moved._parent is source
    assert moved._plane is source._plane
    assert moved._plane.origin == (0, 0, 0)
    assert moved._through_plane is source._through_plane
    assert moved._through_plane is not None
    assert stacked.pending.through_origin == moved._through_plane.origin


@pytest.mark.parametrize("plane", _PLANES)
@settings(max_examples=12, deadline=None)
@given(
    width=st.integers(1, 8),
    height=st.integers(1, 8),
    distance=st.integers(1, 8) | st.integers(-8, -1),
    origin=_COORDINATES,
    pen=st.tuples(st.integers(-4, 4), st.integers(-4, 4)),
    steps=_COORDINATES,
)
def test_translated_rectangle_extrudes_at_its_drawing_placement(
    plane: str,
    width: int,
    height: int,
    distance: int,
    origin: tuple[int, int, int],
    pen: tuple[int, int],
    steps: tuple[int, int, int],
) -> None:
    displacement = tuple(value / 4 for value in steps)
    source = (
        _CQ + f"source = cq.Workplane({plane!r}, origin={origin!r})"
        f".moveTo{pen!r}.rect({width}, {height})\n"
    )
    programs = [
        source + f"result = source.translate({vec!r}).extrude({distance})\n"
        for vec in (displacement, list(displacement))
    ]
    results = ag.run_many(programs, dialect="cq")
    length = abs(distance)
    signed_rise = -distance if plane == "XZ" else distance
    local_offsets = (*pen, signed_rise / 2)
    local_half_extents = (width / 2, height / 2, length / 2)
    centroid = [at + local_offsets[axis] for at, axis in zip(origin, _PLANES[plane], strict=True)]
    half_extents = [local_half_extents[axis] for axis in _PLANES[plane]]
    expected: dict[str, object] = {
        "dialect": "cq",
        "status": "ok",
        "violations": [],
        "measures": {
            "volume": width * height * length,
            "area": 2 * (width * height + width * length + height * length),
            "centroid": centroid,
            "bounds": [
                [at - extent for at, extent in zip(centroid, half_extents, strict=True)],
                [at + extent for at, extent in zip(centroid, half_extents, strict=True)],
            ],
            "faces": 6,
            "face_kinds": [["plane", 6]],
            "shells": 1,
            "solids": 1,
            "genus": 0,
        },
    }
    for result in results:
        assert fixture_cases.check(result, expected) == [], result.message
    as_tuple, as_list = results
    assert as_tuple.body is not None
    assert as_list.body is not None
    assert as_tuple.body.sha256 == as_list.body.sha256

    original = ag.cq.Workplane(plane, origin=origin).moveTo(*pen).rect(width, height)
    translated = original.translate(list(displacement))
    for branch in (translated, original):
        extruded = branch.extrude(distance)
        assert extruded._visible_wires() == ()
        assert extruded._carried == ()
        with pytest.raises(ValueError, match="No pending wires present"):
            extruded.extrude(distance)
        center = branch.extrude(distance).val().BoundingBox().center
        assert (center.x, center.y, center.z) == pytest.approx(centroid)


def test_translated_rectangle_extrusion_still_combines_with_ancestor_stock() -> None:
    result = ag.run(
        _CQ + f"result = {_STOCK_RECTANGLE}.translate([7, -5, 3]).extrude(3)\n", dialect="cq"
    )
    assert result.status is ag.Status.OK, result.message
    assert result.measures is not None
    assert result.measures.volume == pytest.approx(44)
    assert result.measures.area == pytest.approx(88)
    assert result.measures.centroid == pytest.approx((0, 0, 15 / 22))
    assert result.measures.solids == 1
    assert result.violations == ()


@pytest.mark.parametrize("vec", [(0, 0, 0), [0, 0, 0]])
def test_zero_rectangle_displacement_keeps_both_placements(
    vec: tuple[int, int, int] | list[int],
) -> None:
    source = ag.cq.Workplane("XZ").rect(2, 4)
    moved = source.translate(vec)
    (stacked,) = moved._stack
    assert isinstance(stacked, _TranslatedRectangle)
    assert stacked.visible.plane == stacked.pending.sketch.plane
    center = moved.extrude(3).val().BoundingBox().center
    assert (center.x, center.y, center.z) == pytest.approx((0, -1.5, 0))


@pytest.mark.parametrize(
    ("origin", "value"),
    [(0, "float('nan')"), (0, "float('inf')"), (0, "float('-inf')"), (1e308, "1e308")],
)
@pytest.mark.parametrize("brackets", [("(", ")"), ("[", "]")])
def test_invalid_rectangle_placement_keeps_the_kernels_typed_refusal(
    origin: float, value: str, brackets: tuple[str, str]
) -> None:
    opening, closing = brackets
    program = (
        _CQ + f"source = cq.Workplane('XZ', origin=(0, {origin}, 0)).rect(2, 4)\n"
        f"result = source.translate({opening}0, {value}, 0{closing})\n"
    )
    result = ag.run(program, dialect="cq")
    assert result.status is ag.Status.ARRIS_REFUSAL
    assert result.refusal is not None
    assert result.refusal.kind == "OpDegenerateError"
    assert (
        result.message == result.refusal.message == "degenerate result: profile plane is not finite"
    )
    assert result.refusal.entities == ()
    assert result.body is None


@pytest.mark.parametrize("source", [_PLAIN_RECTANGLE, _STOCK_RECTANGLE], ids=["plain", "stock"])
@pytest.mark.parametrize(("expression", "form"), _GUARDED_CONTEXTS)
def test_translated_rectangle_refuses_other_operations(
    source: str, expression: str, form: str
) -> None:
    program = _CQ + f"moved = {source}.translate([7, -5, 3])\nresult = {expression}\n"
    result = ag.run(program, dialect="cq")
    assert result.status is ag.Status.UNSUPPORTED_API
    assert result.message == f"Workplane.{form} on a translated rectangle"
    assert result.body is None


def test_guarded_contexts_include_all_workplane_operations() -> None:
    declared = {form.name for form in ag.cq.subset().forms if form.name.startswith("Workplane.")}
    assert {f"Workplane.{form.partition('(')[0]}" for _, form in _GUARDED_CONTEXTS} == declared


@pytest.mark.parametrize("source", [_PLAIN_RECTANGLE, _STOCK_RECTANGLE], ids=["plain", "stock"])
@pytest.mark.parametrize(
    ("operation", "message"),
    [
        ("", "`result` is a Workplane holding no solid"),
        (
            ".extrude(0)",
            "ValueError: Workplane.extrude(0, both=False): a zero distance "
            "(CadQuery's Standard_ConstructionError)",
        ),
    ],
)
def test_translated_rectangle_retains_runtime_diagnostics(
    source: str, operation: str, message: str
) -> None:
    program = _CQ + f"result = {source}.translate([7, -5, 3]){operation}\n"
    result = ag.run(program, dialect="cq")
    assert result.status is ag.Status.RUNTIME
    assert result.message == message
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


@pytest.mark.parametrize("value", ["nan", "inf", "-inf"])
@pytest.mark.parametrize("source", [_BOX, _PLAIN_RECTANGLE])
def test_nonfinite_vector_preserves_the_equivalent_tuple_refusal(value: str, source: str) -> None:
    coordinates = f"(0, float({value!r}), 0)"
    as_vector, as_tuple = ag.run_many(
        [_CQ + f"result = {source}.translate({form}{coordinates})\n" for form in ("cq.Vector", "")],
        dialect="cq",
    )
    assert as_vector.status is as_tuple.status is ag.Status.ARRIS_REFUSAL
    assert as_vector.message == as_tuple.message
    assert as_vector.refusal == as_tuple.refusal
    assert as_vector.body is as_tuple.body is None


@pytest.mark.parametrize("vec", [_DISPLACEMENT, list(_DISPLACEMENT), ag.cq.Vector(*_DISPLACEMENT)])
def test_the_moved_workplane_keeps_the_caller_as_parent(
    vec: tuple[int, int, int] | list[int] | ag.cq.Vector,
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
