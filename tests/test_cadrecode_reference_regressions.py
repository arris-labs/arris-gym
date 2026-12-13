"""Reduced CAD-Recode STEP controls for contact classification and checked readback."""

from __future__ import annotations

import gzip
from pathlib import Path

import pytest

from arris_gym import Status, read_target
from arris_gym.fidelity import (
    FidelityOutcome,
    FidelityRow,
    OracleReport,
    OracleStatus,
    measure_deltas,
    within_tolerance,
)
from arris_gym.sandbox._target import step_sha256

_REGRESSION = Path(__file__).parent / "fixtures" / "regression"


def _read_step(target: Path, solids: int) -> tuple[str, OracleReport]:
    step = gzip.decompress((target / "target.step.gz").read_bytes()).decode("ascii")
    oracle = OracleReport.model_validate_json((target / "oracle.json").read_bytes())
    if (
        oracle.status is not OracleStatus.OK
        or oracle.step_sha256 != step_sha256(step)
        or oracle.measures is None
        or oracle.measures.solids != solids
    ):
        pytest.fail(f"{target.name}: the reduced STEP differs from its checked oracle export")
    return step, oracle


@pytest.mark.parametrize("case", ["arc-cut", "cylinder-in-ring"])
@pytest.mark.xfail(
    reason="the native pair query refuses before reporting that the STEP solids touch",
    raises=AssertionError,
    strict=True,
)
def test_cadrecode_touching_pair_has_a_contact_classification(case: str) -> None:
    step, _ = _read_step(_REGRESSION / "cadrecode-compound-contact" / case, 2)
    result = read_target(step)
    assert result.status is Status.RUNTIME, result.message
    assert result.message == "the STEP solids at indices 0 and 1 are touching; they must be apart"


@pytest.mark.parametrize("case", ["arc-profile", "tangent-join"])
@pytest.mark.xfail(
    reason="STEP import opens a face loop on a solid whose program agrees with the oracle",
    raises=AssertionError,
    strict=True,
)
def test_cadrecode_step_preserves_agreeing_single_solid(case: str) -> None:
    target = _REGRESSION / "cadrecode-step-open-loops" / case
    step, oracle = _read_step(target, 1)
    fidelity = FidelityRow.model_validate_json((target / "fidelity.json").read_bytes())
    if (fidelity.outcome, fidelity.program_sha256) != (
        FidelityOutcome.AGREE,
        oracle.program_sha256,
    ):
        pytest.fail(f"{case}: the reduced program does not have matching agreement evidence")
    result = read_target(step)
    assert result.status is Status.OK, result.message
    assert result.measures is not None
    assert result.measures.solids == 1
    assert oracle.measures is not None
    assert within_tolerance(measure_deltas(result.measures, oracle.measures))
