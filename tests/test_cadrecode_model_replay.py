"""Verify the frozen join and count typed outcomes over every selected stem."""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any, Literal

import pytest
from pydantic import FiniteFloat

import cadrecode_model as model
import cadrecode_references as references
import oracle_run
from _cadrecode_capture import PredictionMeshCapture, Stage
from _cadrecode_metrics import MeshGrade, MeshRecipe
from arris_gym.fidelity import OracleStatus
from arris_gym.reward import IouRoute
from arris_gym.sandbox import Status
from arris_gym.sandbox._run import current_versions

_FIXTURES = Path(__file__).parent / "fixtures"
_BUNDLE = _FIXTURES / "cadrecode-references"
_C2 = _FIXTURES / "c2" / "cadrecode"
_PREDICTIONS = _FIXTURES / "cadrecode-model" / "predictions"


@pytest.fixture(scope="module")
def frozen_inputs() -> tuple[
    model._Pins,
    dict[str, model._Input],
    dict[str, references.CaptureRecord],
    dict[str, model.Prediction],
]:
    return model._verified_predictions(_BUNDLE, _C2, _PREDICTIONS)


def _read_rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_bytes().splitlines()]


@pytest.fixture
def frozen(
    tmp_path: Path,
    frozen_inputs: tuple[
        model._Pins,
        dict[str, model._Input],
        dict[str, references.CaptureRecord],
        dict[str, model.Prediction],
    ],
) -> Path:
    pins, _, captures, predictions = frozen_inputs
    directory = tmp_path / "frozen"
    mesh_directory = directory / "meshes"
    mesh_directory.mkdir(parents=True)
    (directory / "predictions").symlink_to(_PREDICTIONS.resolve(), target_is_directory=True)
    rows = []
    for stem, prediction in predictions.items():
        capture = captures[stem]
        oracle = None
        if prediction.program_sha256 is not None:
            if stem == "0":
                # The selected replay stems leave this checked mesh unused.
                source = capture.mesh.payload
                assert source is not None
                artifact = references._artifact(
                    mesh_directory,
                    "meshes",
                    stem,
                    "json",
                    gzip.decompress((_BUNDLE / source.path).read_bytes()),
                )
                oracle = PredictionMeshCapture[references.Artifact](
                    status=OracleStatus.OK,
                    message="",
                    program_sha256=prediction.program_sha256,
                    versions=capture.versions,
                    solids=capture.solids,
                    mesh=Stage(status="ok", payload=artifact),
                )
            else:
                oracle = PredictionMeshCapture[references.Artifact](
                    status=OracleStatus.CRASH,
                    message="fixture worker ended",
                    program_sha256=prediction.program_sha256,
                    mesh=Stage(status="unavailable", message="no checked solid"),
                )
        rows.append(model._mesh_row(prediction, capture, oracle))
    manifest = model._mesh_manifest(pins, predictions, tuple(rows))
    assert manifest.recipe.id == "cadrecode-v1-demo-mesh-v1"
    (mesh_directory / "manifest.json").write_bytes(model._manifest_bytes(manifest))
    return directory


def _args(frozen: Path, out: Path) -> list[str]:
    return [
        "replay",
        "--bundle",
        str(_BUNDLE),
        "--c2",
        str(_C2),
        "--frozen",
        str(frozen),
        "--out",
        str(out),
    ]


def test_replay_preserves_reference_rows_and_writes_selected_stems_in_order(
    tmp_path: Path, frozen: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unused(*args: object, **kwargs: object) -> Any:
        pytest.fail("offline replay started inference or the oracle")

    monkeypatch.setattr(model, "_local_decoder", unused)
    monkeypatch.setattr(oracle_run, "OracleZygote", unused)
    first, second = tmp_path / "first", tmp_path / "second"
    assert model.main([*_args(frozen, first), "--stem", "900", "--stem", "103"]) == 0
    assert (
        model.main([*_args(frozen, second), "--workers", "2", "--stem", "103", "--stem", "900"])
        == 0
    )
    assert model.main([*_args(frozen, second), "--stem", "900", "--stem", "900"]) == 1
    for name in ("rows.jsonl", "summary.json"):
        assert (first / name).read_bytes() == (second / name).read_bytes()
    rows = _read_rows(first / "rows.jsonl")
    assert [row["gym"]["input"]["stem"] for row in rows] == ["103", "900"]
    assert rows[0]["gym"]["execution"] is None
    assert rows[1]["gym"]["execution"] is not None
    pinned = {row["capture"]["stem"]: row for row in _read_rows(_BUNDLE / "replay" / "rows.jsonl")}
    for row in rows:
        stem = row["gym"]["input"]["stem"]
        expected = pinned[stem]
        assert row["target_admitted"] is expected.pop("target_admitted")
        assert row["input_usable"] is expected.pop("input_usable")
        assert row["gym"]["reference"] == expected
        assert row["mesh"]["recipe"]["id"] == "cadrecode-v1-demo-mesh-v2"
        assert "arris_gym" not in row["gym"]["versions"]
        assert "timings" not in row["gym"]
    summary = json.loads((first / "summary.json").read_bytes())
    assert summary["mesh_recipe"] == rows[0]["mesh"]["recipe"]
    assert summary["rows_sha256"] == references._sha((first / "rows.jsonl").read_bytes())
    assert summary["digest"] == references._sha(
        references._canonical_json({k: v for k, v in summary.items() if k != "digest"})
    )
    diagnostics = json.loads((second / "diagnostics.json").read_bytes())
    assert diagnostics["workers"] == 2
    assert diagnostics["jobs"]["900"]["stage_seconds"]["program"] > 0
    assert diagnostics["versions"]["arris_gym"] == current_versions().arris_gym


@pytest.mark.parametrize(
    ("alteration", "diagnostic"),
    [
        ("duplicate", "duplicate stem"),
        ("missing", "1 missing"),
        ("extra", "1 extra"),
        ("shuffled", "canonical stem order"),
        ("identity", "mesh row differs from the frozen prediction or reference"),
        ("recipe", "differs from the prediction, oracle or recipe pins"),
        ("payload", "meshes payload differs from its full hash"),
    ],
)
def test_replay_rejects_changes_to_unselected_meshes(
    tmp_path: Path,
    frozen: Path,
    frozen_inputs: tuple[
        model._Pins,
        dict[str, model._Input],
        dict[str, references.CaptureRecord],
        dict[str, model.Prediction],
    ],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    alteration: str,
    diagnostic: str,
) -> None:
    # The complete prediction inputs were checked by the module fixture.
    monkeypatch.setattr(model, "_verified_predictions", lambda *_: frozen_inputs)
    directory = frozen / "meshes"
    path = directory / "manifest.json"
    manifest = model.MeshManifest.model_validate_json(path.read_bytes())
    rows = list(manifest.rows)
    first = rows[0]
    assert first.input.stem == "0"
    match alteration:
        case "duplicate":
            rows.insert(1, first)
        case "missing":
            rows.pop(0)
        case "extra":
            rows.insert(
                0,
                first.model_copy(update={"input": first.input.model_copy(update={"stem": "1000"})}),
            )
        case "shuffled":
            rows.reverse()
        case "identity":
            rows[0] = first.model_copy(update={"raw_sha256": "0" * 64})
        case "recipe":
            manifest = manifest.model_copy(
                update={"recipe": manifest.recipe.model_copy(update={"manifold_version": "0"})}
            )
        case "payload":
            assert first.oracle is not None
            assert first.oracle.mesh.payload is not None
            (directory / first.oracle.mesh.payload.path).write_bytes(gzip.compress(b"changed"))
        case _:
            pytest.fail(f"unexpected alteration: {alteration}")
    path.write_bytes(model._manifest_bytes(manifest.model_copy(update={"rows": tuple(rows)})))
    output = tmp_path / "invalid"
    assert model.main([*_args(frozen, output), "--stem", "900", "--stem", "103"]) == 1
    assert diagnostic in capsys.readouterr().err
    assert not output.exists()


def test_four_row_accounting_distinguishes_zero_from_failure(
    frozen_inputs: tuple[
        model._Pins,
        dict[str, model._Input],
        dict[str, references.CaptureRecord],
        dict[str, model.Prediction],
    ],
) -> None:
    _, identities, captures, _ = frozen_inputs
    c2 = references.read_c2(_C2)
    ok = model._GymOutcome(
        status=Status.OK, message="", body_sha256=None, measures=None, refusal=None, violations=()
    )
    rows = []
    for stem, mesh_iou, gym_iou, admitted, attempted in (
        ("0", 1.0, 1.0, True, True),
        ("1", 1.0, None, False, True),
        ("10", None, 0.0, True, True),
        ("100", None, None, False, False),
    ):
        mesh_missing: Literal["failed", "unavailable"] = "failed" if attempted else "unavailable"
        mesh = MeshGrade(
            recipe=MeshRecipe(),
            reference_mesh_sha256=None,
            prediction_mesh_sha256=None,
            iou=Stage[FiniteFloat](status="ok", payload=mesh_iou)
            if mesh_iou is not None
            else Stage[FiniteFloat](status=mesh_missing, message="fixture mesh IoU unavailable"),
            chamfer=Stage[FiniteFloat](status="ok", payload=2.0)
            if mesh_iou is not None
            else Stage[FiniteFloat](status=mesh_missing, message="fixture Chamfer unavailable"),
        )
        reference = references._check_target(captures[stem], c2[stem], None)
        reference = reference.model_copy(
            update={
                "piece_count": "passed" if admitted else "unavailable",
                "dispute": references._DisputeCheck(check="not_applicable"),
            }
        )
        grade = model._GymGrade(
            input=identities[stem],
            program_sha256=None,
            versions=current_versions(),
            reference=reference,
            execution=ok if attempted else None,
            alignment=ok if attempted else None,
            score=model._GymScore(
                status=Status.OK,
                message="",
                iou=gym_iou,
                iou_route=IouRoute.EXACT,
                reward=gym_iou,
                reward_version=1,
            )
            if gym_iou is not None
            else None,
            timings={},
            target_message=None,
        )
        rows.append(
            model._ReplayRow(
                capture_status="ok" if attempted else "truncated",
                capture_attempts=1,
                capture_message="",
                raw_sha256=None,
                oracle=None,
                mesh=mesh,
                gym=grade,
            )
        )
    summary = model._summarize(rows)
    assert summary["target_failures"] == 2
    validity = summary["program_validity"]
    assert isinstance(validity, dict)
    assert validity["gym_program"] == {"attempts": 3, "invalid": 0, "invalid_rate": 0}
    iou = summary["iou"]
    assert isinstance(iou, dict)
    assert iou["denominator"] == 4
    assert iou["common_successes"] == 1
    assert iou["mesh_successes"] == iou["gym_successes"] == 2
    assert iou["mesh_zero_filled_mean"] == 0.5
    assert iou["gym_zero_filled_mean"] == 0.25
    chamfer = summary["mesh_chamfer"]
    assert isinstance(chamfer, dict)
    assert chamfer["successes"] == 2
    assert chamfer["missing"] == chamfer["failed"] == 1
    assert summary["failure_overlaps"] == [
        {"stages": [], "records": 1},
        {"stages": ["capture", "target_admission"], "records": 1},
        {"stages": ["mesh_iou", "mesh_chamfer"], "records": 1},
        {"stages": ["target_admission"], "records": 1},
    ]
