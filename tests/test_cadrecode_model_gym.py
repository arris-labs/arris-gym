"""Gym replay of frozen prediction bytes and their checked world placement."""

from __future__ import annotations

import base64
import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import arris
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import cadrecode_model as model
import cadrecode_references as references
from _cadrecode_capture import Stage
from _cadrecode_sampling import CadrilleCloudRecipe, CloudTransform
from arris_gym.fidelity._agreement import BOUNDS_ABS
from arris_gym.reward import IouRoute
from arris_gym.sandbox import Sandbox, Status
from arris_gym.sandbox._target import step_sha256

_FIXTURES = Path(__file__).parent / "fixtures"
_BUNDLE = _FIXTURES / "cadrecode-references"
_C2 = _FIXTURES / "c2" / "cadrecode"
_CADRILLE_BOX = _FIXTURES / "cadrille" / "frames" / "displaced-box"
_BOX = "import cadquery as cq\nr = cq.Solid.makeBox(100, 48, 32, cq.Vector(-50, -24, -16))"
_CENTER = (17.0, -19.0, 23.0)
_LO = (10.75, -22.0, 21.0)
_HI = (23.25, -16.0, 25.0)
_SCALE = 0.16  # 2 cloud units / 12.5 world mm; 50 generated units per cloud unit


@dataclass(frozen=True)
class _Case:
    bundle: Path
    c2: references.C2Reference
    capture: references.CaptureRecord

    def run(
        self, sandbox: Sandbox, program: str | None, *, recipe: CadrilleCloudRecipe | None = None
    ) -> model._GymGrade:
        cloud = self.capture.cloud.payload
        assert cloud is not None
        data = program.encode() if program is not None else None
        prediction = model.Prediction(
            input=model._Input(
                stem=self.capture.stem,
                cloud_sha256=cloud.artifact.sha256,
                transform=cloud.transform,
            ),
            status="ok" if data is not None else "empty",
            attempts=1,
            program=base64.b64encode(data) if data is not None else None,
            program_sha256=references._sha(data) if data is not None else None,
        )
        inputs = (sandbox, self.bundle.resolve(), self.c2, self.capture, prediction)
        if recipe is not None:
            return model.grade_verified_gym_prediction(*inputs, cloud_recipe=recipe)
        return model._grade_gym_row(*inputs)


@pytest.fixture(scope="module")
def sandbox() -> Iterator[Sandbox]:
    with Sandbox() as worker:
        yield worker


@pytest.fixture(scope="module")
def validation_cases() -> dict[str, _Case]:
    c2 = references.read_c2(_C2)
    captures = references._read_manifest(_BUNDLE, c2)
    return {stem: _Case(_BUNDLE, c2[stem], captures[stem]) for stem in ("10", "380", "983", "986")}


@pytest.fixture(scope="module")
def world_box(
    tmp_path_factory: pytest.TempPathFactory, validation_cases: dict[str, _Case]
) -> _Case:
    transform = CloudTransform(center_mm=_CENTER, cloud_units_per_mm=_SCALE)
    return _box_case(
        validation_cases["10"], tmp_path_factory.mktemp("cadrecode-world-box"), _LO, _HI, transform
    )


def _box_case(
    base: _Case,
    bundle: Path,
    lo: tuple[float, float, float],
    hi: tuple[float, float, float],
    transform: CloudTransform,
) -> _Case:
    native = arris.Model()
    body, _ = native.primitive_box(lo, hi)
    step = native.write_step([body])
    digest = step_sha256(step)
    assert digest is not None
    step_artifact = references._artifact(
        bundle, "exports", base.capture.stem, "step", step.encode()
    )
    cloud = base.capture.cloud.payload
    assert cloud is not None
    return _Case(
        bundle,
        base.c2,
        base.capture.model_copy(
            update={
                "c2_step_data_sha256": digest,
                "step_data_sha256": digest,
                "export": Stage(status="ok", payload=step_artifact),
                "cloud": Stage(
                    status="ok",
                    payload=cloud.model_copy(update={"transform": transform}),
                ),
            }
        ),
    )


def test_gym_scores_asymmetric_box_after_mapping_to_world(
    world_box: _Case, sandbox: Sandbox
) -> None:
    grade = world_box.run(sandbox, _BOX)
    assert grade.reference.admitted
    assert grade.execution is not None
    assert grade.execution.status is Status.OK
    assert grade.execution.measures is not None
    assert grade.execution.measures.centroid == pytest.approx((0, 0, 0))
    assert grade.alignment is not None
    assert grade.alignment.status is Status.OK
    assert grade.alignment.measures is not None
    assert grade.alignment.measures.volume == pytest.approx(12.5 * 6 * 4)
    assert grade.alignment.measures.centroid == pytest.approx(_CENTER)
    assert grade.alignment.measures.bounds[0] == pytest.approx(_LO)
    assert grade.alignment.measures.bounds[1] == pytest.approx(_HI)
    assert grade.alignment.body_sha256 != grade.execution.body_sha256
    assert grade.score is not None
    assert grade.score.status is Status.OK
    assert grade.score.iou == 1.0
    assert grade.score.iou_route is IouRoute.EXACT
    assert grade.score.reward == pytest.approx(1.0)
    assert "field" not in grade.score.model_dump()
    assert "timings" not in grade.model_dump()
    assert world_box.run(sandbox, _BOX).model_dump() == grade.model_dump()


def test_gym_scores_cadrille_displaced_box_after_mapping_to_world(
    tmp_path: Path, validation_cases: dict[str, _Case], sandbox: Sandbox
) -> None:
    expected = json.loads((_CADRILLE_BOX / "expected.json").read_bytes())
    program = (_CADRILLE_BOX / "program.py").read_text()
    lo, hi = expected["world_bounds_mm"]
    transform = CloudTransform(
        center_mm=expected["center_mm"], cloud_units_per_mm=expected["cloud_units_per_mm"]
    )
    case = _box_case(validation_cases["10"], tmp_path, lo, hi, transform)
    grade = case.run(sandbox, program, recipe=CadrilleCloudRecipe())
    assert grade.reference.admitted
    assert grade.execution is not None
    assert grade.execution.status is Status(expected["status"])
    assert grade.execution.measures is not None
    assert grade.execution.measures.bounds[0] == pytest.approx(expected["generated_bounds"][0])
    assert grade.execution.measures.bounds[1] == pytest.approx(expected["generated_bounds"][1])
    assert grade.alignment is not None
    assert grade.alignment.status is Status.OK
    assert grade.alignment.measures is not None
    assert grade.alignment.measures.volume == pytest.approx(expected["world_volume_mm3"])
    assert grade.alignment.measures.centroid == pytest.approx(expected["center_mm"])
    assert grade.alignment.measures.bounds[0] == pytest.approx(lo, abs=BOUNDS_ABS, rel=0)
    assert grade.alignment.measures.bounds[1] == pytest.approx(hi, abs=BOUNDS_ABS, rel=0)
    assert grade.score is not None
    assert grade.score.status is Status.OK
    assert grade.score.iou == expected["gym_iou"]
    assert grade.score.iou_route is IouRoute.EXACT
    assert grade.score.reward == pytest.approx(1.0)


@pytest.mark.parametrize("cloud_units_per_mm", [1e16, 5e-324])
def test_gym_alignment_failure_preserves_successful_execution(
    world_box: _Case, sandbox: Sandbox, cloud_units_per_mm: float
) -> None:
    cloud = world_box.capture.cloud.payload
    assert cloud is not None
    unusable = CloudTransform(center_mm=_CENTER, cloud_units_per_mm=cloud_units_per_mm)
    failed = _Case(
        world_box.bundle,
        world_box.c2,
        world_box.capture.model_copy(
            update={
                "cloud": Stage(
                    status="ok", payload=cloud.model_copy(update={"transform": unusable})
                )
            }
        ),
    )
    grade = failed.run(sandbox, _BOX)
    assert grade.reference.admitted
    assert grade.execution is not None
    assert grade.execution.status is Status.OK
    assert grade.alignment is not None
    if cloud_units_per_mm == 1e16:
        assert grade.alignment.status is Status.ARRIS_REFUSAL
        assert grade.alignment.refusal is not None
        assert grade.alignment.refusal.kind == "OpDegenerateError"
        assert grade.alignment.refusal.entities == ("+e0",)
        assert grade.alignment.message == grade.alignment.refusal.message
    else:
        assert grade.alignment.status is Status.RUNTIME
        assert grade.alignment.message == "ValueError: the body scale must be finite and positive"
    assert grade.alignment.body_sha256 is None
    assert grade.score is None


def test_gym_executes_and_maps_even_when_disputed_target_is_rejected(
    validation_cases: dict[str, _Case], sandbox: Sandbox
) -> None:
    rejected = validation_cases["986"]
    grade = rejected.run(sandbox, _BOX)
    assert grade.reference.target is not None
    assert grade.reference.target.status is Status.RUNTIME
    assert grade.reference.target.message == (
        "the STEP product #1579 requires an identity or pure translation placement"
    )
    assert not grade.reference.admitted
    assert grade.reference.dispute.check == "unavailable"
    assert grade.target_message == grade.reference.target.message
    assert grade.execution is not None
    assert grade.execution.status is Status.OK
    assert grade.alignment is not None
    assert grade.alignment.status is Status.OK
    assert grade.score is None
    missing = rejected.run(sandbox, None)
    assert missing.reference == grade.reference
    assert missing.execution is None
    assert missing.alignment is None
    assert missing.score is None


@pytest.mark.parametrize("stem", ["380", "983"])
def test_disputed_compound_target_preserves_the_oracle_measures(
    validation_cases: dict[str, _Case], sandbox: Sandbox, stem: str
) -> None:
    grade = validation_cases[stem].run(sandbox, _BOX)
    assert grade.reference.admitted
    assert grade.reference.target is not None
    assert grade.reference.target.status is Status.OK
    assert grade.reference.dispute.check == "passed"
    assert grade.reference.piece_count == "passed"
    assert grade.score is not None
    assert grade.score.status is Status.OK


@given(st.text())
@settings(max_examples=30, deadline=None)
def test_arbitrary_prediction_text_has_a_native_gym_outcome(
    world_box: _Case, sandbox: Sandbox, program: str
) -> None:
    grade = world_box.run(sandbox, program)
    assert grade.reference.admitted
    assert grade.execution is not None
    assert grade.program_sha256 == references._sha(program.encode())
    direct = sandbox.run(program, dialect="cq")
    assert grade.execution.status is direct.status
    assert grade.execution.message == direct.message
    assert (grade.alignment is not None) == (direct.status is Status.OK)
