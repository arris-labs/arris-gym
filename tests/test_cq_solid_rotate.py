"""Standalone world-line rotation through the CadQuery program worker."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import cast

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import arris_gym as ag
import fixture_cases
from arris_gym.census import CorpusProgram, ProgramCensus, census_program
from arris_gym.fidelity import FidelityOutcome, OracleMeasures, OracleReport, compare
from arris_gym.fidelity._agreement import figures_agree
from arris_gym.rescore import RescoreEntry, rescore
from benchcad_replay_cases import active_pin_changes, frozen_inputs
from benchcad_replay_cases import pilot as pilot

_ROOT = Path(__file__).parent / "fixtures" / "solid-rotate"
_ORACLE = {
    row["path"]: OracleReport.model_validate(row["report"])
    for line in (_ROOT / "oracle.jsonl").read_text().splitlines()
    if (row := json.loads(line))
}
_BOX = 'import cadquery as cq\nsource = cq.Workplane("XY", origin=(3, 5, 7)).box(2, 4, 6).val()\n'
_XYZ = tuple[float, float, float]
_Bounds = tuple[_XYZ, _XYZ]


def _run(program: str) -> ag.ExecResult:
    return ag.run(program, dialect="cq", timeout=fixture_cases.FIXTURE_DEADLINE)


def _check_shape(
    result: ag.ExecResult,
    volume: float,
    area: float,
    centroid: _XYZ,
    bounds: _Bounds,
    *,
    faces: int = 6,
    solids: int = 1,
) -> None:
    assert result.status is ag.Status.OK, result.message
    assert result.violations == ()
    assert result.measures is not None
    expected = OracleMeasures(
        volume=volume, area=area, centroid=centroid, bounds=bounds, faces=faces, solids=solids
    )
    assert figures_agree(result.measures, expected), (result.measures, expected)
    assert (result.measures.faces, result.measures.solids) == (faces, solids)


def test_standalone_rotation_has_one_positional_census_form() -> None:
    forms = [form for form in ag.cq.subset().forms if form.name == "Solid.rotate"]
    assert len(forms) == 1
    assert forms[0].positional == (("tuple",), ("tuple",), ("num",))
    assert forms[0].keywords == ()


@pytest.mark.parametrize(
    ("slug", "volume", "area", "centroid", "bounds", "faces", "solids"),
    [
        ("box-offset", 48, 88, (4, 0, 7), ((2, -1, 4), (6, 1, 10)), 6, 1),
        ("compound", 96, 176, (-5, 7, 7), ((-7, 2, 4), (-3, 12, 10)), 12, 2),
        (
            "cylinder-rims",
            1513 * math.pi / 96,
            math.pi * (161 + 15 * math.sqrt(2)) / 8,
            (1, 0, 1),
            ((-1, -2, -1), (3, 2, 3)),
            5,
            1,
        ),
    ],
)
def test_standalone_rotation_controls(
    slug: str, volume: float, area: float, centroid: _XYZ, bounds: _Bounds, faces: int, solids: int
) -> None:
    path = f"cq/{slug}.py"
    result = _run((_ROOT / path).read_text())
    assert result.program_sha256 == _ORACLE[path].program_sha256
    _check_shape(result, volume, area, centroid, bounds, faces=faces, solids=solids)
    assert compare(result, _ORACLE[path]).outcome is FidelityOutcome.AGREE


def test_rotated_copy_keeps_unified_edge_selection() -> None:
    path = "cq/clean-parallel.py"
    program = (_ROOT / path).read_text()
    result = _run(program)
    assert result.program_sha256 == _ORACLE[path].program_sha256
    assert result.status is ag.Status.OK, result.message
    assert compare(result, _ORACLE[path]).outcome is FidelityOutcome.AGREE
    raw = _run(program.replace(".clean()", ""))
    assert raw.status is ag.Status.ARRIS_REFUSAL


def test_standalone_cylinder_keeps_its_tight_bounds_policy() -> None:
    result = _run(
        "import cadquery as cq\n"
        "source = cq.Solid.makeCylinder(2, 4, cq.Vector(0, 0, 0))\n"
        "result = source.rotate((0, 0, 1), (0, 1, 1), 90)\n"
        "bounds = result.BoundingBox()\n"
        "minimum = (bounds.xmin, bounds.ymin, bounds.zmin)\n"
        "assert tuple(round(v, 9) for v in minimum) == (-1, -2, -1)\n"
        "assert tuple(round(v, 9) for v in (bounds.xmax, bounds.ymax, bounds.zmax)) == (3, 2, 3)\n"
    )
    _check_shape(result, 16 * math.pi, 24 * math.pi, (1, 0, 1), ((-1, -2, -1), (3, 2, 3)), faces=3)


def _boundary(slug: str) -> ag.ExecResult:
    if slug.startswith(("distant-", "subnormal-", "underflowing-")):
        path = _ROOT.parent / "regression" / f"cq-rotate-{slug}" / "program.py"
        program = path.read_text().replace(".rotate(", ".val().rotate(")
    else:
        path = _ROOT.parent / "workplane-rotate" / "cq" / f"box-{slug}.py"
        program = path.read_text().replace("source.rotate(", "source.val().rotate(")
    result = _run(program)
    assert result.program_sha256 == _ORACLE[f"boundaries/box-{slug}.py"].program_sha256
    return result


@pytest.mark.parametrize(
    ("slug", "reason"),
    [
        ("coincident", "rotation axis must be positive, not 0"),
        ("coincident-zero", "rotation axis must be positive, not 0"),
        ("coincident-infinite-angle", "rotation axis must be positive, not 0"),
        ("infinite-end", "rotation axis is not finite"),
        ("nan-start-zero", "rotation axis is not finite"),
        ("infinite-angle", "angle is not finite"),
        ("nan-angle", "angle is not finite"),
    ],
)
def test_invalid_axis_or_angle_keeps_the_native_refusal(slug: str, reason: str) -> None:
    result = _boundary(slug)
    assert result.status is ag.Status.ARRIS_REFUSAL
    assert result.refusal is not None
    assert result.refusal.kind == "OpDegenerateError"
    assert result.message == result.refusal.message == f"degenerate result: {reason}"
    assert result.refusal.entities == ()
    assert result.body is None


@pytest.mark.parametrize("slug", ["large-axis", "overflowing-difference"])
def test_large_axes_keep_the_closed_form(slug: str) -> None:
    _check_shape(_boundary(slug), 48, 88, (-5, 3, 7), ((-7, 2, 4), (-3, 4, 10)))


@pytest.mark.parametrize(
    "slug",
    [
        "distant-axis-through-origin",
        "distant-offset-axis",
        "subnormal-squared-axis",
        "underflowing-squared-axis",
    ],
)
def test_standalone_rotation_keeps_the_regression_closed_forms(slug: str) -> None:
    expected_path = _ROOT.parent / "regression" / f"cq-rotate-{slug}" / "expected.json"
    assert fixture_cases.check(_boundary(slug), json.loads(expected_path.read_text())) == []


def test_a_zero_turn_is_a_fresh_copy_of_the_original_placement() -> None:
    result = _boundary("zero")
    _check_shape(result, 48, 88, (3, 5, 7), ((2, 3, 4), (4, 7, 10)))
    assert compare(result, _ORACLE["boundaries/box-zero.py"]).outcome is FidelityOutcome.AGREE
    fresh = _run(
        _BOX + "result = source.rotate((1, 2, 0), (1, 2, 1), 0)\nassert result is not source"
    )
    assert fresh.status is ag.Status.OK, fresh.message
    assert fresh.measures == result.measures


@pytest.mark.parametrize(
    "args",
    [
        "",
        "(0, 0, 0), (0, 0, 1)",
        "(0, 0, 0), (0, 0, 1), 90, 0",
        "(0, 0, 0), (0, 0, 1), angleDegrees=90",
        "[0, 0, 0], (0, 0, 1), 90",
        "(0, 0, 0), [0, 0, 1], 90",
        "cq.Vector(0, 0, 0), (0, 0, 1), 90",
        "(0, 0, 0), cq.Vector(0, 0, 1), 90",
        "(0, 0), (0, 0, 1), 90",
        "(0, 0, 0), (0, 0, 1, 2), 90",
        "(True, 0, 0), (0, 0, 1), 90",
        "(0, 0, 0), (0, 0, True), 90",
        "(0, 0, 0), (0, 0, 1), True",
        "(0, 0, 0), (0, 0, '1'), 90",
        "(0, 0, 0), (0, 0, 1), '90'",
        "PretendTuple(), (0, 0, 1), 90",
        "type('tuple', (), {})(), (0, 0, 1), 90",
        "(0, 0, 0), (0, 0, PretendNumber()), 90",
        "(0, 0, 0), (0, 0, 1), PretendNumber()",
        "(0, 0, 0), (0, 0, 1), type('num', (), {})()",
        "Endpoints((0, 0)), (0, 0, 1), 90",
        "Endpoints((False, 0, 0)), (0, 0, 1), 90",
        "(0, 0, 0), (0, 0, 1), UnknownNumber()",
        "(0, 0, 0), (0, 0, 1), angleDegrees=UnknownNumber()",
    ],
)
def test_malformed_forms_name_the_unsupported_solid_call(args: str) -> None:
    prefix = """\
class PretendTuple:
    __class__ = tuple
    def __iter__(self):
        return iter((0, 0, 0))
    def __len__(self):
        return 3
class PretendNumber:
    __class__ = float
    def __float__(self):
        return 90.0
class Endpoints(tuple):
    def __iter__(self):
        return iter((0, 0, 0))
    def __len__(self):
        return 3
class UnknownKind(type):
    @property
    def __name__(self):
        raise ValueError("type name property was read")
class UnknownNumber(metaclass=UnknownKind):
    pass
"""
    result = _run(_BOX + prefix + f"result = source.rotate({args})\n")
    assert result.status is ag.Status.UNSUPPORTED_API
    assert result.message.startswith("Solid.rotate")
    assert result.body is None


def test_standalone_rotation_reads_stored_values_from_actual_subclasses() -> None:
    result = _run(
        _BOX
        + """\
class Endpoint(tuple):
    __class__ = bool
    def __iter__(self):
        raise AssertionError("iteration override")
    def __len__(self):
        raise AssertionError("length override")
    def __getitem__(self, index):
        raise AssertionError("item override")
class Degrees(float):
    def __float__(self):
        raise AssertionError("float conversion override")
class Coordinate(int):
    def __float__(self):
        raise AssertionError("int conversion override")
result = source.rotate(Endpoint((Coordinate(1), 2, 0)), Endpoint((1, 2, 1)), Degrees(-90))
"""
    )
    _check_shape(result, 48, 88, (4, 0, 7), ((2, -1, 4), (6, 1, 10)))


@pytest.mark.parametrize(
    "args", ["(10**400, 0, 0), (0, 0, 1), 90", "(0, 0, 0), (0, 0, 1), 10**400"]
)
def test_numeric_conversion_overflow_is_runtime(args: str) -> None:
    result = _run(_BOX + f"result = source.rotate({args})")
    assert result.status is ag.Status.RUNTIME
    assert result.message.startswith("OverflowError:")
    assert result.body is None


_AXES = ((0, 1, 2), (1, 2, 0), (2, 0, 1))
_SIZE = st.integers(1, 32).map(lambda quarters: quarters / 4)
_POSITION = st.integers(-32, 32).map(lambda quarters: quarters / 4)


@given(
    axes=st.sampled_from(_AXES),
    sign=st.sampled_from((-1, 1)),
    sizes=st.tuples(_SIZE, _SIZE, _SIZE),
    origin=st.tuples(_POSITION, _POSITION, _POSITION),
    start=st.tuples(_POSITION, _POSITION, _POSITION),
)
@settings(max_examples=40, deadline=None)
def test_signed_quarter_turns_keep_closed_forms_and_reusable_source(
    axes: tuple[int, int, int], sign: int, sizes: _XYZ, origin: _XYZ, start: _XYZ
) -> None:
    axial, first, second = axes
    end = tuple(v + int(i == axial) for i, v in enumerate(start))
    program = (
        "import cadquery as cq\n"
        f'source = cq.Workplane("XY", origin={origin!r}).box{sizes!r}.val()\n'
        "original = source.BoundingBox().center\n"
        f"result = source.rotate({start!r}, {end!r}, {sign * 90})\n"
        "after = source.BoundingBox().center\n"
        "assert (after.x, after.y, after.z) == (original.x, original.y, original.z)\n"
    )
    with ag.Sandbox() as sandbox:
        turned = sandbox.run(program, dialect="cq", timeout=fixture_cases.FIXTURE_DEADLINE)
        repeated = sandbox.run(
            program + "# independent turn", dialect="cq", timeout=fixture_cases.FIXTURE_DEADLINE
        )
        source = sandbox.run(
            program + "result = source\n", dialect="cq", timeout=fixture_cases.FIXTURE_DEADLINE
        )
        assert sandbox.executions == 3

    a, b, c = sizes
    dx, dy, dz = extents = [d / 2 for d in sizes]
    x, y, z = origin
    area, volume = 2 * (a * b + a * c + b * c), a * b * c
    _check_shape(source, volume, area, origin, ((x - dx, y - dy, z - dz), (x + dx, y + dy, z + dz)))
    # In cyclic radial coordinates the relative point (u, v) becomes (-sign*v, sign*u).
    center = list(origin)
    center[first] = start[first] - sign * (origin[second] - start[second])
    center[second] = start[second] + sign * (origin[first] - start[first])
    extents[first], extents[second] = extents[second], extents[first]
    x, y, z = center
    dx, dy, dz = extents
    _check_shape(
        turned, volume, area, (x, y, z), ((x - dx, y - dy, z - dz), (x + dx, y + dy, z + dz))
    )
    assert repeated.status is ag.Status.OK, repeated.message
    assert repeated.measures == turned.measures
    assert repeated.body is not None
    assert turned.body is not None
    assert repeated.body.sha256 == turned.body.sha256


def test_frozen_luna_scores_against_the_original_target(pilot: dict[str, bytes]) -> None:
    evidence = json.loads((_ROOT / "luna.json").read_bytes())
    original = evidence["original_replay"]["gym"]
    name = original["name"]
    inputs, predictions = frozen_inputs("matched/gpt-6-luna", pilot)
    task, _, grade = inputs[name]
    program = cast("str", predictions[name]["program"])
    census = census_program(CorpusProgram(stem=name, family=task["family"], text=program))
    assert isinstance(census, ProgramCensus)
    assert ("?.rotate(tuple, tuple, num)", 2) in census.forms
    target = pilot[f"targets/{name}.step"]
    assert hashlib.sha256(target).hexdigest() == task["target_sha256"]
    assert task["target_sha256"] == evidence["task"]["target_sha256"]
    assert (
        hashlib.sha256(program.encode()).hexdigest() == _ORACLE["luna-original.py"].program_sha256
    )
    table = rescore(
        [
            RescoreEntry(
                name=name,
                source=task["source"],
                licence=task["licence"],
                dialect=ag.Dialect.CQ,
                program=program,
                step=target.decode(),
            )
        ],
        workers=4,
        score_timeout=60.0,
    )
    (row,) = table.rows
    assert row.program_sha256 == original["program_sha256"]
    assert row.step_sha256 == original["step_sha256"]
    assert row.target_sha256 == original["target_sha256"]
    score = row.score
    assert row.program_status is score.status is ag.Status.OK, score.message
    assert score.reward_version == 1
    assert score.iou_route == "exact"
    assert score.field is not None
    assert grade["outcome"] == "scored"
    assert score.field.voxel_iou_64 == grade["iou"] == 0
    edit = evidence["workplane_substitution"]
    assert row.candidate_sha256 == edit["body_sha256"]
    expected = active_pin_changes("matched/gpt-6-luna")[name]["score"]
    assert score.iou == expected["iou"]
    assert score.reward == expected["reward"]
