"""ADR-0043's world rotations through the body worker and locked oracle."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import arris_gym as ag
import fixture_cases
from arris_gym.census import CorpusProgram, reach
from arris_gym.fidelity import (
    DisagreementClass,
    DocAnchor,
    FidelityOutcome,
    OracleReport,
    OracleStatus,
    Verdict,
    compare,
)

_ROOT = fixture_cases.ROOT / "workplane-rotate"
_ORACLE = {
    Path(row["path"]).stem: OracleReport.model_validate(row["report"])
    for row in map(json.loads, (_ROOT / "oracle.jsonl").read_text().splitlines())
}
_CQ = "import cadquery as cq\n"
_BOX = 'cq.Workplane("XY", origin=(3, 5, 7)).box(2, 4, 6)'
_ARGUMENTS = "(0, 0, 0), (0, 0, 1), 90"
_CHAMFERED_VOLUME = 1513 * math.pi / 96
_CHAMFERED_AREA = math.pi * (161 + 15 * math.sqrt(2)) / 8
_CONSTRUCTION_ERROR = "OCP.OCP.Standard.Standard_ConstructionError"
_ADR = "docs/adr/0043-cq-workplane-rotate-turns-the-current-solid-about-a-world-line.md"
_SELECTOR_VERDICT = Verdict(
    disagreement=DisagreementClass.BY_DESIGN,
    evidence=DocAnchor(anchor=f"{_ADR}#checked-controls"),
)
_Point = tuple[float, float, float]
_Bounds = tuple[_Point, _Point]


def _run(program: str) -> ag.ExecResult:
    return ag.run(program, dialect="cq", timeout=fixture_cases.FIXTURE_DEADLINE)


def _control(slug: str) -> ag.ExecResult:
    result = _run((_ROOT / "cq" / f"{slug}.py").read_text())
    assert result.program_sha256 == _ORACLE[slug].program_sha256
    return result


def _check_shape(
    result: ag.ExecResult,
    volume: float,
    area: float,
    centroid: _Point,
    bounds: _Bounds | None = None,
    *,
    solids: int = 1,
    genus: int = 0,
) -> None:
    assert result.status is ag.Status.OK, result.message
    assert result.violations == ()
    measures = result.measures
    assert measures is not None
    assert (measures.solids, measures.shells, measures.genus) == (solids, solids, genus)
    actual: tuple[float, ...] = (measures.volume, measures.area, *measures.centroid)
    expected: tuple[float, ...] = (volume, area, *centroid)
    if bounds is not None:
        actual += (*measures.bounds[0], *measures.bounds[1])
        expected += (*bounds[0], *bounds[1])
    for got, want in zip(actual, expected, strict=True):
        assert fixture_cases.close(got, want), (got, want)


@pytest.mark.parametrize(
    ("slug", "centroid", "bounds", "oracle_status"),
    [
        ("box-axis", (-5, 3, 7), ((-7, 2, 4), (-3, 4, 10)), OracleStatus.OK),
        ("box-axis-reversed", (5, -3, 7), ((3, -4, 4), (7, -2, 10)), OracleStatus.OK),
        ("box-offset", (4, 0, 7), ((2, -1, 4), (6, 1, 10)), OracleStatus.OK),
        ("box-oblique", (7, 3, 5), ((4, 2, 3), (10, 4, 7)), OracleStatus.OK),
        ("box-zero", (3, 5, 7), ((2, 3, 4), (4, 7, 10)), OracleStatus.OK),
        ("box-large-axis", (-5, 3, 7), ((-7, 2, 4), (-3, 4, 10)), OracleStatus.RUNTIME),
        (
            "box-overflowing-difference",
            (-5, 3, 7),
            ((-7, 2, 4), (-3, 4, 10)),
            OracleStatus.TIMEOUT,
        ),
    ],
)
def test_box_turn(
    slug: str, centroid: _Point, bounds: _Bounds, oracle_status: OracleStatus
) -> None:
    result = _control(slug)
    _check_shape(result, 48, 88, centroid, bounds)
    assert result.measures is not None
    assert result.measures.face_kinds == (("plane", 6),)
    oracle = _ORACLE[slug]
    assert oracle.status is oracle_status
    if oracle_status is OracleStatus.OK:
        assert compare(result, oracle).outcome is FidelityOutcome.AGREE
    elif oracle_status is OracleStatus.RUNTIME:
        assert (
            oracle.message == f"{_CONSTRUCTION_ERROR}: gp_XYZ::Normalized() - vector has zero norm"
        )


def test_original_solid_can_be_combined_with_its_rotated_child() -> None:
    result = _control("box-source-reuse")
    _check_shape(result, 96, 176, (-1, 4, 7), ((-7, 2, 4), (4, 7, 10)), solids=2)
    assert compare(result, _ORACLE["box-source-reuse"]).outcome is FidelityOutcome.AGREE


@pytest.mark.parametrize("angle", [0.0, 1e-307])
def test_large_axis_offset_keeps_a_finite_displacement_for_a_small_turn(angle: float) -> None:
    program = (
        _CQ + f"result = {_BOX}.rotate((1.4e308, 0, 1.4e308), (7e307, 0, 1.75e308), {angle!r})"
    )
    # The direction is proportional to (-2, 0, 1). The shift along Y is
    # -sin(angle) times the radial distance from the origin to the line.
    # At this angle sin(angle) is angle, and the other components round to zero.
    dy = -(1.4 * 3 / math.sqrt(5)) * (math.radians(angle) * 1e308)
    _check_shape(_run(program), 48, 88, (3, 5 + dy, 7), ((2, 3 + dy, 4), (4, 7 + dy, 10)))


def test_compound_rotates_as_a_body_and_supplies_stock_for_a_cut() -> None:
    program = (
        _CQ
        + """\
a = cq.Workplane("XY", origin=(3, 5, 7)).box(2, 2, 2)
b = cq.Workplane("XY", origin=(9, 5, 7)).box(2, 2, 2)
turned = a.union(b).rotate((0, 0, 0), (0, 0, 1), 90)
tool = cq.Workplane("XY", origin=(-5, 3, 7)).box(1, 4, 1)
"""
    )
    bounds = ((-6, 2, 6), (-4, 10, 8))
    _check_shape(_run(program + "result = turned"), 16, 48, (-5, 6, 7), bounds, solids=2)
    # The through cut removes a 1 by 2 by 1 prism from the first cube.
    _check_shape(
        _run(program + "result = turned.cut(tool)"),
        14,
        54,
        (-5, 45 / 7, 7),
        bounds,
        solids=2,
        genus=1,
    )


def test_rotation_keeps_drawing_plane_parent_and_pending_profile_in_world_space() -> None:
    program = (
        _CQ
        + """\
stock = cq.Workplane("YZ", origin=(6, 0, 0)).box(2, 2, 2)
source = stock.transformed().circle(1).transformed(offset=cq.Vector(4, 0, 0)).box(2, 2, 2)
turned = source.rotate((0, 0, 0), (0, 0, 1), 90)
assert turned._plane is source._plane
assert turned._parent is source
result = turned.extrude(5)
"""
    )
    # The two cubes turn while the circle still extrudes along +X from (6, 0, 0).
    volume = 16 + 5 * math.pi
    _check_shape(
        _run(program),
        volume,
        48 + 12 * math.pi,
        ((8.5 * 5 * math.pi - 32) / volume, 96 / volume, 0),
        ((-5, -1, -1), (11, 7, 1)),
        solids=3,
    )


@pytest.mark.parametrize(
    ("slug", "volume", "area", "centroid", "bounds"),
    [
        ("cylinder", 16 * math.pi, 24 * math.pi, (1, 0, 1), ((-1, -2, -1), (3, 2, 3))),
        ("cylinder-rims", _CHAMFERED_VOLUME, _CHAMFERED_AREA, (1, 0, 1), ((-1, -2, -1), (3, 2, 3))),
        (
            "revolve-quarter",
            _CHAMFERED_VOLUME,
            _CHAMFERED_AREA,
            (1, -1, 0),
            ((-1, -3, -2), (3, 1, 2)),
        ),
    ],
)
def test_curved_solid_placement_and_rim_selection(
    slug: str, volume: float, area: float, centroid: _Point, bounds: _Bounds
) -> None:
    result = _control(slug)
    _check_shape(result, volume, area, centroid, bounds)
    assert compare(result, _ORACLE[slug]).outcome is FidelityOutcome.AGREE


def test_revolve_meridian_keeps_oblique_azimuth_about_a_world_axis() -> None:
    result = _control("revolve-azimuth")
    _check_shape(result, _CHAMFERED_VOLUME, _CHAMFERED_AREA, (0, 0, 0))
    assert result.measures is not None
    assert result.measures.face_kinds == (("cone", 2), ("cylinder", 1), ("plane", 2))


@pytest.mark.xfail(
    reason="The native rotation of a cap frame inflates its circular trim bounds.",
    raises=AssertionError,
    strict=True,
)
def test_revolve_azimuth_has_tight_bounds_matching_the_oracle() -> None:
    result = _control("revolve-azimuth")
    _check_shape(result, _CHAMFERED_VOLUME, _CHAMFERED_AREA, (0, 0, 0), ((-2, -2, -2), (2, 2, 2)))
    assert compare(result, _ORACLE["revolve-azimuth"]).outcome is FidelityOutcome.AGREE


def test_cleaned_solid_keeps_unified_boundaries_for_selection() -> None:
    result = _control("clean-parallel")
    assert result.status is ag.Status.OK, result.message
    assert compare(result, _ORACLE["clean-parallel"]).outcome is FidelityOutcome.AGREE
    program = (_ROOT / "cq" / "clean-parallel.py").read_text()
    raw = _run(program.replace(".clean()", ""))
    assert raw.status is ag.Status.ARRIS_REFUSAL
    assert raw.refusal is not None


@pytest.mark.parametrize(
    ("slug", "message"),
    [
        (
            "revolve-oblique",
            "Workplane.edges('<X'): the selection depends on an edge's place, "
            "which arris does not decide as CadQuery's kernel does",
        ),
        ("clean-fragment", "Workplane.edges('>Y') on a split unified face boundary"),
    ],
)
def test_rotation_preserves_conservative_selector_refusals(slug: str, message: str) -> None:
    result = _control(slug)
    assert (result.status, result.message) == (ag.Status.UNSUPPORTED_API, message)
    row = compare(result, _ORACLE[slug], verdict=_SELECTOR_VERDICT)
    assert row.disagreement is DisagreementClass.BY_DESIGN


def test_seam_only_selection_retains_the_chamfer_error() -> None:
    result = _control("cylinder-seam")
    message = "Standard_Failure: There are no suitable edges for chamfer or fillet"
    assert (result.status, result.message) == (ag.Status.RUNTIME, f"ValueError: {message}")
    oracle = _ORACLE["cylinder-seam"]
    assert (oracle.status, oracle.message) == (OracleStatus.RUNTIME, f"OCP.OCP.Standard.{message}")


@pytest.mark.parametrize(
    ("slug", "reason", "oracle_status"),
    [
        ("box-coincident", "rotation axis must be positive, not 0", OracleStatus.RUNTIME),
        ("box-coincident-zero", "rotation axis must be positive, not 0", OracleStatus.RUNTIME),
        (
            "box-coincident-infinite-angle",
            "rotation axis must be positive, not 0",
            OracleStatus.RUNTIME,
        ),
        ("box-infinite-end", "rotation axis is not finite", OracleStatus.TIMEOUT),
        ("box-nan-start-zero", "rotation axis is not finite", OracleStatus.TIMEOUT),
        ("box-infinite-angle", "angle is not finite", OracleStatus.TIMEOUT),
        ("box-nan-angle", "angle is not finite", OracleStatus.TIMEOUT),
    ],
)
def test_invalid_axis_or_angle_keeps_the_native_refusal(
    slug: str, reason: str, oracle_status: OracleStatus
) -> None:
    result = _control(slug)
    assert result.status is ag.Status.ARRIS_REFUSAL
    assert result.refusal is not None
    assert result.refusal.kind == "OpDegenerateError"
    assert result.message == result.refusal.message == f"degenerate result: {reason}"
    assert result.refusal.entities == ()
    assert result.body is None
    oracle = _ORACLE[slug]
    assert oracle.status is oracle_status
    if oracle_status is OracleStatus.RUNTIME:
        assert oracle.message == f"{_CONSTRUCTION_ERROR}: gp_Dir() - input vector has zero norm"


@pytest.mark.parametrize(
    ("args", "form", "admitted"),
    [
        (_ARGUMENTS, "Workplane.rotate(tuple, tuple, num)", True),
        ("", "Workplane.rotate()", False),
        ("(0, 0, 0), (0, 0, 1)", "Workplane.rotate(tuple, tuple)", False),
        ("[0, 0, 0], (0, 0, 1), 90", "Workplane.rotate(list, tuple, num)", False),
        ("(0, 0, 0), [0, 0, 1], 90", "Workplane.rotate(tuple, list, num)", False),
        ("(0, 0, 0), (0, 0, 1), True", "Workplane.rotate(tuple, tuple, bool)", False),
        (
            "(0, 0, 0), (0, 0, 1), angleDegrees=90",
            "Workplane.rotate(tuple, tuple; angleDegrees=num)",
            False,
        ),
    ],
)
def test_rotation_has_one_positional_census_form(args: str, form: str, admitted: bool) -> None:
    program = _CQ + f"result = {_BOX}.rotate({args})\n"
    item = CorpusProgram(stem="rotation", family="constructed", text=program)
    subset = ag.cq.subset()
    assert [entry.positional for entry in subset.forms if entry.name == "Workplane.rotate"] == [
        (("tuple",), ("tuple",), ("num",))
    ]
    assert subset.admits(form) is admitted
    assert reach([item], subset).in_subset == int(admitted)
    assert reach([item], fixture_cases.c1_subset()).in_subset == 0
    result = _run(program)
    if admitted:
        assert result.status is ag.Status.OK, result.message
    else:
        assert (result.status, result.message) == (ag.Status.UNSUPPORTED_API, form)


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ("cq.Vector(0, 0, 0), (0, 0, 1), 90", "call, tuple, num"),
        ("(0, 0, 0), cq.Vector(0, 0, 1), 90", "tuple, call, num"),
        ("(0, 0, 0), (0, 0, 1), str(90)", "tuple, tuple, str"),
        ("(0, 0), (0, 0, 1), 90", "start with 2 numbers, end with 3 numbers, num"),
        ("(0, 0, 0), (0, 0, True), 90", "start with 3 numbers, end with tuple of non-numbers, num"),
    ],
)
def test_unresolved_argument_kinds_and_tuple_contents_are_checked_at_runtime(
    args: str, message: str
) -> None:
    program = _CQ + f"result = {_BOX}.rotate({args})\n"
    item = CorpusProgram(stem="rotation", family="constructed", text=program)
    assert reach([item], ag.cq.subset()).in_subset == 1
    result = _run(program)
    assert (result.status, result.message) == (
        ag.Status.UNSUPPORTED_API,
        f"Workplane.rotate({message})",
    )


@pytest.mark.parametrize(
    "stack",
    [
        'cq.Workplane("XY")',
        "stock.workplane()",
        "stock.pushPoints([(1, 1)])",
        "stock.moveTo(1, 2)",
        "stock.workplane().circle(0.5)",
        "stock.moveTo(1, 2).lineTo(2, 3)",
        'stock.faces(">Z")',
        'stock.edges(">Z")',
    ],
)
def test_rotation_requires_a_solid_on_the_current_stack(stack: str) -> None:
    program = _CQ + f"stock = {_BOX}\nresult = ({stack}).rotate({_ARGUMENTS})\n"
    result = _run(program)
    assert (result.status, result.message) == (
        ag.Status.UNSUPPORTED_API,
        "Workplane.rotate on a stack without a solid",
    )
    assert result.body is None


_PLANES = {"XY": (0, 1, 2), "YZ": (2, 0, 1), "XZ": (0, 2, 1), "ZX": (1, 2, 0)}
_AXES = ((0, 1, 2), (1, 2, 0), (2, 0, 1))
_SIZE = st.integers(1, 32).map(lambda value: value / 4)
_POSITION = st.integers(-32, 32).map(lambda value: value / 4)


@settings(max_examples=48, deadline=None)
@given(
    plane=st.sampled_from(tuple(_PLANES)),
    axes=st.sampled_from(_AXES),
    sign=st.sampled_from((-1, 1)),
    sizes=st.tuples(_SIZE, _SIZE, _SIZE),
    origin=st.tuples(_POSITION, _POSITION, _POSITION),
    start=st.tuples(_POSITION, _POSITION, _POSITION),
)
def test_signed_quarter_turns_about_offset_world_axes_repeat(
    plane: str,
    axes: tuple[int, int, int],
    sign: int,
    sizes: _Point,
    origin: _Point,
    start: _Point,
) -> None:
    axial, first, second = axes
    end = tuple(value + int(index == axial) for index, value in enumerate(start))
    program = (
        _CQ + f"result = cq.Workplane({plane!r}, origin={origin!r}).box{sizes!r}"
        f".rotate({start!r}, {end!r}, {sign * 90})\n"
    )
    # In the cyclic radial pair (u, v), a signed quarter-turn sends it to
    # (-sign * v, sign * u), leaving the axial coordinate unchanged.
    centre = list(origin)
    centre[first] = start[first] - sign * (origin[second] - start[second])
    centre[second] = start[second] + sign * (origin[first] - start[first])
    extents = [sizes[axis] / 2 for axis in _PLANES[plane]]
    extents[first], extents[second] = extents[second], extents[first]
    x, y, z = centre
    dx, dy, dz = extents
    a, b, c = sizes

    with ag.Sandbox() as first_sandbox, ag.Sandbox() as second_sandbox:
        first_run = first_sandbox.run(program, dialect="cq", timeout=fixture_cases.FIXTURE_DEADLINE)
        second_run = second_sandbox.run(
            program, dialect="cq", timeout=fixture_cases.FIXTURE_DEADLINE
        )
        assert first_sandbox.executions == second_sandbox.executions == 1
    _check_shape(
        first_run,
        a * b * c,
        2 * (a * b + a * c + b * c),
        (x, y, z),
        ((x - dx, y - dy, z - dz), (x + dx, y + dy, z + dz)),
    )
    assert first_run.status is second_run.status is ag.Status.OK
    assert first_run.measures == second_run.measures
    assert first_run.body is not None
    assert second_run.body is not None
    assert first_run.body.sha256 == second_run.body.sha256
