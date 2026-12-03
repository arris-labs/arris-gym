"""ADR-0042's native scale controls on the pinned wheel and the locked oracle."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import fixture_cases
from arris_gym import Measures, Status, run
from arris_gym.fidelity import (
    BOUNDS_ABS,
    FidelityOutcome,
    OracleReport,
    OracleStatus,
    compare,
    measure_deltas,
    within_tolerance,
)
from benchcad_replay_cases import frozen_inputs
from benchcad_replay_cases import pilot as pilot

_ROOT = fixture_cases.ROOT / "solid-scale"
_NATIVE = (_ROOT / "native.py").read_text()
_CONTROLS = list(map(json.loads, (_ROOT / "oracle.jsonl").read_text().splitlines()))
_VISION = list(map(json.loads, (_ROOT / "vision2code.jsonl").read_text().splitlines()))
_FACTORS = json.loads((_ROOT / "factors.json").read_text())


@pytest.mark.parametrize("row", _CONTROLS, ids=[Path(row["path"]).parent.name for row in _CONTROLS])
def test_native_scale_control_agrees_with_its_locked_oracle(row: dict[str, Any]) -> None:
    report = OracleReport.model_validate(row["report"])
    path = _ROOT.parent / "regression" / Path(row["path"]).parent.name / "program.py"
    program = path.read_text()
    assert report.program_sha256 == hashlib.sha256(program.encode()).hexdigest()
    result = run(
        "_inspect_stage = None\n" + _NATIVE + "\n" + program,
        dialect="cq",
        timeout=fixture_cases.FIXTURE_DEADLINE,
    )
    expected = json.loads(path.with_name("expected.json").read_text())
    assert fixture_cases.check(result, expected) == []
    assert compare(result, report).outcome is FidelityOutcome.AGREE


def test_native_scale_preserves_source_body_and_maps_provenance() -> None:
    result = run((_ROOT / "provenance.py").read_text(), dialect="arris")
    assert result.status is Status.OK, result.message
    assert result.measures is not None
    assert fixture_cases.close(result.measures.volume, 384)


def test_scale_stage_reports_cover_the_fourteen_frozen_blockers(pilot: dict[str, bytes]) -> None:
    historical = map(
        json.loads,
        (_ROOT.parent / "workplane-val" / "vision2code.jsonl").read_text().splitlines(),
    )
    stages = ("before_scale", "scale", "placement")
    assert [{key: value for key, value in row.items() if key != "stages"} for row in _VISION] == [
        row for row in historical if row["next"] in ("Solid.scale", "Solid.translate")
    ]
    arms = {arm: frozen_inputs(arm, pilot) for arm in sorted({row["arm"] for row in _VISION})}
    for row in _VISION:
        inputs, predictions = arms[row["arm"]]
        record_id = row["record_id"]
        task, _, grade = inputs[record_id]
        assert grade["outcome"] == "scored"
        assert predictions[record_id]["program_sha256"] == row["program_sha256"]
        assert (task["source"], task["licence"]) == (row["source"], row["licence"])
        assert row["stages"]["placement"]["oracle"]["program_sha256"] == row["program_sha256"]
        for stage in stages:
            evidence = row["stages"][stage]
            assert evidence["gym"]["status"] == "ok"
            assert evidence["gym"]["versions"]["arris"] == "0.13.0"
            actual = Measures.model_validate(evidence["gym"]["measures"])
            oracle = OracleReport.model_validate(evidence["oracle"])
            assert oracle.status is OracleStatus.OK
            assert oracle.measures is not None
            assert actual.solids == oracle.measures.solids == 1
            assert within_tolerance(measure_deltas(actual, oracle.measures))
            assert actual.faces == row["stages"]["before_scale"]["gym"]["measures"]["faces"]
            assert (
                oracle.measures.faces
                == row["stages"]["before_scale"]["oracle"]["measures"]["faces"]
            )


@pytest.mark.parametrize("case", _FACTORS, ids=[case["name"] for case in _FACTORS])
def test_native_factor_boundaries_keep_kernel_status_and_words(case: dict[str, Any]) -> None:
    report = OracleReport.model_validate(case["oracle"])
    assert report.program_sha256 == hashlib.sha256(case["oracle_program"].encode()).hexdigest()
    result = run(case["native_program"], dialect="arris")
    assert (
        result.model_dump(mode="json", include={"status", "message", "refusal", "program_sha256"})
        == case["native"]
    )


_LIFTED_CONTROLS = [
    row for row in _CONTROLS if Path(row["path"]).parent.name != "cq-scale-wrap-and-translate"
]
_DIMENSION = st.integers(1, 24).map(lambda value: value / 4)
_POSITION = st.integers(-20, 20).map(lambda value: value / 4)
_DIMENSIONS = st.tuples(_DIMENSION, _DIMENSION, _DIMENSION)
_PLACEMENT = st.tuples(_POSITION, _POSITION, _POSITION)
_FACTOR = st.integers(1, 16).map(lambda value: value / 4)
_PREFIX = "import cadquery as cq\n"


@pytest.mark.parametrize(
    "row", _LIFTED_CONTROLS, ids=[Path(row["path"]).parent.name for row in _LIFTED_CONTROLS]
)
def test_live_scale_control_agrees_with_its_locked_oracle(row: dict[str, Any]) -> None:
    report = OracleReport.model_validate(row["report"])
    path = _ROOT.parent / "regression" / Path(row["path"]).parent.name / "program.py"
    result = run(path.read_text(), dialect="cq", timeout=fixture_cases.FIXTURE_DEADLINE)
    assert result.program_sha256 == report.program_sha256
    assert compare(result, report).outcome is FidelityOutcome.AGREE


@pytest.mark.parametrize("case", _FACTORS, ids=[case["name"] for case in _FACTORS])
def test_live_scale_preserves_factor_boundary_status_and_words(case: dict[str, Any]) -> None:
    program = case["oracle_program"].removesuffix("result.Volume()\n")
    result = run(program, dialect="cq")
    expected = case["native"]
    assert result.model_dump(mode="json", include={"status", "message", "refusal"}) == {
        key: expected[key] for key in ("status", "message", "refusal")
    }


@pytest.mark.parametrize(
    ("arguments", "form"),
    [
        ("", ""),
        ("True", "bool"),
        ("None", "none"),
        ('"2"', "str"),
        ("(2, 2, 2)", "tuple"),
        ("cq.Vector(2, 2, 2)", "call"),
        ("factor=2", "factor=num"),
        ("2, (0, 0, 0)", "num, tuple"),
    ],
)
def test_scale_refuses_other_argument_forms(arguments: str, form: str) -> None:
    result = run(
        f'{_PREFIX}result = cq.Workplane("XY").box(2, 4, 6).val().scale({arguments})', dialect="cq"
    )
    assert (result.status, result.message) == (Status.UNSUPPORTED_API, f"Solid.scale({form})")


@settings(max_examples=30, deadline=None)
@given(_DIMENSIONS, _PLACEMENT, _FACTOR)
def test_scale_copies_placed_boxes_with_scaled_bounds_and_measures(
    dimensions: tuple[float, float, float], origin: tuple[float, float, float], factor: float
) -> None:
    width, length, height = dimensions
    setup = f'{_PREFIX}source = cq.Workplane("XY", origin={origin}).box{dimensions}.val()\n'
    baseline = run(setup + "result = source\n", dialect="cq")
    assert baseline.status is Status.OK, baseline.message
    assert baseline.body is not None
    for scale in (1, factor):
        lower = tuple((at - size / 2) * scale for at, size in zip(origin, dimensions, strict=True))
        upper = tuple((at + size / 2) * scale for at, size in zip(origin, dimensions, strict=True))
        centroid = tuple(at * scale for at in origin)
        transform = (
            setup
            + f"""scaled = source.scale({scale})
assert scaled is not source
bounds = scaled.BoundingBox()
actual = (bounds.xmin, bounds.ymin, bounds.zmin, bounds.xmax, bounds.ymax, bounds.zmax)
assert all(abs(a - b) <= {BOUNDS_ABS!r} for a, b in zip(actual, {lower + upper!r}, strict=True))
"""
        )
        scaled = run(transform + "result = scaled\n", dialect="cq")
        assert (
            fixture_cases.check(
                scaled,
                {
                    "dialect": "cq",
                    "status": "ok",
                    "measures": {
                        "volume": math.prod(dimensions) * scale**3,
                        "area": 2 * (width * length + width * height + length * height) * scale**2,
                        "centroid": centroid,
                        "bounds": (lower, upper),
                        "solids": 1,
                        "shells": 1,
                        "genus": 0,
                    },
                },
            )
            == []
        )
        reused = run(transform + "result = source\n", dialect="cq")
        assert reused.status is Status.OK, reused.message
        assert reused.body is not None
        assert reused.body.sha256 == baseline.body.sha256
        assert reused.measures == baseline.measures


def test_scaled_factory_cylinder_keeps_tight_measures_and_source_result() -> None:
    setup = (
        _PREFIX
        + """source = cq.Solid.makeCylinder(1, 6, cq.Vector(1, 1, 3))
scaled = source.scale(2)
"""
    )
    result = run(setup + "r = source\nresult = scaled\n", dialect="cq")
    assert (
        fixture_cases.check(
            result,
            {
                "dialect": "cq",
                "status": "ok",
                "measures": {
                    "volume": 48 * math.pi,
                    "area": 56 * math.pi,
                    "centroid": (2, 2, 12),
                    "bounds": ((0, 0, 6), (4, 4, 18)),
                    "genus": 0,
                    "shells": 1,
                },
            },
        )
        == []
    )
    source = run(setup + "result = scaled\nshow_object(source)\n", dialect="cq")
    assert (
        fixture_cases.check(
            source,
            {
                "dialect": "cq",
                "status": "ok",
                "measures": {
                    "volume": 6 * math.pi,
                    "area": 14 * math.pi,
                    "centroid": (1, 1, 6),
                    "bounds": ((0, 0, 3), (2, 2, 9)),
                    "genus": 0,
                    "shells": 1,
                },
            },
        )
        == []
    )


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ("", "Solid.translate()"),
        ("None", "Solid.translate(none)"),
        ("[1, 2, 3]", "Solid.translate(list)"),
        ("vec=(1, 2, 3)", "Solid.translate(vec=tuple)"),
        ("(1, 2)", "Solid.translate requires a Vector or tuple of 3 numbers, got 2 numbers"),
        (
            "(1, 2, False)",
            "Solid.translate requires a Vector or tuple of 3 numbers, got tuple of non-numbers",
        ),
        (
            'cq.Workplane("XY")',
            "Solid.translate requires a Vector or tuple of 3 numbers, got call",
        ),
    ],
)
def test_solid_translate_refuses_other_argument_forms(arguments: str, message: str) -> None:
    result = run(
        f'{_PREFIX}result = cq.Workplane("XY").box(2, 4, 6).val().translate({arguments})',
        dialect="cq",
    )
    assert (result.status, result.message) == (Status.UNSUPPORTED_API, message)


@settings(max_examples=30, deadline=None)
@given(_PLACEMENT, _FACTOR)
def test_copy_translation_centers_a_cylinder_before_or_after_scale(
    origin: tuple[float, float, float], factor: float
) -> None:
    radius, height = 0.5, 20
    x, y, z = origin
    setup = f"""{_PREFIX}source = cq.Solid.makeCylinder(
    {radius}, {height}, cq.Vector{x, y, z - height / 2}
)
"""
    centered_direction = (
        setup
        + f"""
center = source.BoundingBox().center
direction = -center
assert (direction.x, direction.y, direction.z) == (-center.x, -center.y, -center.z)
assert (center.x, center.y, center.z) == {origin}
"""
    )
    vector = run(centered_direction + "result = source.translate(direction)", dialect="cq")
    as_tuple = run(
        centered_direction + "result = source.translate((direction.x, direction.y, direction.z))",
        dialect="cq",
    )
    transform = (
        centered_direction
        + f"""
vector_moved = source.translate(direction)
assert vector_moved is not source
before_scale = vector_moved.scale({factor})
scaled = source.scale({factor})
after_scale = scaled.translate(-scaled.BoundingBox().center)
"""
    )
    assert vector.status is Status.OK, vector.message
    assert as_tuple.status is Status.OK, as_tuple.message
    assert vector.body is not None
    assert vector.body == as_tuple.body
    assert vector.measures == as_tuple.measures
    prior = run(setup + "result = source\n", dialect="cq")
    reused = run(transform + "result = before_scale\nshow_object(source)\n", dialect="cq")
    assert prior.status is Status.OK, prior.message
    assert reused.status is Status.OK, reused.message
    assert prior.body is not None
    assert prior.body == reused.body
    assert prior.measures == reused.measures

    scaled_radius, scaled_half_height = radius * factor, height * factor / 2
    for name in ("before_scale", "after_scale"):
        centered = run(transform + f"result = {name}\n", dialect="cq")
        assert centered.status is Status.OK, centered.message
        assert centered.measures is not None
        bounds = centered.measures.bounds
        for sign, corner in zip((-1, 1), bounds, strict=True):
            expected = (sign * scaled_radius, sign * scaled_radius, sign * scaled_half_height)
            assert all(
                abs(found - want) <= BOUNDS_ABS
                for found, want in zip(corner, expected, strict=True)
            )
        assert centered.measures.centroid == pytest.approx((0, 0, 0), abs=BOUNDS_ABS)

        cut = run(
            transform + f'result = cq.Workplane("XY").box(8, 8, 4).cut({name})\n',
            dialect="cq",
        )
        assert cut.status is Status.OK, cut.message
        assert cut.measures is not None
        assert cut.measures.genus == 1
        assert fixture_cases.close(cut.measures.volume, 256 - 4 * math.pi * scaled_radius**2)

    cut_with_source = run(
        transform + f'result = cq.Workplane("XY", origin={origin}).box(8, 8, 4).cut(source)\n',
        dialect="cq",
    )
    assert cut_with_source.status is Status.OK, cut_with_source.message
    assert cut_with_source.measures is not None
    assert cut_with_source.measures.genus == 1
    assert fixture_cases.close(cut_with_source.measures.volume, 256 - 4 * math.pi * radius**2)
