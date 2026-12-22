"""Exercise Cadrille's offline join, worker results and checkpoint accounting."""

from __future__ import annotations

import gzip
import json
import signal
from pathlib import Path
from typing import Any

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from pydantic import FiniteFloat

import cadrecode_model as model
import cadrecode_references as references
import cadrille
import oracle_run
from _cadrecode_capture import PredictionMeshCapture, Stage
from _cadrecode_metrics import _CADRILLE_RECIPE_ID, MeshGrade, MeshRecipe
from arris_gym.fidelity import OracleStatus
from arris_gym.reward import IouRoute
from arris_gym.sandbox import Status
from arris_gym.sandbox._run import current_versions
from test_cadrecode_model_controls import _Box, _box_mesh
from test_cadrille_capture import _C2, _FIXTURES, _Capture, _json, _reply, _sha

_FIXTURE = _FIXTURES / "cadrille/replay"
_BOX = (_FIXTURES / "cadrille/frames/displaced-box/program.py").read_bytes()
_FAR_BOX = (_FIXTURE / "disjoint-box.py").read_bytes()
_SYNTAX = b"r = ("


class _Replay(_Capture):
    @property
    def mesh_manifest(self) -> Path:
        return self.frozen / "meshes/manifest.json"

    def replay(self, out: Path, *flags: str) -> int:
        return cadrille._main(
            [
                "replay",
                "--bundle",
                str(self.bundle),
                "--c2",
                str(_C2),
                "--frozen",
                str(self.frozen),
                "--out",
                str(out),
                *flags,
            ]
        )

    def freeze(self, syntax: bytes) -> None:
        inputs = cadrille._reference_inputs(self.bundle, _C2)
        cadrille._cloud_manifest(self.frozen / "clouds", inputs, create=True)
        pins = cadrille._prediction_pins(inputs)
        references._write_atomic(
            self.frozen / "predictions/manifest.json", cadrille._canonical(pins)
        )
        rows = []
        cases: tuple[tuple[cadrille._Checkpoint, str, bytes, _Box | None], ...] = (
            ("cadrille", "0", _BOX, ((-100, -50, -20), (100, 50, 20))),
            ("cadrille", "2", _FAR_BOX, ((1000, 1000, 1000), (1010, 1010, 1010))),
            ("cadrille-rl", "0", syntax, None),
            ("cadrille-rl", "2", b"", None),
        )
        for checkpoint, stem, raw, bounds in cases:
            prediction = cadrille._decode_reply(
                checkpoint, inputs.clouds[stem], _reply(raw), pins.max_new_tokens
            )
            cadrille._save_prediction(self.frozen / "predictions", prediction)
            digest = prediction.program_sha256
            oracle = None
            if bounds is not None:
                assert digest is not None
                mesh = _box_mesh([bounds])
                artifact = references._artifact(
                    self.frozen / "meshes" / checkpoint,
                    "meshes",
                    stem,
                    "json",
                    mesh.model_dump_json().encode(),
                )
                oracle = PredictionMeshCapture[references.Artifact](
                    status=OracleStatus.OK,
                    message="",
                    program_sha256=digest,
                    solids=1,
                    versions=inputs.captures[stem].versions,
                    mesh=Stage(status="ok", payload=artifact),
                )
            elif digest is not None:
                oracle = PredictionMeshCapture[references.Artifact](
                    status=OracleStatus.SYNTAX,
                    message="fixture syntax failure",
                    program_sha256=digest,
                    versions=inputs.captures[stem].versions,
                    mesh=Stage(status="unavailable", message="no checked solid"),
                )
            rows.append(cadrille._mesh_row(inputs, prediction, oracle))
        manifest = cadrille._mesh_manifest(pins, inputs, oracle_run.DEFAULT_TIMEOUT, tuple(rows))
        self.mesh_manifest.write_bytes(cadrille._canonical(manifest))


@pytest.fixture
def evidence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> _Replay:
    index = references.read_c2(_C2)
    monkeypatch.setattr(references, "read_c2", lambda _: {stem: index[stem] for stem in ("0", "2")})
    monkeypatch.setattr(signal, "signal", lambda *_: None)

    def unexpected(*args: object, **kwargs: object) -> None:
        pytest.fail("offline replay started inference or the oracle")

    monkeypatch.setattr(cadrille, "_process", unexpected)
    monkeypatch.setattr(oracle_run, "OracleZygote", unexpected)
    sample = _Replay(tmp_path)
    sample.freeze(_SYNTAX)
    return sample


def _rows(out: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in (out / "rows.jsonl").read_bytes().splitlines()]


def test_replay_is_byte_identical_across_workers(evidence: _Replay, tmp_path: Path) -> None:
    first, second = tmp_path / "serial", tmp_path / "parallel"
    assert evidence.replay(first, "--workers", "1", "--stem", "2", "--stem", "0") == 0
    assert evidence.replay(second, "--workers", "2") == 0
    for name in ("rows.jsonl", "summary.json"):
        assert (first / name).read_bytes() == (second / name).read_bytes()
    valid, disjoint, syntax, empty = rows = _rows(first)
    assert [(row["checkpoint"], row["cloud"]["stem"]) for row in rows] == [
        ("cadrille", "0"),
        ("cadrille", "2"),
        ("cadrille-rl", "0"),
        ("cadrille-rl", "2"),
    ]
    for row in rows:
        assert row["licence"] == "CC-BY-NC-4.0"
        assert "timings" not in row["gym"]
        assert "arris_gym" not in row["gym"]["versions"]
        stem = row["cloud"]["stem"]
        assert stem == row["gym"]["input"]["stem"]
        assert row["input_usable"] is True
        assert row["prediction_sha256"] == _sha(evidence.row(row["checkpoint"], stem).read_bytes())
    assert valid["cloud"] == syntax["cloud"]
    assert disjoint["cloud"] == empty["cloud"]
    assert valid["target_admitted"] is True
    assert valid["gym"]["execution"]["status"] == valid["gym"]["alignment"]["status"] == "ok"
    assert valid["gym"]["score"]["status"] == "ok"
    assert valid["mesh"]["iou"]["payload"] == valid["gym"]["score"]["iou"] == 0.0
    assert disjoint["mesh"]["iou"]["payload"] == disjoint["gym"]["score"]["iou"] == 0.0
    assert syntax["gym"]["program_sha256"] == _sha(_SYNTAX)
    assert syntax["gym"]["execution"]["status"] == "syntax"
    assert empty["gym"]["execution"] is None
    summary = _json(first / "summary.json")
    assert summary["records"] == 4
    assert summary["rows_sha256"] == _sha((first / "rows.jsonl").read_bytes())
    assert summary["mesh_manifest_sha256"] == _sha(evidence.mesh_manifest.read_bytes())
    assert summary["digest"] == _sha(
        references._canonical_json(
            {key: value for key, value in summary.items() if key != "digest"}
        )
    )
    assert summary["checkpoints"]["cadrille"]["iou"]["common_successes"] == 2
    assert summary["paired_iou"]["lost_stems"] == ["0", "2"]
    diagnostics = _json(second / "diagnostics.json")
    assert diagnostics["workers"] == 2
    assert diagnostics["program_timeout"] == 10.0
    for stage in ("target", "program", "alignment", "score", "mesh_grade"):
        assert diagnostics["jobs"]["cadrille"]["2"]["stage_seconds"][stage] > 0


@pytest.mark.parametrize(
    ("kind", "message"),
    [
        ("cloud", "points payload differs"),
        ("prediction manifest", "prediction manifest differs"),
        ("prediction", "prediction differs from its evidence"),
        ("missing prediction", "prediction evidence is incomplete"),
        ("mesh manifest", "mesh manifest differs"),
        ("mesh identity", "mesh record differs from its prediction"),
        ("program hash", "oracle program differs"),
        ("mesh payload", "meshes payload differs"),
        ("missing mesh", "mesh evidence is incomplete"),
        ("duplicate mesh", "duplicate mesh record"),
    ],
)
def test_replay_checks_unselected_evidence_before_grading(
    evidence: _Replay,
    tmp_path: Path,
    kind: str,
    message: str,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manifest = cadrille._MeshManifest.model_validate_json(evidence.mesh_manifest.read_bytes())
    row = manifest.rows[1]
    assert row.mesh.input.stem == "2"
    oracle = row.mesh.oracle
    assert oracle is not None
    assert oracle.mesh.payload is not None
    match kind:
        case "cloud":
            cloud = _json(evidence.frozen / "clouds/manifest.json")["rows"][1]
            (evidence.frozen / "clouds" / cloud["sample"]["artifact"]["path"]).write_bytes(
                gzip.compress(b"changed")
            )
        case "prediction manifest":
            (evidence.frozen / "predictions/manifest.json").write_bytes(b"{}\n")
        case "prediction":
            evidence.row("cadrille", "2").write_bytes(evidence.row("cadrille-rl", "2").read_bytes())
        case "missing prediction":
            evidence.row("cadrille", "2").unlink()
        case "mesh payload":
            (evidence.frozen / "meshes" / row.checkpoint / oracle.mesh.payload.path).write_bytes(
                gzip.compress(b"changed")
            )
        case "mesh manifest":
            manifest = manifest.model_copy(update={"prediction_manifest_sha256": "0" * 64})
        case "mesh identity":
            changed_row = row.model_copy(update={"prediction_sha256": "0" * 64})
            manifest = manifest.model_copy(
                update={"rows": (manifest.rows[0], changed_row, *manifest.rows[2:])}
            )
        case "program hash":
            changed_mesh = row.mesh.model_copy(
                update={"oracle": oracle.model_copy(update={"program_sha256": "0" * 64})}
            )
            changed_row = row.model_copy(update={"mesh": changed_mesh})
            manifest = manifest.model_copy(
                update={"rows": (manifest.rows[0], changed_row, *manifest.rows[2:])}
            )
        case "missing mesh":
            manifest = manifest.model_copy(update={"rows": (manifest.rows[0], *manifest.rows[2:])})
        case "duplicate mesh":
            manifest = manifest.model_copy(update={"rows": (*manifest.rows, row)})
    evidence.mesh_manifest.write_bytes(cadrille._canonical(manifest))

    def unexpected() -> None:
        pytest.fail("grading started before verifying the complete evidence")

    monkeypatch.setattr(cadrille, "Sandbox", unexpected)
    out = tmp_path / "invalid"
    assert evidence.replay(out, "--stem", "0") == 1
    assert message in capsys.readouterr().err
    assert not out.exists()


@settings(
    max_examples=12, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture]
)
@given(text=st.text())
def test_replay_returns_a_gym_outcome_for_arbitrary_inert_invalid_text(
    evidence: _Replay,
    tmp_path: Path,
    text: str,
) -> None:
    # The comment contains arbitrary text. The incomplete assignment keeps it inert.
    raw = (_SYNTAX + b" # " + repr(text).encode()).strip()
    evidence.freeze(raw)
    out = tmp_path / "arbitrary"
    assert evidence.replay(out, "--stem", "0") == 0
    valid, invalid = _rows(out)
    assert valid["gym"]["execution"]["status"] == "ok"
    assert invalid["gym"]["program_sha256"] == _sha(raw)
    assert invalid["gym"]["execution"]["status"] == "syntax"
    assert invalid["gym"]["alignment"] is None
    assert invalid["gym"]["score"] is None


def test_four_stem_paired_accounting_includes_zero_iou(evidence: _Replay) -> None:
    inputs = cadrille._reference_inputs(evidence.bundle, _C2)
    control = _json(_FIXTURE / "paired-iou.json")
    stems = control["stems"]
    rows = []
    capture = inputs.captures["2"]
    reference = references._check_target(capture, inputs.c2["2"], None)
    for checkpoint in cadrille._CHECKPOINTS:
        for stem, (mesh_iou, gym_iou, chamfer) in zip(stems, control[checkpoint], strict=True):
            gym = model._GymGrade(
                input=model._Input(stem=stem),
                program_sha256=None,
                versions=current_versions(),
                reference=reference,
                timings={},
                target_message=None,
                score=None
                if gym_iou is None
                else model._GymScore(
                    status=Status.OK,
                    message="",
                    iou=gym_iou,
                    iou_route=IouRoute.EXACT,
                    reward=gym_iou,
                    reward_version=1,
                ),
            )
            mesh = MeshGrade(
                recipe=MeshRecipe(id=_CADRILLE_RECIPE_ID),
                reference_mesh_sha256=None,
                prediction_mesh_sha256=None,
                iou=Stage[FiniteFloat](status="unavailable", message="fixture IoU unavailable")
                if mesh_iou is None
                else Stage[FiniteFloat](status="ok", payload=mesh_iou),
                chamfer=Stage[FiniteFloat](
                    status="unavailable", message="fixture Chamfer unavailable"
                )
                if chamfer is None
                else Stage[FiniteFloat](status="ok", payload=chamfer),
            )
            rows.append(
                cadrille._ReplayRow(
                    checkpoint=checkpoint,
                    cloud=inputs.clouds["2"].model_copy(update={"stem": stem}),
                    prediction_sha256="0" * 64,
                    capture_status="ok",
                    capture_attempts=1,
                    capture_message="",
                    raw_sha256=None,
                    oracle=None,
                    mesh=mesh,
                    gym=gym,
                )
            )
    summary = cadrille._summarize(rows, stems)
    assert summary["records"] == 8
    assert summary["paired_iou"] == {
        "denominator": 4,
        "retained": 1,
        "retained_stems": ["0"],
        "gained": 1,
        "gained_stems": ["1"],
        "lost": 0,
        "lost_stems": [],
        "neither": 2,
    }
    checkpoints = summary["checkpoints"]
    assert isinstance(checkpoints, dict)
    for checkpoint, mesh_mean, common in (("cadrille", 0.5, 1), ("cadrille-rl", 0.25, 2)):
        arm = checkpoints[checkpoint]
        assert isinstance(arm, dict)
        iou, chamfer = arm["iou"], arm["mesh_chamfer"]
        assert isinstance(iou, dict)
        assert isinstance(chamfer, dict)
        assert iou["denominator"] == 4
        assert iou["mesh_successes"] == iou["gym_successes"] == 2
        assert iou["mesh_zero_filled_mean"] == mesh_mean
        assert iou["gym_zero_filled_mean"] == 0.25
        assert iou["common_successes"] == common
        assert iou["gym_minus_mesh"] == {"min": 0.0, "median": 0.0, "mean": 0.0, "max": 0.0}
        assert chamfer["successes"] == 1
        assert chamfer["missing"] == 3
        assert chamfer["distribution"] == {"min": 2.0, "median": 2.0, "mean": 2.0, "max": 2.0}
