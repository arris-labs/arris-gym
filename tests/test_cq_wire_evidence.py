"""Hold the measured wire and box controls to closed forms and edited programs."""

import hashlib
import json
from pathlib import Path

import pytest

from arris_gym import Sandbox, Status
from arris_gym.fidelity import OracleReport, OracleStatus
from arris_gym.fidelity._agreement import figures_agree
from arris_gym.fidelity._oracle import OracleMeasures
from arris_gym.sandbox import Measures

ROOT = Path(__file__).parent / "fixtures" / "cq-wire"
BOUNDARIES = {
    row["probe"]: row
    for row in map(json.loads, (ROOT / "boundaries.jsonl").read_text().splitlines())
}
STAGES = {
    (row["model"], row["stage"]): row
    for row in map(json.loads, (ROOT / "stages.jsonl").read_text().splitlines())
}


@pytest.mark.parametrize(
    ("name", "reference_suffix", "native_suffix", "closed_form"),
    [
        (
            "rectangle-negative",
            "extrude",
            "native-extrude",
            OracleMeasures(
                volume=24,
                area=52,
                centroid=(1.5, 4, 2),
                bounds=((0, 3, 0), (3, 5, 4)),
                faces=6,
                solids=1,
            ),
        ),
        (
            "rectangle-reversed",
            "extrude",
            "native-extrude",
            OracleMeasures(
                volume=24,
                area=52,
                centroid=(1.5, 4, 2),
                bounds=((0, 3, 0), (3, 5, 4)),
                faces=6,
                solids=1,
            ),
        ),
        (
            "rectangle-positive",
            "extrude",
            "native-extrude",
            OracleMeasures(
                volume=24,
                area=52,
                centroid=(1.5, 6, 2),
                bounds=((0, 5, 0), (3, 7, 4)),
                faces=6,
                solids=1,
            ),
        ),
        (
            "concave",
            "extrude",
            "native-extrude",
            OracleMeasures(
                volume=12,
                area=40,
                centroid=(1, 4, 1.5),
                bounds=((0, 3, 0), (3, 5, 4)),
                faces=8,
                solids=1,
            ),
        ),
        (
            "box-positive",
            "make-box",
            "native-box",
            OracleMeasures(
                volume=24,
                area=52,
                centroid=(-2, 6.5, 9),
                bounds=((-3, 5, 7), (-1, 8, 11)),
                faces=6,
                solids=1,
            ),
        ),
    ],
)
def test_boundary_measures_have_closed_forms(
    name: str, reference_suffix: str, native_suffix: str, closed_form: OracleMeasures
) -> None:
    report = OracleReport.model_validate(BOUNDARIES[f"{name}.{reference_suffix}"]["oracle"])
    native = BOUNDARIES[f"{name}.{native_suffix}"]["gym"]
    assert report.status is OracleStatus.OK
    assert native["status"] == Status.OK.value
    assert report.measures is not None
    for measures in (report.measures, Measures.model_validate(native["measures"])):
        assert figures_agree(measures, closed_form)
        assert measures.solids == closed_form.solids
        assert measures.faces == closed_form.faces


@pytest.mark.parametrize(("label", "model"), [("astra", "gpt-6.2-astra"), ("luna", "gpt-6-luna")])
def test_edited_workplane_control_matches_original_oracle(label: str, model: str) -> None:
    program = (ROOT / f"{label}-workplane.py").read_text()
    edited = STAGES[model, "workplane"]
    original = OracleReport.model_validate(STAGES[model, "original"]["oracle"])
    assert hashlib.sha256(program.encode()).hexdigest() == edited["gym"]["program_sha256"]
    assert original.status is OracleStatus.OK
    assert original.measures is not None
    with Sandbox() as sandbox:
        result = sandbox.run(program, dialect="cq", timeout=5)
    assert result.status is Status.OK
    assert result.measures is not None
    assert figures_agree(result.measures, original.measures)
    assert result.measures.solids == original.measures.solids == 1
    assert result.measures.faces == original.measures.faces
