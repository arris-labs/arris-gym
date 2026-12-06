"""Standalone cylinder placement, cut tools and selected results (ADR-0039)."""

from __future__ import annotations

import doctest
import json
import math
from pathlib import Path

import arris
import arris.build
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import fixture_cases
from arris_gym import ExecResult, Measures, Status, read_target, run, score
from arris_gym.cq import UnsupportedApi, Workplane, _solid
from arris_gym.fidelity import (
    BOUNDS_ABS,
    DisagreementClass,
    DocAnchor,
    FidelityOutcome,
    OracleReport,
    OracleStatus,
    Verdict,
    compare,
)
from arris_gym.fidelity._agreement import measure_deltas, within_tolerance
from test_solid_fuse_probe import CONTROLS, KERNEL_REGRESSIONS

ROOT = fixture_cases.ROOT / "cq-solid"
ORACLE = {
    Path(row["path"]).stem: OracleReport.model_validate(row["report"])
    for row in map(json.loads, (ROOT / "oracle.jsonl").read_text().splitlines())
}
BASE = (1, 1, 3)
OBLIQUE = (2, -3, 6)
PREFIX = "import cadquery as cq\n"
STOCK = 'cq.Workplane("XY").box(4, 6, 4)'
CYLINDER = "cq.Solid.makeCylinder"
CONE = "cq.Solid.makeCone"
TOOL = f"{CYLINDER}(1, 6, cq.Vector(0.5, 1, 3), cq.Vector(0, 0, -1))"
BORE_VOLUME = 96 - 4 * math.pi
INVALID_CYLINDER = Verdict(
    disagreement=DisagreementClass.BY_DESIGN,
    evidence=DocAnchor(
        anchor="docs/adr/0039-cq-solid-cylinders-are-placed-in-world-coordinates.md#degenerate-inputs"
    ),
)


def fixture(slug: str) -> ExecResult:
    result = run((ROOT / f"{slug}.py").read_text(encoding="utf-8"), dialect="cq")
    assert result.program_sha256 == ORACLE[slug].program_sha256
    return result


def assert_measures(
    result: ExecResult,
    volume: float,
    area: float,
    centroid: tuple[float, ...],
    bounds: tuple[tuple[float, ...], tuple[float, ...]],
    planes: int,
) -> Measures:
    assert result.status is Status.OK, result.message
    assert result.measures is not None
    actual = result.measures
    assert result.body is not None
    assert (actual.solids, actual.shells, actual.faces) == (1, 1, 1 + planes)
    assert actual.face_kinds == (("cylinder", 1), ("plane", planes))
    for got, want in zip(
        (actual.volume, actual.area, *actual.centroid, *actual.bounds[0], *actual.bounds[1]),
        (volume, area, *centroid, *bounds[0], *bounds[1]),
        strict=True,
    ):
        assert fixture_cases.close(got, want), (got, want)
    return actual


def cylinder_geometry(
    radius: float, height: float, base: tuple[float, ...], direction: tuple[float, ...]
) -> tuple[tuple[float, ...], tuple[tuple[float, ...], tuple[float, ...]]]:
    norm = math.hypot(*direction)
    unit = tuple(component / norm for component in direction)
    centroid = tuple(p + height * u / 2 for p, u in zip(base, unit, strict=True))
    end = tuple(p + height * u for p, u in zip(base, unit, strict=True))
    projected = tuple(radius * math.sqrt(1 - component**2) for component in unit)
    low = tuple(min(p, q) - r for p, q, r in zip(base, end, projected, strict=True))
    high = tuple(max(p, q) + r for p, q, r in zip(base, end, projected, strict=True))
    return centroid, (low, high)


@pytest.mark.parametrize(
    ("slug", "direction"),
    [("default", (0, 0, 1)), ("negative-z", (0, 0, -1)), ("oblique", OBLIQUE)],
)
def test_standalone_cylinder_matches_closed_form_and_exact_oracle_program(
    slug: str, direction: tuple[int, int, int]
) -> None:
    result = fixture(slug)
    centroid, bounds = cylinder_geometry(1, 6, BASE, direction)
    measured = assert_measures(result, 6 * math.pi, 14 * math.pi, centroid, bounds, 2)
    assert measured.genus == 0
    assert compare(result, ORACLE[slug]).outcome is FidelityOutcome.AGREE


def test_tight_bounds_are_scoped_to_the_standalone_cq_result() -> None:
    standalone = fixture("oblique")
    arris_case = fixture_cases.ROOT / "regression" / "arris-oblique-cylinder-bounds" / "program.py"
    original = run(arris_case.read_text(encoding="utf-8"), dialect="arris")
    assert standalone.body == original.body
    assert standalone.measures is not None
    assert original.measures is not None
    assert standalone.measures.model_dump(exclude={"bounds"}) == original.measures.model_dump(
        exclude={"bounds"}
    )
    assert original.body is not None
    model = arris.Model()
    body = model.read_body(original.body.data).body
    assert original.measures.bounds == model.bounds(body)
    assert standalone.measures.bounds == model.tight_bounds(body)
    assert score(standalone, original.body).digest() == score(original, original.body).digest()
    _, bounds = cylinder_geometry(1, 6, BASE, OBLIQUE)
    cylinder_program = (ROOT / "oblique.py").read_text(encoding="utf-8")
    queried = run(
        cylinder_program
        + f"""
bounds = result.BoundingBox()
actual = (bounds.xmin, bounds.ymin, bounds.zmin, bounds.xmax, bounds.ymax, bounds.zmax)
expected = {(*bounds[0], *bounds[1])!r}
assert all(abs(a - b) <= {BOUNDS_ABS!r} for a, b in zip(actual, expected, strict=True))
""",
        dialect="cq",
    )
    assert queried.status is Status.OK, queried.message
    assert queried.body == standalone.body
    assert queried.measures == standalone.measures
    workplane_program = (
        PREFIX
        + 'result = cq.Workplane("XY").transformed(rotate=cq.Vector(25, 30, 0)).cylinder(6, 1)'
    )
    workplane = run(workplane_program, dialect="cq")
    assert workplane.status is Status.OK, workplane.message
    assert workplane.measures is not None
    assert workplane.body is not None
    decoded_workplane = model.read_body(workplane.body.data).body
    assert workplane.measures.bounds == model.bounds(decoded_workplane)
    assert workplane.measures.bounds != model.tight_bounds(decoded_workplane)
    selected = run(workplane_program + ".val()", dialect="cq")
    assert selected.status is Status.OK, selected.message
    assert selected.body == workplane.body
    assert selected.measures == workplane.measures
    target = read_target(model.write_step([body]))
    assert target.status is Status.OK, target.message
    assert target.measures is not None
    assert target.body is not None
    decoded_target = model.read_body(target.body.data).body
    assert target.measures.bounds == model.bounds(decoded_target)


@pytest.mark.parametrize("slug", ["bore", "legacy-cut"])
def test_cut_matches_oracle_and_construction(slug: str) -> None:
    result = fixture(slug)
    measured = assert_measures(
        result,
        BORE_VOLUME,
        128 + 6 * math.pi,
        (-2 * math.pi / BORE_VOLUME, -4 * math.pi / BORE_VOLUME, 0),
        ((-2, -3, -2), (2, 3, 2)),
        6,
    )
    assert measured.genus == 1
    assert compare(result, ORACLE[slug]).outcome is FidelityOutcome.AGREE
    if slug == "legacy-cut":
        assert result.body is not None
        assert (
            result.body.sha256 == "d1fbea2083b072041cc1bf9ba70a0b839bed637907b7c8ed2b8b2209784c6066"
        )


def test_cut_uses_the_tool_seam_side_for_edge_selection() -> None:
    result = fixture("seam-chamfer")
    message = "Standard_Failure: There are no suitable edges for chamfer or fillet"
    assert result.status is Status.RUNTIME
    assert result.message == f"ValueError: {message}"
    assert ORACLE["seam-chamfer"].message == f"OCP.OCP.Standard.{message}"
    assert compare(result, ORACLE["seam-chamfer"]).outcome is FidelityOutcome.AGREE


def test_edge_selection_uses_the_seam_bound_after_an_oblique_cut() -> None:
    program = f"""{PREFIX}stock = cq.Workplane("XY").cylinder(4, 3)
tool = {CYLINDER}(1, 8, cq.Vector(0, -1, -3), cq.Vector(0, 1, 4))
result = stock.cut(tool).edges("<X")
"""
    result = run(program, dialect="cq")
    assert result.status is Status.UNSUPPORTED_API
    assert result.message == (
        "Workplane.edges('<X'): the selection depends on an edge's place, "
        "which arris does not decide as CadQuery's kernel does"
    )


@pytest.mark.parametrize(
    ("slug", "reason", "entities"),
    [
        ("zero-radius", "radius must be positive, not 0", ()),
        ("negative-radius", "radius must be positive, not -1", ()),
        ("zero-height", "height must be positive, not 0", ()),
        ("negative-height", "height must be positive, not -6", ()),
        ("zero-direction", "axis direction must be positive, not 0", ()),
        (
            "tangent",
            "two faces of one lump of the result meet at a tangent contact (+f3, +f7)",
            ("+f3", "+f7"),
        ),
    ],
)
def test_kernel_refusals_are_verbatim(slug: str, reason: str, entities: tuple[str, ...]) -> None:
    result = fixture(slug)
    assert result.status is Status.ARRIS_REFUSAL
    assert result.refusal is not None
    assert result.refusal.kind == "OpDegenerateError"
    assert result.message == result.refusal.message == f"degenerate result: {reason}"
    assert result.refusal.entities == entities
    report = ORACLE[slug]
    invalid = slug in ("zero-radius", "zero-height")
    row = compare(result, report, verdict=INVALID_CYLINDER if invalid else None)
    if slug == "tangent":
        assert row.disagreement is DisagreementClass.ARRIS_REFUSAL
    elif invalid:
        assert report.status is OracleStatus.INVALID
        assert row.disagreement is DisagreementClass.BY_DESIGN
    else:
        assert row.outcome is FidelityOutcome.AGREE


@pytest.mark.parametrize(
    ("call", "message"),
    [
        ("cq.Solid()", "cq.Solid"),
        (f"{CYLINDER}(1, 6)", f"{CYLINDER}(num, num)"),
        (f"{CYLINDER}(True, 6, cq.Vector(0, 0, 0))", f"{CYLINDER}(bool, num, call)"),
        (f"{CYLINDER}(1, 6, pnt=cq.Vector(0, 0, 0))", f"{CYLINDER}(num, num; pnt=call)"),
        (f"{CYLINDER}(1, 6, (0, 0, 0))", f"{CYLINDER}(num, num, tuple)"),
        (f"{CYLINDER}(1, 6, cq.Vector(0, 0, 0), (0, 0, 1))", f"{CYLINDER}(num, num, call, tuple)"),
        (
            f"{CYLINDER}(1, 6, cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), 360)",
            f"{CYLINDER}(num, num, call, call, num)",
        ),
        (
            f'{CYLINDER}(1, 6, cq.Workplane("XY"))',
            f"{CYLINDER} requires Vector base and direction",
        ),
        (
            f'{CYLINDER}(1, 6, cq.Vector(0, 0, 0), cq.Workplane("XY"))',
            f"{CYLINDER} requires Vector base and direction",
        ),
        (f"{CONE}(2, 1, 4)", f"{CONE}(num, num, num)"),
        ("cq.Solid.makeTorus(5, 1)", "Solid.makeTorus"),
        (f"{STOCK}.union({TOOL})", "Workplane.union(Workplane) with Solid"),
        (f"{STOCK}.cut(({TOOL},))", "Workplane.cut(Workplane | Solid) with tuple"),
        (f"{STOCK}.transformed().circle(0.25).cut({TOOL})", "Workplane.cut on a pending wire"),
    ],
)
def test_unadmitted_solid_forms_end_unsupported(call: str, message: str) -> None:
    result = run(f"{PREFIX}result = {call}\n", dialect="cq")
    assert (result.status, result.message) == (Status.UNSUPPORTED_API, message)


@pytest.mark.parametrize(
    "stage",
    sorted(
        stage
        for stage in CONTROLS
        if not stage.startswith(("binary-", "multi-", "fused-", "seam-centre-"))
    ),
)
def test_cone_and_vector_controls_through_the_worker(stage: str) -> None:
    control = CONTROLS[stage]
    outcome = run(control.program, dialect="cq")
    assert outcome.program_sha256 == control.oracle.program_sha256
    if stage in KERNEL_REGRESSIONS:
        assert outcome.status is Status.ARRIS_REFUSAL
        assert outcome.refusal is not None
        assert outcome.message == outcome.refusal.message
    elif control.oracle.status is OracleStatus.RUNTIME:
        assert outcome.status is Status.RUNTIME
    else:
        assert control.oracle.status is OracleStatus.OK
        assert outcome.status is Status.OK, outcome.message
        assert outcome.measures is not None
        assert control.oracle.measures is not None
        assert outcome.measures.solids == control.oracle.measures.solids == 1
        assert within_tolerance(measure_deltas(outcome.measures, control.oracle.measures))
        if stage.startswith("frustum-"):
            assert fixture_cases.close(outcome.measures.volume, 7 * math.pi)
            assert fixture_cases.close(outcome.measures.area, (5 + 3 * math.sqrt(10)) * math.pi)
        if stage.startswith("tip-"):
            assert fixture_cases.close(outcome.measures.volume, 4 * math.pi)


@pytest.mark.parametrize("axis", ["x", "negative-x", "y", "negative-y", "oblique"])
def test_cone_meridian_uses_the_measured_side(axis: str) -> None:
    probe = """
from arris_gym.cq._selector import _exact_centre

def _cone_seams(shape):
    solid = shape._solid
    model = solid.model
    return [
        _exact_centre(model, edge)
        for edge in model.edges(solid.body)
        if model.curve(edge).kind == "line"
    ]
"""
    result = run(probe + CONTROLS[f"seam-centre-{axis}"].program, dialect="cq")
    assert result.status is Status.OK, result.message


def test_wrapped_cone_keeps_workplane_bounds() -> None:
    program = CONTROLS["frustum-oblique"].program
    standalone = run(program, dialect="cq")
    wrapped = run(program + "\nresult = cq.Workplane(obj=result)", dialect="cq")
    assert standalone.status is wrapped.status is Status.OK
    assert standalone.body == wrapped.body
    assert standalone.body is not None
    assert standalone.measures is not None
    assert wrapped.measures is not None
    model = arris.Model()
    body = model.read_body(standalone.body.data).body
    assert standalone.measures.bounds == model.tight_bounds(body)
    assert wrapped.measures.bounds == model.bounds(body)
    assert standalone.measures.bounds != wrapped.measures.bounds


@pytest.mark.parametrize(
    ("small", "axis", "message"),
    [
        (1, (1, 1, 0), "ValueError: Chamfer requires that edges be selected"),
        (
            1.99995,
            (0, 0, 1),
            "ValueError: Standard_Failure: There are no suitable edges for chamfer or fillet",
        ),
    ],
)
def test_cone_parallel_selection_when_all_meridians_agree(
    small: float, axis: tuple[int, int, int], message: str
) -> None:
    result = run(
        PREFIX
        + f"cone = {CONE}(2, {small}, 1, cq.Vector(5, -2, 1), cq.Vector{axis})\n"
        + 'result = cq.Workplane(obj=cone).edges("|Z").chamfer(0.1)\n',
        dialect="cq",
    )
    assert result.status is Status.RUNTIME
    assert result.message == message


@given(
    small=st.floats(0.5, 2),
    height=st.floats(1, 5),
    offset=st.floats(-5, 5),
    sign=st.sampled_from((-1, 1)),
)
@settings(max_examples=24, deadline=None)
def test_cone_numeric_forms_and_vector_origin(
    small: float, height: float, offset: float, sign: int
) -> None:
    outcome = run(
        PREFIX
        + f"""
origin = cq.Vector(5, -2, 1)
axis = cq.Vector(0, {sign}, 0)
base = origin + axis * {offset!r}
cone = {CONE}({small + 1!r}, {small!r}, {height!r}, base, axis)
assert origin.y == -2 and axis.y == {sign}
show_object(cone)
""",
        dialect="cq",
    )
    assert outcome.status is Status.OK, outcome.message
    assert outcome.measures is not None
    assert outcome.measures.solids == 1
    expected = math.pi * height * (small**2 + small * (small + 1) + (small + 1) ** 2) / 3
    assert fixture_cases.close(outcome.measures.volume, expected)
    ends = (-2 + sign * offset, -2 + sign * (offset + height))
    for measured, bound in zip(
        (outcome.measures.bounds[0][1], outcome.measures.bounds[1][1]), sorted(ends), strict=True
    ):
        assert fixture_cases.close(measured, bound)


@given(bad=st.sampled_from(("False", "None", "'1'", "(1, 2, 3)", "[1, 2, 3]")))
@settings(deadline=None)
def test_cone_and_vector_forms_refuse_invalid_kinds(bad: str) -> None:
    v = "cq.Vector(0, 0, 1)"
    for expression in (
        f"{CONE}({bad}, 1, 3, {v}, {v})",
        f"{CONE}(2, 1, 3, {bad}, {v})",
        f"{v} * {bad}",
        f"{v} + {bad}",
    ):
        result = run(f"{PREFIX}result = {expression}", dialect="cq")
        assert result.status is Status.UNSUPPORTED_API


@pytest.mark.parametrize(
    "expression",
    [
        f"{CONE}(2, float('inf'), 3, cq.Vector(0, 0, 0), cq.Vector(1, 0, 0))",
        f"{CONE}(2, 1, 3, cq.Vector(0, float('nan'), 0), cq.Vector(1, 0, 0))",
        f"{CONE}(2, 1, 3, cq.Vector(0, 0, 0), cq.Vector(float('inf'), 0, 0))",
        f"{CONE}(10**400, 1, 3, cq.Vector(0, 0, 0), cq.Vector(1, 0, 0))",
    ],
)
def test_cone_domain_checks_return_runtime(expression: str) -> None:
    assert run(f"{PREFIX}result = {expression}", dialect="cq").status is Status.RUNTIME


@pytest.mark.parametrize(
    ("stage", "solids", "volume_in_pi"),
    [
        ("binary-x", 1, 9),
        ("binary-negative-x", 1, 9),
        ("binary-y", 1, 9),
        ("binary-negative-y", 1, 9),
        ("binary-disjoint", 2, 9),
        ("multi-disjoint", 2, 15),
    ],
)
def test_fuse_constructed_geometry_matches_oracle(
    stage: str, solids: int, volume_in_pi: int
) -> None:
    control = CONTROLS[stage]
    outcome = run(control.program, dialect="cq")
    assert outcome.status is Status.OK, outcome.message
    assert outcome.program_sha256 == control.oracle.program_sha256
    assert outcome.measures is not None
    assert control.oracle.measures is not None
    assert outcome.measures.solids == control.oracle.measures.solids == solids
    assert fixture_cases.close(outcome.measures.volume, volume_in_pi * math.pi)
    assert within_tolerance(measure_deltas(outcome.measures, control.oracle.measures))


def test_fused_tool_carries_the_placed_cylinder_seam() -> None:
    control = CONTROLS["fused-cylinder-seam"]
    outcome = run(control.program, dialect="cq")
    assert outcome.program_sha256 == control.oracle.program_sha256
    assert outcome.status is Status.RUNTIME
    assert compare(outcome, control.oracle).outcome is FidelityOutcome.AGREE
    assert outcome.message.endswith("There are no suitable edges for chamfer or fillet")

    program = control.program.replace(
        "result = ",
        "far = cq.Solid.makeCylinder(1, 2, cq.Vector(20, 20, 20), cq.Vector(1, 2, 3))\nresult = ",
    ).replace("cylinder.fuse(cone)", "cylinder.fuse(cone).fuse(far)")
    bounded = run(program, dialect="cq")
    assert bounded.status is Status.UNSUPPORTED_API
    assert bounded.message.startswith(
        "Workplane.edges('<X'): the selection depends on an edge's place"
    )


def test_compound_and_operands_can_be_reused_through_the_worker() -> None:
    fixture_path = fixture_cases.ROOT / "cq/ok-solid-compound-cut/program.py"
    program = (
        fixture_path.read_text()
        + """
assert base.BoundingBox().xlen == 2
assert other.BoundingBox().xmin == 5
assert compound.BoundingBox().xlen == 8
assert tool.BoundingBox().zlen == 4
base_again = base.fuse(other)
assert base_again.BoundingBox().xlen == 8
result = cq.Workplane(obj=result.scale(2).translate((1, 2, 3))).val()
"""
    )
    outcome = run(program, dialect="cq")
    assert outcome.status is Status.OK, outcome.message
    assert outcome.measures is not None
    assert outcome.measures.solids == 2
    assert fixture_cases.close(outcome.measures.volume, 8 * (16 - math.pi))
    for actual, expected in zip(outcome.measures.centroid, (7, 2, 3), strict=True):
        assert fixture_cases.close(actual, expected)


@pytest.mark.parametrize("arity", [1, 2])
@given(radius=st.floats(0.25, 0.75))
@settings(max_examples=20, deadline=None)
def test_standalone_cut_matches_closed_form(arity: int, radius: float) -> None:
    tools = "left" if arity == 1 else "left, right"
    outcome = run(
        f"""{PREFIX}
stock = cq.Workplane("XY").box(6, 4, 2).val()
left = {CYLINDER}({radius!r}, 4, cq.Vector(-1.5, 0, -2))
right = left.translate((3, 0, 0))
result = stock.cut({tools})
assert stock.BoundingBox().xlen == 6
assert left.BoundingBox().zlen == right.BoundingBox().zlen == 4
assert result.BoundingBox().xlen == 6
""",
        dialect="cq",
    )
    assert outcome.status is Status.OK, outcome.message
    assert outcome.measures is not None
    assert outcome.measures.solids == 1
    assert outcome.measures.genus == arity
    assert fixture_cases.close(outcome.measures.volume, 48 - 2 * arity * math.pi * radius**2)


@given(width=st.floats(1, 3), arity=st.sampled_from((1, 4)))
@settings(max_examples=20, deadline=None)
def test_fuse_keeps_all_generated_disjoint_pieces(width: float, arity: int) -> None:
    tools = ", ".join(f"box.translate(({8 * (i + 1)}, 0, 0))" for i in range(arity))
    outcome = run(
        f"""{PREFIX}
box = cq.Workplane("XY").box({width!r}, 2, 2).val()
result = box.fuse({tools})
""",
        dialect="cq",
    )
    assert outcome.status is Status.OK, outcome.message
    assert outcome.measures is not None
    assert outcome.measures.solids == arity + 1
    assert fixture_cases.close(outcome.measures.volume, (arity + 1) * width * 4)


@pytest.mark.parametrize("compound", [False, True])
@given(width=st.floats(1, 3), x=st.integers(-8, 8))
@settings(max_examples=15, deadline=None)
def test_standalone_cleanup_keeps_frozen_geometry_and_bounds(
    compound: bool, width: float, x: int
) -> None:
    body = "stock.fuse(stock.translate((8, 0, 0)))" if compound else "stock"
    prefix = f"""{PREFIX}
stock = cq.Workplane("XY", origin=({x}, 0, 0)).box({width!r}, 2, 2).val()
body = {body}
"""
    raw = run(prefix + "result = body\n", dialect="cq")
    cleaned = run(
        prefix
        + """cleaned = body.clean()
assert cleaned is not body
before = body.BoundingBox()
after = cleaned.BoundingBox()
assert (after.xmin, after.ymin, after.zmin) == (before.xmin, before.ymin, before.zmin)
assert (after.xmax, after.ymax, after.zmax) == (before.xmax, before.ymax, before.zmax)
result = cleaned.clean()
""",
        dialect="cq",
    )
    assert raw.status is Status.OK, raw.message
    assert cleaned.status is Status.OK, cleaned.message
    assert raw.body is not None
    assert cleaned.body is not None
    assert cleaned.body.sha256 == raw.body.sha256
    assert cleaned.measures == raw.measures
    assert cleaned.measures is not None
    assert cleaned.measures.solids == (2 if compound else 1)


@given(
    expression=st.sampled_from(
        (
            "a.fuse()",
            "a.fuse(b, b)",
            "a.fuse(b, b, b)",
            "a.fuse(b, b, b, b, b)",
            "a.fuse(b, glue=False)",
            "a.fuse(b, tol=0.1)",
            "a.fuse(cq.Workplane(obj=b))",
            "a.fuse(Solid())",
            "a.cut()",
            "a.cut(cq.Workplane(obj=b))",
            "a.cut(Solid())",
            "a.cut(b, tol=0.1)",
            "a.cut(b, b, b)",
            "a.cut(b, second=b)",
            "a.cut(b, b, tol=0.1)",
            "a.cut(b, True)",
            "a.cut(b, Solid())",
            "a.clean(b)",
            "a.clean(tol=0.1)",
        )
    ),
)
@settings(deadline=None)
def test_standalone_boolean_forms_refuse_unadmitted_arguments(expression: str) -> None:
    result = run(
        f"""{PREFIX}
a = cq.Workplane("XY").box(2, 2, 2).val()
b = a.translate((4, 0, 0))
class Solid:
    pass
result = {expression}
""",
        dialect="cq",
    )
    assert result.status is Status.UNSUPPORTED_API
    assert result.message.startswith("Solid.")


def test_solid_cut_refuses_three_tools() -> None:
    stock = Workplane("XY").box(2, 2, 2).val()
    tool = stock.translate((4, 0, 0))
    with pytest.raises(UnsupportedApi) as raised:
        stock.cut(tool, tool, tool)  # type: ignore[call-overload]
    assert str(raised.value) == "Solid.cut(Solid, Solid, Solid)"


def test_boolean_accepts_a_solid_subclass_as_a_tool() -> None:
    outcome = run(
        f"""{PREFIX}
class Tool(cq.Solid):
    pass
a = cq.Workplane("XY").box(2, 2, 2).val()
b = Tool.makeCylinder(1, 2, cq.Vector(4, 0, 0))
result = a.fuse(b)
""",
        dialect="cq",
    )
    assert outcome.status is Status.OK, outcome.message
    assert outcome.measures is not None
    assert outcome.measures.solids == 2
    assert fixture_cases.close(outcome.measures.volume, 8 + 2 * math.pi)


@pytest.mark.parametrize(
    ("change", "message"),
    [("tool.radius = 2", "setting Solid.radius"), ("del tool._solid", "deleting Solid._solid")],
)
def test_cylinder_value_is_frozen(change: str, message: str) -> None:
    result = run(f"{PREFIX}tool = {TOOL}\n{change}\nresult = tool\n", dialect="cq")
    assert (result.status, result.message) == (Status.UNSUPPORTED_API, message)


def test_cut_finds_ancestor_stock_and_keeps_caller_plane_and_parent() -> None:
    program = f"""{PREFIX}stock = {STOCK}
caller = stock.transformed(rotate=cq.Vector(0, 0, 90), offset=cq.Vector(7, 8, 9))
result = caller.cut({TOOL})
assert result._parent is caller
"""
    result = run(program, dialect="cq")
    assert result.status is Status.OK, result.message
    assert result.measures is not None
    assert fixture_cases.close(result.measures.volume, BORE_VOLUME)
    placed = run(
        program + "result = result.transformed().box(2, 4, 6, centered=False)\n",
        dialect="cq",
    )
    assert placed.status is Status.OK, placed.message
    assert placed.measures is not None
    assert placed.measures.solids == 2
    assert fixture_cases.close(placed.measures.volume, BORE_VOLUME + 2 * 4 * 6)
    # Local +X follows world +Y, local +Y follows world -X.
    for corner, expected in zip(placed.measures.bounds, ((-2, -3, -2), (7, 10, 15)), strict=True):
        assert all(
            fixture_cases.close(got, want) for got, want in zip(corner, expected, strict=True)
        )

    empty_cut = run(f'{PREFIX}result = cq.Workplane("XY").cut({TOOL})', dialect="cq")
    assert empty_cut.status is Status.RUNTIME
    assert (
        empty_cut.message == "ValueError: Cannot find a solid on the stack or in the parent chain"
    )


def test_raw_arris_solid_still_cannot_be_a_cq_result_or_tool() -> None:
    setup = PREFIX + "import arris.build as b\nraw = b.Solid.box((0, 0, 0), (1, 1, 1))\n"
    selected = run(setup + "result = raw\n", dialect="cq")
    assert selected.status is Status.RUNTIME
    cut = run(setup + f"result = {STOCK}.cut(raw)\n", dialect="cq")
    assert cut.status is Status.UNSUPPORTED_API


def test_public_solid_docstring_examples() -> None:
    assert doctest.testmod(_solid).failed == 0


DIMENSION = st.integers(1, 24).map(lambda value: value / 4)
POSITION = st.integers(-20, 20).map(lambda value: value / 4)
DIRECTION = st.tuples(*(st.integers(-4, 4) for _ in range(3))).filter(any)


@settings(max_examples=30, deadline=None)
@given(DIMENSION, DIMENSION, st.tuples(POSITION, POSITION, POSITION), DIRECTION)
def test_cylinder_preserves_world_placement(
    radius: float, height: float, base: tuple[float, float, float], direction: tuple[int, ...]
) -> None:
    program = f"{PREFIX}r = {CYLINDER}({radius}, {height}, cq.Vector{base}, cq.Vector{direction})"
    result = run(program, dialect="cq")
    centroid, bounds = cylinder_geometry(radius, height, base, direction)
    assert_measures(
        result,
        math.pi * radius**2 * height,
        2 * math.pi * radius * (height + radius),
        centroid,
        bounds,
        2,
    )


@settings(max_examples=30, deadline=None)
@given(DIMENSION, DIMENSION, DIMENSION, POSITION, POSITION, st.sampled_from([-4, -1, 1, 3]))
def test_through_bore_subtracts_the_cylinder_at_its_world_position(
    radius: float, margin: float, depth: float, x: float, y: float, direction: int
) -> None:
    half_x, half_y = abs(x) + radius + margin, abs(y) + radius + margin
    width, length = 2 * half_x, 2 * half_y
    z = -math.copysign(depth / 2 + margin, direction)
    origin = (x, y, z)
    height = depth + 2 * margin
    program = f"""{PREFIX}stock = cq.Workplane("XY").box({width}, {length}, {depth})
tool = {CYLINDER}({radius}, {height}, cq.Vector{origin}, cq.Vector(0, 0, {direction}))
result = stock.cut(tool)
"""
    result = run(program, dialect="cq")
    disc = math.pi * radius**2
    removed = disc * depth
    volume = width * length * depth - removed
    area = 2 * (width * length + (width + length) * depth - disc + math.pi * radius * depth)
    assert_measures(
        result,
        volume,
        area,
        (-removed * x / volume, -removed * y / volume, 0),
        ((-half_x, -half_y, -depth / 2), (half_x, half_y, depth / 2)),
        6,
    )


@settings(max_examples=60, deadline=None)
@given(st.tuples(*(st.sampled_from(("absent", "valid", "invalid")) for _ in range(4))))
def test_result_precedence_is_decided_before_resolving_a_solid(choices: tuple[str, ...]) -> None:
    lines = [PREFIX]
    binding = ""
    expected_volume = None
    for index, (where, choice) in enumerate(
        zip(("r", "result", "show_object", "show_object"), choices, strict=True), start=1
    ):
        if choice == "absent":
            continue
        base = f"{CYLINDER}(1, {index}, cq.Vector(1, 1, 3))" if choice == "valid" else "None"
        lines.append(f"{where}({base})" if where == "show_object" else f"{where} = {base}")
        binding = "the last `show_object` argument" if where == "show_object" else f"`{where}`"
        expected_volume = index * math.pi if choice == "valid" else None
    result = run("\n".join(lines), dialect="cq")
    if expected_volume is not None:
        assert result.status is Status.OK, result.message
        assert result.measures is not None
        assert fixture_cases.close(result.measures.volume, expected_volume)
    elif binding:
        assert result.status is Status.RUNTIME
        assert result.message == (
            f"{binding} is of type NoneType. Expected cadquery.Workplane or cadquery.Solid"
        )
    else:
        assert result.status is Status.RUNTIME
        assert (
            result.message
            == "the program ended without calling `show_object` or binding `result` or `r`"
        )


def test_factory_cylinder_translation_is_admitted_and_keeps_tight_result_bounds() -> None:
    result = run(f"{PREFIX}result = ({TOOL}).translate(cq.Vector(0, 0, 1))", dialect="cq")
    assert result.status is Status.OK, result.message
    assert result.body is not None
    assert result.measures is not None
    model = arris.Model()
    body = model.read_body(result.body.data).body
    assert result.measures.bounds == model.tight_bounds(body)
