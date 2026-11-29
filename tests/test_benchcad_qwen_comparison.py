"""The offline Qwen gate and reports count each official ID and verify its evidence."""

from __future__ import annotations

import gzip
import json
import shutil
import sys
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from pathlib import Path

import pytest

from arris_gym.rescore import RescoreRow, RescoreTable, Stage
from arris_gym.reward import FieldMetrics, IouRoute, Score, failed_score
from arris_gym.sandbox import Dialect, Status
from arris_gym.sandbox._run import current_versions
from benchcad import vision2code
from benchcad._bundle import UpstreamGrade, _json, _load, _Manifest, _sha
from benchcad._qwen import _Generation
from benchcad._qwen_capture import _capture_qwen, _Worker
from benchcad._qwen_grading import _Compile, _grade_qwen
from benchcad._qwen_inputs import _prepare_qwen, _QwenArm
from benchcad._replay import _report


@pytest.fixture(scope="module")
def prepared(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    root = tmp_path_factory.mktemp("qwen-comparison")
    probe, confirmation = root / "probe", root / "confirmation"
    _prepare_qwen(probe, cohort="probe")
    _prepare_qwen(confirmation, cohort="confirmation")
    return probe, confirmation


def _score(field_iou: float) -> Score:
    return Score(
        status=Status.OK,
        message="",
        reward=0.1,
        iou=0,
        iou_route=IouRoute.EXACT,
        surface=0,
        measures=0,
        topology=0,
        field=FieldMetrics(voxel_iou_64=field_iou, chamfer_x1000=0),
        reward_version=1,
        versions=current_versions(),
    )


def _seed_arm(
    bundle: Path,
    root: Path,
    arm: _QwenArm,
    measured: dict[str, tuple[float, str, float]],
    replays: Path,
    *,
    decision: Path | None = None,
) -> None:
    cohort_dir = root / arm
    manifest = _Manifest.model_validate_json((bundle / "manifest.json").read_bytes())
    programs = {
        task.record_id: "# " + task.record_id + "\r\nresult = '①'\n" for task in manifest.tasks
    }
    programs_by_bytes = {program.encode("utf-8"): name for name, program in programs.items()}
    remaining = iter(sorted(programs))
    timed_out = manifest.tasks[-1].record_id

    def generate(*_: object) -> _Generation:
        name = next(remaining)
        suffix = int(name.split("_")[-2])
        if name in measured:
            return _Generation(programs[name], 2048, "token_cap")
        if name == timed_out:
            return _Generation(programs[name], None, None)
        if suffix % 2:
            return _Generation("", 0, "unexpected")
        return _Generation(None, None, None)

    def grade(target: bytes, program: bytes | None) -> UpstreamGrade:
        if program is None:
            return UpstreamGrade(outcome="missing", iou=0)
        if program == b"":
            return UpstreamGrade(outcome="blank", iou=0)
        name = programs_by_bytes[program]
        if name == timed_out:
            return UpstreamGrade(outcome="timeout", iou=0, stage="scoring")
        iou, _, _ = measured[name]
        return UpstreamGrade(outcome="scored", iou=iou)

    _capture_qwen(
        bundle, cohort_dir, arm=arm, worker=nullcontext((generate, str.encode)), decision=decision
    )
    graded = root.parent / "graded" / arm

    def parse(program: bytes) -> _Compile:
        return "ok"

    _grade_qwen(bundle, cohort_dir, graded, worker=nullcontext((grade, parse)))
    for file in ("grade.json", "upstream.jsonl", "parse.jsonl"):
        shutil.copyfile(graded / file, cohort_dir / file)
    pins, rows = _load(graded)
    gym_rows: list[RescoreRow] = []
    for name, data in rows.items():
        accepted = name in measured and arm == "compact"
        _, digest, field_iou = measured[name] if accepted else (0, "", 0)
        failure = Status.TIMEOUT if name == timed_out else Status.SYNTAX
        score = _score(field_iou) if accepted else failed_score(failure, "fixture")
        gym_rows.append(
            RescoreRow(
                name=name,
                source=data.task.source,
                licence=data.task.licence,
                program_sha256=_sha(data._program().encode("utf-8")),
                dialect=Dialect.CQ,
                program_status=score.status,
                program_refusal=None,
                candidate_sha256=_sha(digest.encode("utf-8")) if accepted else None,
                target_sha256=_sha(name.encode("utf-8")) if accepted else None,
                step_sha256=data.task.step_sha256,
                stage=Stage.NONE if accepted else Stage.PROGRAM,
                score=score,
                versions=score.versions,
            )
        )
    table = RescoreTable.of(gym_rows)
    raw = (table.to_json() + "\n").encode("utf-8")
    (cohort_dir / "rescore.json.gz").write_bytes(gzip.compress(raw, mtime=0))
    replay = replays / arm
    replay.mkdir(parents=True)
    (replay / "rescore.json").write_bytes(raw)
    (replay / "comparison.json").write_text(
        _json(_report(pins, rows, table)) + "\n", encoding="utf-8"
    )


def _fixture(probe: Path, root: Path, case: str = "passes") -> tuple[Path, Path, list[str]]:
    frozen, replays = root / "frozen", root / "replays"
    manifest = _Manifest.model_validate_json((probe / "manifest.json").read_bytes())
    by_family: dict[str, list[str]] = {}
    for task in manifest.tasks:
        by_family.setdefault(task.family, []).append(task.record_id)
    knobs, phones, tubes = by_family.values()
    # Six different candidate digests, with the only tube carrying a shared
    # digest and a Gym voxel score of zero. The separate eighth pair has zero
    # upstream IoU, so it contributes to paired averages without gate coverage.
    ids = [*knobs[:4], *phones[:2], phones[2] if case == "missing_family" else tubes[0]]
    digests = ["a", "b", "c", "d", "e", "a" if case == "five" else "f", "a"]
    upstream_ious = [0.25, 0.25, 0.25, 0.25, 0.25, 0.2, 0.15]
    if case == "below":
        upstream_ious[-1] = 0.1499
    compact = {
        name: (iou, digest, 0.4 if idx < 6 else 0)
        for idx, (name, iou, digest) in enumerate(zip(ids, upstream_ious, digests, strict=True))
    }
    compact[tubes[1]] = (0, "zero upstream", 0.4)
    _seed_arm(probe, frozen, "default", {knobs[0]: (0.1, "", 0)}, replays)
    _seed_arm(probe, frozen, "compact", compact, replays)
    return frozen, replays, ids


def _cli(monkeypatch: pytest.MonkeyPatch, *args: str | Path) -> None:
    monkeypatch.setattr(sys, "argv", ["vision2code", *map(str, args)])
    vision2code._main()


@pytest.mark.parametrize(
    ("case", "gain", "diverse", "families"),
    [
        ("passes", True, True, True),
        ("below", False, True, True),
        ("five", True, False, True),
        ("missing_family", True, True, False),
    ],
)
def test_comparison_cli_uses_fixed_precision_and_all_task_denominators(
    prepared: tuple[Path, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    case: str,
    gain: bool,
    diverse: bool,
    families: bool,
) -> None:
    probe, _ = prepared
    frozen, replays, ids = _fixture(probe, tmp_path, case)
    out = tmp_path / "comparison"
    _cli(monkeypatch, "compare-qwen", "--frozen", frozen, "--out", out)
    decision = json.loads((out / "decision.json").read_bytes())
    assert decision["upstream_gain_units"] == (15000 if gain else 14999)
    assert decision["records_per_arm"] == 30
    assert decision["minimum_gain_units"] == 15000
    assert decision["qualified_record_ids"] == sorted(ids)
    assert len(decision["qualifying_candidate_digests"]) == (6 if diverse else 5)
    assert (
        decision["gain_met"],
        decision["candidate_diversity_met"],
        decision["family_coverage_met"],
    ) == (gain, diverse, families)
    assert decision["passed"] is (gain and diverse and families)

    report = json.loads((out / "comparison.json").read_bytes())
    assert report["records"] == 60
    default, compact = (report["arms"][arm] for arm in ("default", "compact"))
    assert len(default["rows"]) == len(compact["rows"]) == 30
    assert all(
        group["records"] == 10 for arm in (default, compact) for group in arm["families"].values()
    )
    pairs = default["overall"]["paired_scores"]
    assert pairs["records"] == pairs["useful"] == 0
    assert all(value is None for key, value in pairs.items() if key not in {"records", "useful"})
    assert default["overall"]["gym_mean_reward_all"] == -1
    assert default["overall"]["upstream_mean_voxel_iou_all"] == pytest.approx(0.1 / 30)
    aggregate = compact["overall"]
    assert aggregate["paired_scores"]["records"] == 8
    assert aggregate["paired_scores"]["useful"] == 6
    assert aggregate["paired_scores"]["gym_voxel_iou"] == pytest.approx(2.8 / 8)
    assert aggregate["upstream_scored_zero_iou"] == 1
    assert aggregate["gym_mean_reward_all"] == pytest.approx((8 * 0.1 - 22) / 30)
    assert aggregate["parse_outcomes"]["ok"] == 9
    assert aggregate["stop_reasons"]["token_cap"] == 8
    assert aggregate["generated_tokens"]["total"] == 8 * 2048
    assert aggregate["generated_tokens"]["records"] + aggregate["stop_reasons"]["unavailable"] == 30
    assert aggregate["generated_tokens"]["records"] > 8
    assert aggregate["upstream_outcomes"]["missing"] > 0
    assert aggregate["upstream_outcomes"]["blank"] > 0
    assert sum(aggregate["gym_stages"].values()) == 30
    assert aggregate["upstream_timeouts"] == [
        {"record_id": compact["rows"][-1]["task"]["record_id"], "stage": "scoring"}
    ]
    assert aggregate["gym_timeouts"] == [
        {"record_id": compact["rows"][-1]["task"]["record_id"], "stage": "program"}
    ]
    assert aggregate["candidate_digests"]["repeated_digests"][_sha(b"a")] == (2 if diverse else 3)

    if case == "passes":
        checked = tmp_path / "checked"
        _cli(
            monkeypatch, "compare-qwen", "--frozen", frozen, "--replays", replays, "--out", checked
        )
        for name in ("comparison.json", "comparison.md", "decision.json"):
            assert (out / name).read_bytes() == (checked / name).read_bytes()
        assert decision["comparison_sha256"] == _sha((out / "comparison.json").read_bytes())
        assert "Confirmation gate **passed**" in (out / "comparison.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("relative", "source", "message"),
    [
        ("compact/telemetry.jsonl", "default", "capture row file hash differs"),
        ("compact/grade.json", "default", "frozen grade hashes differ"),
        ("compact/upstream.jsonl", "default", "frozen grade hashes differ"),
        ("compact/rescore.json.gz", "default", "Gym input differs"),
        ("compact", "default", "capture arm differs"),
    ],
)
def test_comparison_rejects_cross_arm_evidence(
    prepared: tuple[Path, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    relative: str,
    source: str,
    message: str,
) -> None:
    frozen, _, _ = _fixture(prepared[0], tmp_path)
    path = frozen / relative
    if path.is_dir():
        shutil.copytree(frozen / source, path, dirs_exist_ok=True)
    else:
        shutil.copyfile(frozen / source / path.name, path)
    out = tmp_path / "compared"
    with pytest.raises(SystemExit):
        _cli(monkeypatch, "compare-qwen", "--frozen", frozen, "--out", out)
    assert message in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.parametrize(
    "case", ["missing", "below", "altered_decision", "altered_comparison", "altered_arm", "passes"]
)
def test_confirmation_dispatch_regenerates_passing_evidence(
    prepared: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    probe, confirmation = prepared
    decision = None
    if case != "missing":
        frozen, _, _ = _fixture(probe, tmp_path, "below" if case == "below" else "passes")
        compared = tmp_path / "compared"
        _cli(monkeypatch, "compare-qwen", "--frozen", frozen, "--out", compared)
        for item in compared.iterdir():
            shutil.copyfile(item, frozen / item.name)
        decision = frozen / "decision.json"
        alteration = {
            "altered_decision": decision,
            "altered_comparison": frozen / "comparison.json",
            "altered_arm": frozen / "compact" / "grade.json",
        }.get(case)
        if alteration is not None:
            alteration.write_bytes(alteration.read_bytes() + b" ")

    entries = 0
    calls = 0

    @contextmanager
    def worker() -> Iterator[_Worker]:
        nonlocal entries
        entries += 1

        def generate(*_: object) -> _Generation:
            nonlocal calls
            calls += 1
            return _Generation("", 0, "unexpected")

        yield generate, str.encode

    out = tmp_path / "confirmation"
    if case == "passes":
        _capture_qwen(confirmation, out, arm="compact", worker=worker(), decision=decision)
        assert entries == 1
        assert calls == 270
        assert json.loads((out / "capture.json").read_bytes())["attempted"] == 270
        confirmed = tmp_path / "confirmed" / "frozen"
        replays = tmp_path / "confirmed" / "replays"
        _seed_arm(confirmation, confirmed, "compact", {}, replays, decision=decision)
        compared = tmp_path / "confirmed" / "compared"
        _cli(
            monkeypatch,
            "compare-qwen",
            "--frozen",
            confirmed,
            "--replays",
            replays,
            "--out",
            compared,
        )
        report = json.loads((compared / "comparison.json").read_bytes())
        assert report["cohort"] == "confirmation"
        assert report["records"] == 270
        assert set(report["arms"]) == {"compact"}
        compact = report["arms"]["compact"]
        assert compact["overall"]["records"] == len(compact["rows"]) == 270
        assert all(group["records"] == 90 for group in compact["families"].values())
        confirmation_decision = json.loads((compared / "decision.json").read_bytes())
        assert confirmation_decision["ran"] is True
        assert confirmation_decision["records"] == 270
    else:
        with pytest.raises((OSError, ValueError), match="Qwen confirmation"):
            _capture_qwen(confirmation, out, arm="compact", worker=worker(), decision=decision)
        assert entries == calls == 0
        assert not out.exists()
