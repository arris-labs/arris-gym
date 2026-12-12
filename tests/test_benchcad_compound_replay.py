"""Offline preflight keeps every failure and excludes it from model comparisons."""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from arris_gym.rescore import RescoreEntry, rescore
from arris_gym.reward import IouRoute
from arris_gym.sandbox import Dialect, Sandbox, Status
from benchcad._bundle import UpstreamGrade
from benchcad._compound_capture import _CompoundManifest, _CompoundRow, _export_hashes, _Render
from benchcad._compound_geometry import _native_step
from benchcad._compound_replay import _Replay, _replay_compounds, _summary
from benchcad._compound_upstream import _GradeFailure, _MeshTrace, _ScoreTrace
from benchcad.compound_targets import _C2_ORACLE, _CONTROLS

_BUNDLE = _CONTROLS.parent
_REGRESSION = _BUNDLE.parent / "regression" / "compound-omission-iou"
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
    payload = json.loads((out / "replay.json").read_bytes())
    payload.pop("digest")
    report = _Replay.model_validate_json(json.dumps(payload))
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
        assert rows[name].score.iou == 0.49999999999999994
    assert rows["target"].score.status is Status.RUNTIME
    assert rows["target"].score.reward == -1.0
    assert rows["target"].program_status is Status.OK
    assert rows["target"].target_sha256 is None
    assert rows["program"].score.status is Status.SYNTAX
    assert rows["program"].target_sha256 is None


@pytest.mark.parametrize("program", [_ONE_CUBE, _FAR_CUBE], ids=["near", "far"])
@pytest.mark.xfail(
    reason="the exact route rounds the volume ratio of one cube to the compound below one half",
    raises=AssertionError,
    strict=True,
)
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
