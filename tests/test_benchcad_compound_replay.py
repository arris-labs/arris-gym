"""Offline preflight keeps every failure and excludes it from model comparisons."""

from __future__ import annotations

import gzip
import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest

from arris_gym.rescore import RescoreEntry, rescore
from arris_gym.reward import IouRoute
from arris_gym.sandbox import Dialect, Sandbox, Status, TargetResult
from benchcad._bundle import UpstreamGrade, _json, _sha
from benchcad._compound_capture import (
    _CompoundManifest,
    _CompoundRow,
    _export_hashes,
    _read_export,
    _Render,
)
from benchcad._compound_geometry import _native_step
from benchcad._compound_replay import _replay_compounds, _ReplayRecord, _ReplayRow, _summary
from benchcad._compound_upstream import _GradeFailure, _MeshTrace, _ScoreTrace
from benchcad.compound_targets import _C2_ORACLE, _CONTROLS, _main

_BUNDLE = _CONTROLS.parent
_REGRESSION = _BUNDLE.parent / "regression" / "compound-omission-iou"
_DEADLINE = _BUNDLE.parent / "regression" / "compound-impeller-check-deadline"
_GRIDFINITY = "gridfinity_bin_003403_s20260505"
_BORDERLINE_IMPELLER = "impeller_007795_s20260505"
_REPLAY_DIGEST = "904f1104cb8de4df6867bf2e7569d281387566743d99574313aa055cd77e9953"
_COMPOUND_REPLAY_TIMEOUT = 1800.0  # ADR-0049's calibrated per-target deadline.
_CUBES = """import cadquery as cq
first = cq.Solid.makeBox(1, 1, 1, cq.Vector(0, 0, 0))
second = cq.Solid.makeBox(1, 1, 1, cq.Vector(3, 0, 0))
result = first.fuse(second)
"""
_ONE_CUBE = (_REGRESSION / "candidate.py").read_text()
_FAR_CUBE = _ONE_CUBE.replace("Vector(0, 0, 0)", "Vector(3, 0, 0)")


@pytest.fixture
def preflight_bundle(tmp_path: Path) -> tuple[Path, dict[str, str]]:
    """Exercise each check independently with frozen box evidence and pinned ID metadata."""
    manifest = _CompoundManifest.model_validate_json((_BUNDLE / "manifest.json").read_bytes())
    refs = [row.reference for row in manifest.rows if row.reference.oracle_measures.solids == 2]
    selected = refs[:6]
    scenarios = dict(
        zip(
            ("missing", "reject", "render", "grade", "mesh", "eligible"),
            (ref.record_id for ref in selected),
            strict=True,
        )
    )
    evidence = json.loads((_CONTROLS / "evidence.json").read_bytes())
    box_render = evidence["exports"]["boxes"]
    render = _Render(
        file_sha256=box_render["render_sha256"],
        mesh=_MeshTrace.model_validate_json(json.dumps(box_render["render_mesh"])),
    )
    both = evidence["scores"]["both"]
    grade = _ScoreTrace.model_validate_json(
        json.dumps({key: both[key] for key in ("iou", "meshes", "failure")})
    )
    step = gzip.decompress((_CONTROLS / "boxes.step.gz").read_bytes())
    duplicate = _native_step("duplicate").encode()
    bundle = tmp_path / "bundle"
    exports = bundle / "exports"
    exports.mkdir(parents=True)
    rows = []
    for case, ref in zip(scenarios, selected, strict=True):
        if case == "missing":
            rows.append(_CompoundRow(reference=ref, failures={"export": "export_error"}))
            continue
        data = duplicate if case == "reject" else step
        (exports / f"{ref.record_id}.step.gz").write_bytes(gzip.compress(data, mtime=0))
        rows.append(
            _CompoundRow(
                reference=ref,
                export=_export_hashes(data),
                render=None
                if case == "render"
                else render.model_copy(
                    update={"mesh": render.mesh.model_copy(update={"unmatched_triangles": 1})}
                )
                if case == "mesh"
                else render,
                grade=grade.model_copy(
                    update={
                        "iou": 0.0,
                        "failure": _GradeFailure(stage="voxelization", type="MemoryError"),
                    }
                )
                if case == "grade"
                else grade,
                failures={"render": "crash"} if case == "render" else {},
            )
        )
    (bundle / "manifest.json").write_text(
        manifest.model_copy(update={"rows": tuple(rows)}).model_dump_json()
    )
    return bundle, scenarios


def _entry(name: str, step: str, program: str = _CUBES) -> RescoreEntry:
    return RescoreEntry(
        name=name,
        step=step,
        program=program,
        dialect=Dialect.CQ,
        source="arris-gym",
        licence="MIT OR Apache-2.0",
    )


def test_replay_preflights_every_id_without_model_dispatch(
    preflight_bundle: tuple[Path, dict[str, str]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle, ids = preflight_bundle

    def unexpected(*args: Any, **kwargs: Any) -> Any:
        pytest.fail("offline preflight must not execute a candidate program")

    with monkeypatch.context() as guards:
        guards.setattr(Sandbox, "run", unexpected)
        guards.setattr(Sandbox, "run_many", unexpected)
        out = tmp_path / "output"
        _replay_compounds(bundle, out, _C2_ORACLE.parent)
    report = _ReplayRecord.model_validate_json((out / "replay.json").read_bytes())
    rows = {row.reference.record_id: row for row in report.rows}
    assert sorted(rows) == sorted(ids.values())
    assert report.summary.records == 6
    assert report.summary.export == {"missing": 1, "verified": 5}
    assert report.summary.target == {"unavailable": 1, "runtime": 1, "ok": 4}
    assert report.summary.render == {"unavailable": 1, "failed": 1, "passed": 4}
    assert report.summary.mesh == {"unavailable": 2, "incomplete": 1, "complete": 3}
    assert report.summary.upstream_self_grade == {"unavailable": 1, "failed": 1, "passed": 4}
    assert rows[ids["missing"]].self_iou is None
    assert rows[ids["grade"]].self_iou == 0.0
    assert report.summary.eligible == (ids["eligible"],)
    assert report.summary.paired_scored.records == 0
    assert report.summary.paired_scored.upstream_iou is None
    assert report.summary.paired_scored.gym_reward is None
    timing = json.loads((out / "diagnostics.json").read_bytes())
    assert timing["workers"] == 1
    assert timing["target_timeout"] == 5.0
    assert timing["jobs"].keys() == rows.keys()

    # Supply observed grades for every ID that would have a pair absent preflight.
    # Only the eligible ID may contribute even when other grades are available.
    step = gzip.decompress((_CONTROLS / "boxes.step.gz").read_bytes()).decode()
    both = """import cadquery as cq
first = cq.Solid.makeBox(1, 1, 1, cq.Vector(0, 0, 0))
second = cq.Solid.makeBox(3, 2, 2, cq.Vector(4, 0, 0))
result = first.fuse(second)
"""
    comparisons = rescore(
        [_entry(ids["eligible"], step, both), _entry("omitted", step, _ONE_CUBE)], workers=1
    )
    full, omitted = comparisons.rows
    assert full.name == ids["eligible"]
    assert full.score.iou == 1.0
    assert omitted.score.iou == pytest.approx(1 / 13)
    observed = UpstreamGrade(outcome="scored", iou=0.0404)
    candidates = [(UpstreamGrade(outcome="scored", iou=1.0), full)]
    candidates.extend(
        (observed, omitted.model_copy(update={"name": record_id}))
        for case, record_id in ids.items()
        if case != "eligible"
    )
    mixed = _summary(report.rows, model_grades=candidates)
    assert mixed.records == report.summary.records
    pairs = mixed.paired_scored
    assert pairs.records == pairs.useful == 1
    assert pairs.upstream_iou == pairs.gym_original_iou == pairs.gym_voxel_iou == 1.0
    assert pairs.gym_reward == full.score.reward


def test_replay_cli_applies_target_deadline_and_records_it_in_diagnostics(
    preflight_bundle: tuple[Path, dict[str, str]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The override reaches the sandbox, while equal outcomes retain their replay digest."""
    bundle, ids = preflight_bundle
    stem = ids["eligible"]
    baseline = tmp_path / "baseline"
    _replay_compounds(bundle, baseline, _C2_ORACLE.parent, [stem])

    read_target = Sandbox.read_target
    deadlines = []

    def observe(sandbox: Sandbox, step: str, *, timeout: float) -> TargetResult:
        deadlines.append(timeout)
        return read_target(sandbox, step, timeout=timeout)

    out = tmp_path / "override"
    monkeypatch.setattr(Sandbox, "read_target", observe)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "compound_targets.py",
            "replay",
            "--bundle",
            str(bundle),
            "--out",
            str(out),
            "--stem",
            stem,
            "--target-timeout",
            "180.5",
        ],
    )
    _main()
    assert deadlines == [180.5]
    timing = json.loads((out / "diagnostics.json").read_bytes())
    assert timing["target_timeout"] == 180.5
    assert timing["workers"] == 1
    assert (out / "replay.json").read_bytes() == (baseline / "replay.json").read_bytes()


@pytest.mark.parametrize("timeout", ["0", "-1", "inf", "-inf", "nan"])
def test_replay_cli_rejects_nonpositive_and_nonfinite_deadlines(
    timeout: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Invalid deadlines fail before reading a bundle or opening the output directory."""
    out = tmp_path / "output"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "compound_targets.py",
            "replay",
            "--bundle",
            str(tmp_path),
            "--out",
            str(out),
            f"--target-timeout={timeout}",
        ],
    )
    with pytest.raises(SystemExit) as exc:
        _main()
    assert exc.value.code == 2
    assert "timeout must be a positive finite number of seconds" in capsys.readouterr().err
    assert not out.exists()


def test_compound_rescore_uses_volume_and_keeps_stage_precedence() -> None:
    """Either cube alone intersects one of two unit volumes in the target."""
    step = _native_step("two-cubes")
    rejected = _native_step("duplicate")
    table = rescore(
        [
            _entry("both", step),
            _entry("omit-far", step, _ONE_CUBE),
            _entry("omit-near", step, _FAR_CUBE),
            _entry("target", rejected),
            _entry("program", rejected, "result = ("),
        ],
        workers=1,
    )
    rows = {row.name: row for row in table.rows}
    assert table.programs == 5
    assert table.stages == {"none": 3, "program": 1, "target": 1, "scoring": 0}
    assert rows["both"].score.iou == rows["both"].score.reward == 1.0
    for name in ("omit-far", "omit-near"):
        assert rows[name].score.iou_route is IouRoute.EXACT
        assert rows[name].score.iou == 0.5
    assert rows["target"].score.status is Status.RUNTIME
    assert rows["target"].score.reward == -1.0
    assert rows["target"].program_status is Status.OK
    assert rows["target"].target_sha256 is None
    assert rows["program"].score.status is Status.SYNTAX
    assert rows["program"].target_sha256 is None


@pytest.mark.parametrize("program", [_ONE_CUBE, _FAR_CUBE], ids=["near", "far"])
def test_compound_omission_iou_matches_closed_form(program: str) -> None:
    """The intersection is one unit of volume and the union is two."""
    (row,) = rescore([_entry("omission", _native_step("two-cubes"), program)], workers=1).rows
    assert row.score.iou == 0.5


def test_replay_checks_each_step_hash(
    preflight_bundle: tuple[Path, dict[str, str]], tmp_path: Path
) -> None:
    bundle, ids = preflight_bundle
    path = bundle / "exports" / f"{ids['eligible']}.step.gz"
    step = gzip.decompress(path.read_bytes())
    # Change only the header, so the data-section hash still matches.
    path.write_bytes(gzip.compress(step.replace(b"FILE_NAME", b"CHNG_NAME", 1), mtime=0))
    out = tmp_path / "output"
    _replay_compounds(bundle, out, _C2_ORACLE.parent, [ids["eligible"]])
    payload = json.loads((out / "replay.json").read_bytes())
    assert payload["summary"]["export"] == {"invalid": 1}
    assert payload["summary"]["target"] == {"unavailable": 1}
    assert payload["summary"]["eligible"] == []


@pytest.fixture(scope="module")
def frozen_replay() -> _ReplayRecord:
    return _ReplayRecord.model_validate_json((_BUNDLE / "replay.json").read_bytes())


def test_frozen_replay_pins_every_selected_id(frozen_replay: _ReplayRecord) -> None:
    manifest_bytes = (_BUNDLE / "manifest.json").read_bytes()
    manifest = _CompoundManifest.model_validate_json(manifest_bytes)
    assert frozen_replay.digest == _REPLAY_DIGEST
    assert frozen_replay.manifest_sha256 == _sha(manifest_bytes)
    assert frozen_replay.audit_sha256 == _sha((_BUNDLE / "capture-audit.json").read_bytes())
    assert [(row.reference, row.export) for row in frozen_replay.rows] == [
        (row.reference, row.export) for row in manifest.rows
    ]
    summary = frozen_replay.summary
    assert summary.records == 827
    assert summary.families == {
        "ball_knob": 231,
        "bucket": 58,
        "dog_bone": 2,
        "flat_link": 4,
        "gridfinity_bin": 1,
        "hinge": 220,
        "hollow_tube": 6,
        "impeller": 74,
        "knob": 11,
        "spur_gear": 9,
        "torsion_spring": 125,
        "torus_link": 80,
        "worm_screw": 6,
    }
    assert summary.export == {"verified": 827}
    assert summary.target == {"ok": 157, "arris_refusal": 340, "runtime": 330}
    assert summary.target_piece_count == {"passed": 157, "unavailable": 670}
    assert summary.render == {"passed": 820, "failed": 7}
    assert summary.mesh == {"complete": 820, "unavailable": 7}
    assert summary.upstream_self_grade == {"passed": 643, "failed": 184}
    assert summary.eligible_records == len(summary.eligible) == 145
    assert summary.paired_scored.records == 0
    assert summary.paired_scored.gym_reward is None

    gridfinity = next(row for row in frozen_replay.rows if row.reference.record_id == _GRIDFINITY)
    assert gridfinity.reference.record_id in summary.eligible
    assert gridfinity.target is not None
    assert gridfinity.target.measures is not None
    assert gridfinity.target.measures.solids == gridfinity.target.measures.shells == 2
    assert gridfinity.target.body_sha256 == (
        "926a76c7cb747ac208b1fef3f16f1e35630b6cc31f49c54033ff4b467fbe9b98"
    )


@pytest.mark.parametrize("field", ["body_sha256", "measures", "status"])
def test_frozen_replay_rejects_row_corruption(frozen_replay: _ReplayRecord, field: str) -> None:
    artifact = frozen_replay.model_dump(mode="json")
    row = next(row for row in artifact["rows"] if row["target"]["status"] == "ok")
    match field:
        case "body_sha256":
            row["target"][field] = "0" * 64
        case "measures":
            row["target"][field]["volume"] += 1
        case "status":
            row["target"][field] = "runtime"
    with pytest.raises(ValueError, match="compound replay digest differs"):
        _ReplayRecord.model_validate_json(json.dumps(artifact))


def test_frozen_replay_reconciles_totals_even_if_redigested(frozen_replay: _ReplayRecord) -> None:
    payload = frozen_replay.model_dump(mode="json", exclude={"digest"})
    payload["rows"].pop()
    tampered = {**payload, "digest": _sha(_json(payload).encode("utf-8"))}
    with pytest.raises(ValueError, match="compound replay IDs or totals differ"):
        _ReplayRecord.model_validate_json(json.dumps(tampered))


def test_fresh_replay_matches_pin(frozen_replay: _ReplayRecord) -> None:
    path = os.environ.get("BENCHCAD_COMPOUND_REPLAY")
    if path is None:
        pytest.skip("set BENCHCAD_COMPOUND_REPLAY to a fresh replay directory")
    artifact = Path(path) / "replay.json"
    fresh = _ReplayRecord.model_validate_json(artifact.read_bytes())
    expected_ids = [row.reference.record_id for row in frozen_replay.rows]
    assert [row.reference.record_id for row in fresh.rows] == expected_ids
    changed = [
        before.reference.record_id
        for before, after in zip(frozen_replay.rows, fresh.rows, strict=True)
        if before != after
    ]
    assert not changed, f"changed compound replay rows: {', '.join(changed)}"
    assert fresh.digest == frozen_replay.digest
    assert artifact.read_bytes() == (_BUNDLE / "replay.json").read_bytes()


@pytest.mark.xfail(
    reason="the single-worker repeat reached the body worker deadline for one impeller",
    raises=AssertionError,
    strict=True,
)
def test_borderline_impeller_replay_is_stable() -> None:
    """The same frozen export should deliver the same checked target in both replays."""
    repeat = _ReplayRecord.model_validate_json((_DEADLINE / "replay.json").read_bytes())
    expected = _ReplayRow.model_validate_json((_DEADLINE / "full-replay-row.json").read_bytes())
    assert repeat.manifest_sha256 == _sha((_BUNDLE / "manifest.json").read_bytes())
    assert expected.reference.record_id == _BORDERLINE_IMPELLER
    observed = next(row for row in repeat.rows if row.reference.record_id == _BORDERLINE_IMPELLER)
    assert observed.export == expected.export
    assert observed == expected


def _replay_regression(stem: str, out: Path) -> _ReplayRow:
    _replay_compounds(
        _BUNDLE, out, _C2_ORACLE.parent, [stem], target_timeout=_COMPOUND_REPLAY_TIMEOUT
    )
    (row,) = _ReplayRecord.model_validate_json((out / "replay.json").read_bytes()).rows
    if row.export_check != "verified":
        pytest.fail(f"{stem}: frozen STEP export was {row.export_check}")
    return row


def test_regression_replay_runs_the_frozen_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    read_target = Sandbox.read_target
    reads = []

    def observe(sandbox: Sandbox, step: str, *, timeout: float) -> TargetResult:
        reads.append((_sha(step.encode()), timeout))
        return read_target(sandbox, step, timeout=timeout)

    monkeypatch.setattr(Sandbox, "read_target", observe)
    monkeypatch.setenv("BENCHCAD_COMPOUND_REPLAY", str(_BUNDLE))
    row = _replay_regression(_GRIDFINITY, tmp_path / "replay")
    assert row.export is not None
    assert reads == [(row.export.file_sha256, _COMPOUND_REPLAY_TIMEOUT)]


@pytest.mark.parametrize(
    ("stem", "status", "refusal_kind", "message"),
    [
        (
            "torsion_spring_011508_s20260505",
            Status.ARRIS_REFUSAL,
            "OpUnsupportedError",
            "no closed form for +f0 (NURBS surface) against +e5 (NURBS curve)",
        ),
        (
            "torsion_spring_004028_s20260505",
            Status.ARRIS_REFUSAL,
            "OpInternalError",
            "kernel bug: the face arrangement is not a subdivision: "
            "a cycle of f0's arrangement does not turn once",
        ),
        (
            "torsion_spring_000679_s20260505",
            Status.RUNTIME,
            None,
            "the STEP solids at indices 0 and 1 are overlapping; they must be apart",
        ),
    ],
)
def test_compound_target_torsion_spring_returns_a_verdict(
    frozen_replay: _ReplayRecord, stem: str, status: Status, refusal_kind: str | None, message: str
) -> None:
    """The pair check returns the observed verdict within the worker limits."""
    row = next(row for row in frozen_replay.rows if row.reference.record_id == stem)
    assert row.export is not None
    step = _read_export(_BUNDLE, stem, row.export)
    with Sandbox() as sandbox:
        target = sandbox.read_target(step.decode(), timeout=_COMPOUND_REPLAY_TIMEOUT)
    assert target.status is status
    assert target.message == message
    assert target.body is None
    assert target.measures is None
    if refusal_kind is None:
        assert target.refusal is None
    else:
        assert target.refusal is not None
        assert target.refusal.kind == refusal_kind
        assert target.refusal.entities == ()
        assert target.refusal.message == message


@pytest.mark.xfail(
    reason="the section query reports an internal failure on a worm screw",
    raises=AssertionError,
    strict=True,
)
def test_compound_target_worm_screw_has_no_internal_refusal(tmp_path: Path) -> None:
    """The section query can finish with geometry or an ordinary typed refusal."""
    row = _replay_regression("worm_screw_016605_s20260505", tmp_path / "replay")
    assert row.target is not None
    assert row.target.status in {
        Status.OK,
        Status.RUNTIME,
        Status.ARRIS_REFUSAL,
        Status.CHECKER_FAIL,
    }
    assert row.target.refusal_kind != "OpInternalError"


@pytest.mark.parametrize(
    "stem",
    ["flat_link_009653_s20260505", "knob_008648_s20260505", "torus_link_017596_s20260505"],
)
def test_compound_target_preserves_measures(tmp_path: Path, stem: str) -> None:
    """A checked body should preserve the measured geometry of its separated pieces."""
    row = _replay_regression(stem, tmp_path / "replay")
    assert row.target is not None
    assert row.target.status is Status.OK
    assert row.target.measures is not None
    assert row.target.measures.solids == row.reference.oracle_measures.solids
