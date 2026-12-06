"""Constructed standalone cut and cleanup controls against the locked oracle."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import pytest
from pydantic import BaseModel

from arris_gym import Status, run
from arris_gym.fidelity import OracleReport, OracleStatus
from arris_gym.fidelity._agreement import AREA_REL, VOLUME_REL, measure_deltas, within_tolerance

ROOT = Path(__file__).parent / "fixtures" / "solid-cut"


class RecordedOutcome(BaseModel):
    """The recorded Gym status and message for a control."""

    status: Status
    message: str


class Control(BaseModel):
    """The program text of a constructed control and its recorded oracle report."""

    stage: str
    program: str
    oracle: OracleReport
    gym: RecordedOutcome


CONTROLS = {
    row["stage"]: Control.model_validate(row)
    for row in map(json.loads, (ROOT / "stages.jsonl").read_text().splitlines())
    if row["record_id"] == "constructed"
}


@pytest.mark.parametrize(
    "stage",
    [
        "through-bore",
        "split-box",
        "disjoint",
        "split-side-raw",
        "split-side-clean",
        "split-side-parallel",
        "split-side-moved",
        "split-side-scaled",
        "split-side-reclean",
    ],
)
def test_successful_controls_agree_with_the_oracle(stage: str) -> None:
    control = CONTROLS[stage]
    result = run(control.program, dialect="cq")
    assert control.oracle.program_sha256 == hashlib.sha256(control.program.encode()).hexdigest()
    assert result.status is Status.OK, result.message
    assert control.oracle.status is OracleStatus.OK
    assert result.measures is not None
    assert control.oracle.measures is not None
    assert result.measures.solids == control.oracle.measures.solids
    assert within_tolerance(measure_deltas(result.measures, control.oracle.measures))


@pytest.mark.parametrize(
    ("stage", "volume", "area", "solids", "genus"),
    [
        ("through-bore", 64 - 4 * math.pi, 96 + 6 * math.pi, 1, 1),
        ("split-box", 16, 48, 2, 0),
        ("disjoint", 64, 96, 1, 0),
    ],
)
def test_binary_cut_closed_forms(
    stage: str, volume: float, area: float, solids: int, genus: int
) -> None:
    control = CONTROLS[stage]
    result = run(control.program, dialect="cq")
    assert result.measures is not None
    assert control.oracle.measures is not None
    assert result.measures.genus == genus
    for measures in (result.measures, control.oracle.measures):
        assert measures.solids == solids
        assert measures.volume == pytest.approx(volume, rel=VOLUME_REL)
        assert measures.area == pytest.approx(area, rel=AREA_REL)


def test_cut_of_all_material_keeps_the_kernel_refusal() -> None:
    control = CONTROLS["complete-removal"]
    result = run(control.program, dialect="cq")
    assert result.status is Status.ARRIS_REFUSAL
    assert result.refusal is not None
    assert result.refusal.kind == "OpDegenerateError"
    assert result.refusal.message == result.message
    assert result.message == "degenerate result: the result has no material (+b0, +b1)"
    assert result.body is None


def test_cleanup_preserves_the_body_while_the_oracle_merges_split_faces() -> None:
    raw, cleaned = (CONTROLS[f"split-side-{stage}"] for stage in ("raw", "clean"))
    before = run(raw.program, dialect="cq")
    after = run(cleaned.program, dialect="cq")
    assert before.body is not None
    assert after.body is not None
    assert before.body.sha256 == after.body.sha256
    assert before.measures == after.measures
    assert raw.oracle.measures is not None
    assert cleaned.oracle.measures is not None
    assert raw.oracle.measures.faces == 5
    assert cleaned.oracle.measures.faces == 4


@pytest.mark.parametrize(
    "stage",
    ["split-side-original", "split-side-new-cut", "split-side-rim", "split-side-unfiltered"],
)
def test_cleanup_limits_selection_to_the_cleaned_body_and_resolvable_edges(stage: str) -> None:
    control = CONTROLS[stage]
    result = run(control.program, dialect="cq")
    assert result.status is control.gym.status
    assert result.message == control.gym.message
    assert result.body is None


def test_wrapped_cleanup_uses_workplane_clean_selection() -> None:
    program = CONTROLS["split-side-parallel"].program
    workplane_clean = program.replace(
        "cq.Workplane(obj=base.clean())", "cq.Workplane(obj=base).clean()"
    )
    assert workplane_clean != program
    wrapped = run(program, dialect="cq")
    cleaned = run(workplane_clean, dialect="cq")
    assert wrapped.status is cleaned.status is Status.OK
    assert wrapped.body is not None
    assert cleaned.body is not None
    assert wrapped.body.sha256 == cleaned.body.sha256


def test_cleanup_retains_the_placed_tool_seam() -> None:
    control = CONTROLS["placed-seam"]
    result = run(control.program, dialect="cq")
    without_records = control.program.replace(
        "result = cq.Workplane(obj=stock.cut(tool).clean())",
        "cleaned = stock.cut(tool).clean()\n"
        'object.__setattr__(cleaned, "_seams", None)\n'
        "result = cq.Workplane(obj=cleaned)",
    )
    assert without_records != control.program
    missing = run(without_records, dialect="cq")
    assert result.status is Status.RUNTIME
    assert control.oracle.status is OracleStatus.RUNTIME
    assert result.message.endswith("There are no suitable edges for chamfer or fillet")
    assert control.oracle.message.endswith("There are no suitable edges for chamfer or fillet")
    assert missing.status is Status.UNSUPPORTED_API
    assert missing.message.startswith("Workplane.edges('<X')")
