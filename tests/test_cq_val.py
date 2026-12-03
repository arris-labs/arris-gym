"""ADR-0041's locked oracle and frozen prediction controls for Workplane.val."""

from __future__ import annotations

import doctest
import hashlib
import json
import math
from collections import Counter
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import fixture_cases
from arris_gym import ExecResult, Status, cq, run
from arris_gym.cq import _bound_box
from arris_gym.fidelity import (
    BOUNDS_ABS,
    FidelityOutcome,
    OracleReport,
    OracleStatus,
    compare,
    measure_deltas,
    within_tolerance,
)
from benchcad_replay_cases import FIXTURES, frozen_inputs, inputs_hash
from benchcad_replay_cases import pilot as pilot

_ROOT = fixture_cases.ROOT / "workplane-val"
_REGRESSION = fixture_cases.ROOT / "regression"
_CONTROLS = json.loads((_ROOT / "bounds-controls.json").read_bytes())
_PREDICTIONS = list(map(json.loads, (_ROOT / "vision2code.jsonl").read_text().splitlines()))
_SCALE_PLACEMENT = {
    (row["arm"], row["record_id"]): row["stages"]["placement"]["oracle"]
    for row in map(
        json.loads, (_ROOT.parent / "solid-scale" / "vision2code.jsonl").read_text().splitlines()
    )
}
_CLEANUP = json.loads((FIXTURES / "workplane-clean/replay.json").read_bytes())
_PREFIX = "import cadquery as cq\n"
_STOCK = 'cq.Workplane("XY").box(2, 4, 6)'
_DIMENSION = st.integers(1, 24).map(lambda value: value / 4)
_POSITION = st.integers(-20, 20).map(lambda value: value / 4)
_DIMENSIONS = st.tuples(_DIMENSION, _DIMENSION, _DIMENSION)
_PLACEMENT = st.tuples(_POSITION, _POSITION, _POSITION)


def _assert_same_body(first: ExecResult, second: ExecResult) -> None:
    assert first.status is Status.OK, first.message
    assert second.status is Status.OK, second.message
    assert first.body is not None
    assert second.body is not None
    assert first.body.sha256 == second.body.sha256
    assert first.measures == second.measures


@pytest.mark.parametrize(
    ("slug", "solids"),
    [
        ("placed-box", 1),
        ("compound", 2),
        ("curved-bounds", 1),
        ("centered-knob-007888", 1),
        ("centered-knob-008970", 1),
        ("points-with-stock", 0),
    ],
)
def test_oracle_report_matches_its_exact_val_program(slug: str, solids: int) -> None:
    directory = _REGRESSION / f"cq-val-{slug}"
    report = OracleReport.model_validate_json((directory / "oracle.json").read_bytes())
    assert (
        report.program_sha256 == hashlib.sha256((directory / "program.py").read_bytes()).hexdigest()
    )
    if solids == 0:
        assert report.status is OracleStatus.NO_RESULT
        assert report.message == "no shape result: Vector"
    else:
        assert report.status is OracleStatus.OK
        assert report.measures is not None
        assert report.measures.solids == solids


@pytest.mark.parametrize("number", ["007888", "008970"])
def test_sol_prefix_and_bounds_driven_translation_agree_with_oracle(number: str) -> None:
    control = _CONTROLS[f"lobed_knob_{number}_s20260505"]
    directory = _REGRESSION / f"cq-val-centered-knob-{number}"
    program = (directory / "program.py").read_text()
    prefix = program.split("part.val()", 1)[0].rsplit("\n", 1)[0]
    before = run(prefix + "\nresult = part\n", dialect="cq", timeout=fixture_cases.FIXTURE_DEADLINE)
    oracle_before = OracleReport.model_validate(control["oracle_before"])
    assert before.status is Status.OK, before.message
    assert before.program_sha256 == oracle_before.program_sha256
    assert compare(before, oracle_before).outcome is FidelityOutcome.AGREE

    lo, hi = control["arris_tight_bounds"]
    bbox = control["oracle_bounding_box"]
    for found, expected in zip(lo + hi, bbox["min"] + bbox["max"], strict=True):
        assert abs(found - expected) <= BOUNDS_ABS
    shift = tuple(0.5 - (a + b) / 2 for a, b in zip(lo, hi, strict=True))
    assert shift == tuple(control["arris_translation"]) == tuple(control["oracle_translation"])

    moved = run(program, dialect="cq", timeout=fixture_cases.FIXTURE_DEADLINE)
    oracle_moved = OracleReport.model_validate_json((directory / "oracle.json").read_bytes())
    assert moved.status is Status.OK, moved.message
    assert moved.program_sha256 == oracle_moved.program_sha256
    assert moved.measures is not None
    assert oracle_moved.measures is not None
    assert moved.measures.solids == oracle_moved.measures.solids == 1
    assert within_tolerance(measure_deltas(moved.measures, oracle_moved.measures))


def test_next_calls_account_for_every_frozen_val_blocker(pilot: dict[str, bytes]) -> None:
    by_arm = Counter(row["arm"] for row in _PREDICTIONS)
    assert by_arm == {
        arm: count
        for arm, evidence in _CLEANUP.items()
        if (count := evidence["unpaired_upstream_blockers"].get("Workplane.val"))
    }
    assert len({(row["arm"], row["record_id"]) for row in _PREDICTIONS}) == len(_PREDICTIONS)
    assert Counter(row["next"] for row in _PREDICTIONS) == {
        "Solid.scale": 10,
        "Solid.translate": 4,
        None: 2,
    }
    for arm in by_arm:
        inputs, predictions = frozen_inputs(arm, pilot)
        assert inputs_hash(inputs) == _CLEANUP[arm]["inputs_sha256"]
        for row in _PREDICTIONS:
            if row["arm"] != arm:
                continue
            record_id = row["record_id"]
            task, _, grade = inputs[record_id]
            assert grade["outcome"] == "scored"
            assert predictions[record_id]["program_sha256"] == row["program_sha256"]
            assert (task["source"], task["licence"]) == (row["source"], row["licence"])
            if row["next"] is None:
                number = record_id.split("_")[2]
                program = _REGRESSION / f"cq-val-centered-knob-{number}/program.py"
                assert program.read_text() == predictions[record_id]["program"]


@pytest.mark.parametrize(
    "row", _PREDICTIONS, ids=[f"{r['arm']}/{r['record_id']}" for r in _PREDICTIONS]
)
def test_each_frozen_val_blocker_advances_to_the_measured_outcome(
    row: dict[str, Any], pilot: dict[str, bytes]
) -> None:
    _, predictions = frozen_inputs(row["arm"], pilot)
    result = run(
        predictions[row["record_id"]]["program"],
        dialect="cq",
        timeout=fixture_cases.FIXTURE_DEADLINE,
    )
    assert result.program_sha256 == row["program_sha256"]
    placement = _SCALE_PLACEMENT.get((row["arm"], row["record_id"]))
    if row["record_id"] == "phone_stand_010522_s20260505":
        assert (result.status, result.message) == (
            Status.UNSUPPORTED_API,
            "cq.Workplane(obj=Solid)",
        )
    else:
        assert result.status is Status.OK, result.message
        assert result.body is not None
        if placement is not None:
            oracle = OracleReport.model_validate(placement)
            assert result.program_sha256 == oracle.program_sha256
            assert result.measures is not None
            assert oracle.measures is not None
            assert result.measures.solids == oracle.measures.solids
            assert within_tolerance(measure_deltas(result.measures, oracle.measures))


@pytest.mark.parametrize(
    ("slug", "workplane"),
    [
        ("placed-box", "part"),
        ("compound", "left.union(right)"),
        ("curved-bounds", "part"),
    ],
)
def test_result_slots_deliver_val_indistinguishably_from_its_workplane(
    slug: str, workplane: str
) -> None:
    directory = _REGRESSION / f"cq-val-{slug}"
    setup = (directory / "program.py").read_text().replace("result", "selected")
    setup = setup.replace(
        f"selected = {workplane}.val()", f"source = {workplane}\nselected = source.val()"
    )
    expected = json.loads((directory / "expected.json").read_bytes())
    source = run(setup + "result = source\n", dialect="cq")
    assert fixture_cases.check(source, expected) == []
    for ending in (
        "r = selected\n",
        "r = None\nresult = selected\n",
        "r = result = None\nshow_object(None)\nshow_object(selected)\n",
    ):
        delivered = run(setup + ending, dialect="cq")
        _assert_same_body(source, delivered)


@pytest.mark.parametrize(
    "receiver",
    [
        'cq.Workplane("XY")',
        _STOCK + ".transformed()",
        _STOCK + ".pushPoints([(1, 2)])",
        _STOCK + ".transformed().circle(1)",
        _STOCK + ".transformed().sketch().rect(1, 1).finalize()",
        _STOCK + '.faces(">Z")',
        _STOCK + ".edges()",
    ],
)
def test_val_refuses_non_solid_stacks_even_with_ancestor_stock(receiver: str) -> None:
    result = run(f"{_PREFIX}result = {receiver}.val()\n", dialect="cq")
    assert (result.status, result.message) == (
        Status.UNSUPPORTED_API,
        "Workplane.val on a stack without a solid",
    )


@pytest.mark.parametrize(
    ("expression", "message"),
    [
        (_STOCK + ".val(None)", "Workplane.val(none)"),
        (_STOCK + ".val(index=0)", "Workplane.val(index=num)"),
        (_STOCK + ".val().BoundingBox(0.1)", "Solid.BoundingBox(num)"),
        (_STOCK + ".val().BoundingBox(tolerance=0.1)", "Solid.BoundingBox(tolerance=num)"),
        (_STOCK + ".val().BoundingBox().add", "BoundBox.add"),
        ("cq.BoundBox.add", "BoundBox.add"),
        ("cq.BoundBox()", "cq.BoundBox"),
        (_STOCK + f".union({_STOCK}.val())", "Workplane.union(Workplane) with Solid"),
    ],
)
def test_unadmitted_val_and_bounds_forms_end_unsupported(expression: str, message: str) -> None:
    result = run(f"{_PREFIX}result = {expression}\n", dialect="cq")
    assert (result.status, result.message) == (Status.UNSUPPORTED_API, message)


@pytest.mark.parametrize(
    ("code", "message"),
    [
        ("bounds.xmin = 2", "setting BoundBox.xmin"),
        ("del bounds.zlen", "deleting BoundBox.zlen"),
        ("bounds.center.x = 2", "setting Vector.x"),
    ],
)
def test_bounds_and_their_center_are_frozen(code: str, message: str) -> None:
    program = f"{_PREFIX}bounds = {_STOCK}.val().BoundingBox()\n{code}\nresult = {_STOCK}\n"
    result = run(program, dialect="cq")
    assert (result.status, result.message) == (Status.UNSUPPORTED_API, message)


def test_bounds_is_the_exported_value_type_and_its_example_runs() -> None:
    assert doctest.testmod(_bound_box).failed == 0
    bounds = cq.Workplane("XY").box(2, 4, 6).val().BoundingBox()
    assert type(bounds) is cq.BoundBox
    assert type(bounds.center) is cq.Vector
    with pytest.raises(cq.UnsupportedApi, match=r"^cq\.BoundBox$"):
        cq.BoundBox()


@settings(max_examples=30, deadline=None)
@given(_DIMENSIONS, _PLACEMENT)
def test_placed_box_bounds_and_center_match_the_construction_through_val(
    dimensions: tuple[float, float, float], origin: tuple[float, float, float]
) -> None:
    width, length, height = dimensions
    # Local X, Y, Z on YZ map to world Y, Z, X.
    lengths = (height, width, length)
    lower = tuple(at - extent / 2 for at, extent in zip(origin, lengths, strict=True))
    upper = tuple(at + extent / 2 for at, extent in zip(origin, lengths, strict=True))
    expected = (*lower, *upper, *lengths, *origin)
    setup = f'{_PREFIX}part = cq.Workplane("YZ", origin={origin}).box{dimensions}\n'
    source = run(setup + "result = part\n", dialect="cq")
    selected = run(
        setup
        + f"""result = part.val()
bounds = result.BoundingBox()
assert type(bounds) is cq.BoundBox
assert type(bounds.center) is cq.Vector
actual = (
    bounds.xmin, bounds.ymin, bounds.zmin,
    bounds.xmax, bounds.ymax, bounds.zmax,
    bounds.xlen, bounds.ylen, bounds.zlen,
    bounds.center.x, bounds.center.y, bounds.center.z,
)
assert all(abs(a - b) <= {BOUNDS_ABS!r} for a, b in zip(actual, {expected!r}, strict=True))
""",
        dialect="cq",
    )
    _assert_same_body(source, selected)
    assert selected.measures is not None
    assert fixture_cases.close(selected.measures.volume, math.prod(dimensions))
    assert selected.measures.solids == 1


@settings(max_examples=30, deadline=None)
@given(_DIMENSIONS, _PLACEMENT)
def test_placed_box_cut_accepts_the_workplane_or_its_val(
    dimensions: tuple[float, float, float], origin: tuple[float, float, float]
) -> None:
    a, b, depth = dimensions
    setup = (
        f'{_PREFIX}wp = cq.Workplane("XY", origin={origin})\n'
        f"stock = wp.box{dimensions}\n"
        f"tool = wp.box({a / 2}, {b / 2}, {depth + 2})\n"
    )
    workplane = run(setup + "result = stock.cut(tool)\n", dialect="cq")
    value = run(setup + "result = stock.cut(tool.val())\n", dialect="cq")
    _assert_same_body(workplane, value)
    assert value.measures is not None
    assert fixture_cases.close(value.measures.volume, 3 * math.prod(dimensions) / 4)
    assert value.measures.genus == 1


def test_cut_with_val_preserves_the_tool_seam_for_chamfer() -> None:
    setup = (
        f'{_PREFIX}stock = cq.Workplane("XY").cylinder(4, 3)\n'
        'tool = cq.Workplane("XY", origin=(0.5, 0, 0)).cylinder(6, 1)\n'
    )
    # Ranking the rims depends on knowing where both cylindrical seams lie.
    workplane = run(setup + 'result = stock.cut(tool).edges("<X").chamfer(0.1)\n', dialect="cq")
    value = run(setup + 'result = stock.cut(tool.val()).edges("<X").chamfer(0.1)\n', dialect="cq")
    _assert_same_body(workplane, value)


def test_cut_with_a_compound_val_uses_both_pieces() -> None:
    setup = (
        f'{_PREFIX}wp = cq.Workplane("XY")\n'
        "stock = wp.box(6, 4, 2)\n"
        "left = wp.box(1, 1, 4).translate((-1.5, 0, 0))\n"
        "right = wp.box(1, 1, 4).translate((1.5, 0, 0))\n"
        "tool = left.union(right)\n"
    )
    workplane = run(setup + "result = stock.cut(tool)\n", dialect="cq")
    value = run(setup + "result = stock.cut(tool.val())\n", dialect="cq")
    _assert_same_body(workplane, value)
    assert value.measures is not None
    assert fixture_cases.close(value.measures.volume, 44)
    assert value.measures.genus == 2
