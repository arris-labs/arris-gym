"""Constructed controls for the transient solid fuse probe."""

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

ROOT = Path(__file__).parent / "fixtures" / "solid-fuse"
NATIVE_HOOKS = (ROOT / "native.py").read_text() + "\n"


class Control(BaseModel):
    """One constructed program and its locked oracle report."""

    stage: str
    program: str
    oracle: OracleReport


CONTROLS = {
    row["stage"]: Control.model_validate(row)
    for row in map(json.loads, (ROOT / "stages.jsonl").read_text().splitlines())
    if row["record_id"] == "constructed"
}
# Oracle geometry at the reach of the revolve profile is exercised by strict
# regressions, with their own smaller arris programs and closed forms.
KERNEL_REGRESSIONS = {"minimum-height", "minimum-radius", "thin-profile"}


@pytest.mark.parametrize("stage", sorted(CONTROLS.keys() - KERNEL_REGRESSIONS))
def test_probe_control_matches_recorded_oracle(stage: str) -> None:
    control = CONTROLS[stage]
    local = run(NATIVE_HOOKS + control.program, dialect="cq")
    oracle = control.oracle
    if not stage.startswith("seam-centre-"):
        assert oracle.program_sha256 == hashlib.sha256(control.program.encode()).hexdigest()
    if oracle.status is OracleStatus.RUNTIME:
        assert local.status is Status.RUNTIME
        if stage == "fused-cylinder-seam":
            end = "There are no suitable edges for chamfer or fillet"
            assert local.message.endswith(end)
            assert oracle.message.endswith(end)
        return
    assert oracle.status is OracleStatus.OK
    assert local.status is Status.OK, local.message
    assert local.measures is not None
    assert oracle.measures is not None
    assert local.measures.solids == oracle.measures.solids
    assert within_tolerance(measure_deltas(local.measures, oracle.measures))


@pytest.mark.parametrize("axis", ["x", "negative-x", "y", "negative-y"])
@pytest.mark.parametrize(
    ("stage", "volume_in_pi", "area_in_pi"),
    [("frustum", 7, 5 + 3 * math.sqrt(10)), ("binary", 9, 9 + 3 * math.sqrt(10))],
)
def test_axial_frustum_and_fused_cylinder_closed_form(
    axis: str, stage: str, volume_in_pi: float, area_in_pi: float
) -> None:
    control = CONTROLS[f"{stage}-{axis}"]
    result = run(NATIVE_HOOKS + control.program, dialect="cq")
    assert result.measures is not None
    assert control.oracle.measures is not None
    for measures in (result.measures, control.oracle.measures):
        assert measures.solids == 1
        assert measures.volume == pytest.approx(volume_in_pi * math.pi, rel=VOLUME_REL)
        assert measures.area == pytest.approx(area_in_pi * math.pi, rel=AREA_REL)


@pytest.mark.parametrize(("arity", "volume_in_pi"), [("binary", 9), ("multi", 15)])
def test_disjoint_fuse_controls_keep_two_solids(arity: str, volume_in_pi: int) -> None:
    control = CONTROLS[f"{arity}-disjoint"]
    result = run(NATIVE_HOOKS + control.program, dialect="cq")
    assert result.measures is not None
    assert control.oracle.measures is not None
    for measures in (result.measures, control.oracle.measures):
        assert measures.solids == 2
        assert measures.volume == pytest.approx(volume_in_pi * math.pi, rel=VOLUME_REL)


def test_fused_tool_seam_requires_the_cylinder_record() -> None:
    without_records = """
def _with_boolean_seams(source, tools, result):
    return cq.Solid._from_solid(result, (), standalone_cylinder=True)
"""
    program = CONTROLS["fused-cylinder-seam"].program
    result = run(NATIVE_HOOKS + without_records + program, dialect="cq")
    assert result.status is Status.UNSUPPORTED_API
    assert result.message.startswith("Workplane.edges('<X')")
