#!/usr/bin/env python3
"""Capture Vision2Code smoke inputs and replay the frozen comparison (ADR-0032)."""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import tomllib
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Literal

from pydantic import TypeAdapter, ValidationError

from arris_gym import Sandbox, Status, dump_png, dump_text
from arris_gym.census import CorpusProgram, benchcad
from arris_gym.rescore.benchcad import SLICE, read_stems
from arris_gym.reward._scoring import DEFAULT_SCORE_TIMEOUT

if __name__ == "__main__" and __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchcad._budget import _EXPANSION_MODELS
from benchcad._bundle import _ORACLE_LOCK, _UPSTREAM_COMMIT, _sha
from benchcad._bundle import UpstreamGrade as UpstreamGrade
from benchcad._capture import _DEFAULT_WORKERS, _capture_matched
from benchcad._comparison import _compare_matched
from benchcad._generation import _capture_predictions
from benchcad._grading import _grade_matched
from benchcad._isolation import _job
from benchcad._matched import _COHORTS, _EXPANSION, _MATCHED, _prepare_matched
from benchcad._qwen import _model_process, _telemetry_model_process
from benchcad._qwen_capture import _capture_qwen, _Worker
from benchcad._qwen_comparison import _compare_qwen
from benchcad._qwen_grading import _Compile, _grade_qwen, _GradeWorker
from benchcad._qwen_inputs import _QWEN_ARMS, _QWEN_COHORTS, _prepare_qwen
from benchcad._replay import _replay
from benchcad._responses import _MODELS, _connect, _respond, _send_response, _validate_api_key
from benchcad._retry_baseline import _prepare_retries
from benchcad._retry_capture import _capture_retries
from benchcad._retry_replay import _grade_retries, _replay_retries

_SOURCES = (
    "Vision2Code/pipeline/prompt.py",
    "benchcad_core/scoring/exec_cq.py",
    "benchcad_core/scoring/iou.py",
    "benchcad_core/scoring/views.py",
    "tools/_taskmods.py",
    "tools/regrade.py",
)
_ROOT = Path(__file__).resolve().parents[2]
_REFERENCE_ROWS = _ROOT / "tests/fixtures/c1/oracle.jsonl"
_SLICE_SIZE = 300
_SMOKE_TIMEOUT = 60.0
_IOU = TypeAdapter(float)
_PROMPT = TypeAdapter(tuple[str, str])

_Failure = Literal["export_error", "timeout", "crash"]


class _JobError(RuntimeError):
    def __init__(self, outcome: _Failure, message: str) -> None:
        super().__init__(message)
        self.outcome = outcome


class Upstream:
    """Run one pinned helper per isolated job. Acquire via `open_upstream(checkout)`."""

    def __init__(self, sources: Path, timeout: float) -> None:
        self._sources = sources
        self._timeout = timeout
        self._versions = json.loads(self._call("versions"))
        installed = {
            re.sub(r"[-_.]+", "-", name).lower(): version
            for name, version in self._versions["packages"].items()
        }
        locked = {
            package["name"]: package["version"]
            for package in tomllib.loads(_ORACLE_LOCK.read_text(encoding="utf-8"))["package"]
            if "virtual" not in package["source"]
        }
        if installed != locked:
            raise RuntimeError("the BenchCAD oracle venv differs from tools/oracle/uv.lock")

    def _call(self, operation: str, **inputs: bytes) -> bytes:
        result = _job(self._sources, operation, inputs, timeout=self._timeout)
        if result is None:
            raise _JobError("timeout", f"BenchCAD {operation} exceeded {self._timeout:g} s")
        status, data, stderr = result
        if status != 0 or data[:1] not in (b"E", b"K"):
            raise _JobError(
                "crash",
                f"BenchCAD {operation} exited {status}: {stderr.decode('utf-8', 'replace')}",
            )
        if data[:1] == b"E":
            outcome: _Failure = "export_error" if operation == "export" else "crash"
            raise _JobError(outcome, data[1:].decode("utf-8", "replace"))
        return data[1:]

    def extract(self, raw: str) -> bytes:
        """Return the pinned extractor's UTF-8 program for the raw response."""
        return self._call("extract", **{"raw.txt": raw.encode("utf-8")})

    def export(self, program: bytes) -> bytes:
        """Return the original STEP bytes from the pinned upstream export helper."""
        return self._call("export", **{"program.py": program})

    def render(self, target: bytes) -> bytes:
        """Render the pinned canonical four-view PNG from the supplied target STEP."""
        return self._call("render", **{"target.step": target})

    def _prompt(self, target: bytes, render: bytes) -> tuple[str, str]:
        return _PROMPT.validate_json(
            self._call("prompt", **{"target.step": target, "render.png": render})
        )

    def grade(self, target: bytes, program: bytes | None) -> UpstreamGrade:
        """Grade the given extracted program against the target, with one outcome on failure."""
        return self._grade_capture(target, program)[0]

    def _grade_capture(
        self, target: bytes, program: bytes | None
    ) -> tuple[UpstreamGrade, bytes | None]:
        if program is None:
            return UpstreamGrade(outcome="missing", iou=0), None
        if not program.decode("utf-8", "replace").strip():
            return UpstreamGrade(outcome="blank", iou=0), None
        candidate = None
        try:
            candidate = self.export(program)
            raw = self._call("score", **{"target.step": target, "candidate.step": candidate})
            iou = _IOU.validate_json(raw, strict=True)
            return UpstreamGrade(outcome="scored", iou=iou), candidate
        except _JobError as exc:
            return UpstreamGrade(
                outcome=exc.outcome,
                iou=0,
                message=str(exc),
                stage=None
                if exc.outcome == "export_error"
                else ("export" if candidate is None else "scoring"),
            ), candidate
        except ValidationError as exc:
            return UpstreamGrade(
                outcome="crash", iou=0, message=str(exc), stage="scoring"
            ), candidate

    def _compile(self, program: bytes) -> _Compile:
        try:
            result = self._call("compile", **{"program.py": program})
        except _JobError as exc:
            return "timeout" if exc.outcome == "timeout" else "crash"
        match result:
            case b"ok":
                return "ok"
            case b"syntax":
                return "syntax"
            case _:
                return "crash"

    def _regrade(
        self, target: bytes, raw: str, program: bytes | None, candidate: bytes | None
    ) -> float:
        inputs = {"target.step": target, "raw.txt": raw.encode("utf-8")}
        if program is not None:
            inputs["program.py"] = program
        if candidate is not None:
            inputs["candidate.step"] = candidate
        return _IOU.validate_json(self._call("regrade", **inputs), strict=True)


@contextmanager
def open_upstream(checkout: Path, *, timeout: float = _SMOKE_TIMEOUT) -> Iterator[Upstream]:
    """Load the scorer from the pinned commit of a local checkout and open it offline.

    For example, `with open_upstream(Path("benchcad")) as upstream:`
    followed by `upstream.extract(raw_response)`.
    """
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("the BenchCAD deadline must be positive and finite")
    with tempfile.TemporaryDirectory(prefix="benchcad-source-") as directory:
        root = Path(directory)
        for name in _SOURCES:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(
                subprocess.check_output(
                    [
                        "/usr/bin/git",
                        "--no-replace-objects",
                        "-C",
                        str(checkout),
                        "show",
                        f"{_UPSTREAM_COMMIT}:{name}",
                    ]
                )
            )
        yield Upstream(root, timeout)


@contextmanager
def _open_qwen_worker(checkout: Path, model_python: Path) -> Iterator[_Worker]:
    with open_upstream(checkout) as upstream, _telemetry_model_process(model_python) as generate:
        yield generate, upstream.extract


@contextmanager
def _open_qwen_grader(checkout: Path) -> Iterator[_GradeWorker]:
    with open_upstream(checkout) as upstream:
        yield upstream.grade, upstream._compile


def _slice_programs(
    stems: Sequence[str], programs: list[CorpusProgram], oracle_rows: Path
) -> list[CorpusProgram]:
    if len(set(stems)) != len(stems):
        raise ValueError("duplicate stems in the C1 slice")
    selected = set(stems)
    by_stem: dict[str, CorpusProgram] = {}
    for program in programs:
        if program.stem not in selected:
            continue
        if program.stem in by_stem:
            raise ValueError(f"duplicate corpus row for {program.stem}")
        by_stem[program.stem] = program
    references: dict[str, tuple[str, str]] = {}
    for line in oracle_rows.read_bytes().splitlines():
        row = json.loads(line)
        stem = row["stem"]
        if stem in references or row["revision"] != benchcad.REVISION:
            raise ValueError(f"duplicate or unpinned C1 oracle row for {stem}")
        references[stem] = row["family"], row["report"]["program_sha256"]
    if by_stem.keys() != selected or references.keys() != selected:
        raise ValueError("the C1 slice, corpus and oracle record IDs differ")
    for stem in stems:
        program = by_stem[stem]
        if (program.family, _sha(program.text.encode("utf-8"))) != references[stem]:
            raise ValueError(f"reference family or program hash differs at {stem}")
    return [by_stem[stem] for stem in sorted(stems)]


def _smoke(checkout: Path, out: Path) -> None:
    programs = _slice_programs(read_stems(_ROOT / SLICE), benchcad.read(), _REFERENCE_ROWS)
    if len(programs) != _SLICE_SIZE:
        raise ValueError(f"the C1 slice has {len(programs)} IDs, expected {_SLICE_SIZE}")
    first: dict[str, CorpusProgram] = {}
    for reference in programs:
        first.setdefault(reference.family, reference)
    out.mkdir(parents=True, exist_ok=False)
    rows = []
    with open_upstream(checkout) as upstream, Sandbox() as sandbox:
        for reference in first.values():
            stem = reference.stem
            target = upstream.export(reference.text.encode("utf-8"))
            imported = sandbox.read_target(target.decode("utf-8"))
            if imported.status is not Status.OK or imported.step_sha256 is None:
                raise RuntimeError(f"{stem}: {imported.status.value}: {imported.message}")
            render = upstream.render(target)
            # A syntactically complete fenced response exercises the upstream extractor.
            raw = f"```python\n{reference.text}\n```"
            program = upstream.extract(raw)
            grade, candidate = upstream._grade_capture(target, program)
            regraded = upstream._regrade(target, raw, program, candidate)
            if grade.outcome != "scored" or candidate is None or grade.iou != regraded:
                raise RuntimeError(f"{stem}: wrapper {grade}, regrader {regraded}")
            gym = sandbox.run(program.decode("utf-8"), dialect="cq")
            (out / f"{stem}.py").write_bytes(program)
            (out / f"{stem}.step").write_bytes(target)
            (out / f"{stem}.candidate.step").write_bytes(candidate)
            (out / f"{stem}.png").write_bytes(render)
            (out / f"{stem}.txt").write_text(dump_text(gym), encoding="utf-8")
            dump_png(gym, out / f"{stem}.gym.png")
            rows.append(
                {
                    "record_id": stem,
                    "family": reference.family,
                    "reference_sha256": _sha(reference.text.encode("utf-8")),
                    "extracted_sha256": _sha(program),
                    "target_sha256": _sha(target),
                    "step_sha256": imported.step_sha256,
                    "render_sha256": _sha(render),
                    "candidate_sha256": _sha(candidate),
                    "upstream_iou": grade.iou,
                    "regrader_iou": regraded,
                }
            )
        versions = upstream._versions
    evidence = {
        "code_gen_revision": benchcad.REVISION,
        "licence": benchcad.LICENCE,
        "upstream_commit": _UPSTREAM_COMMIT,
        "oracle_lock_sha256": _sha(_ORACLE_LOCK.read_bytes()),
        "versions": versions,
        "verified_ids": len(programs),
        "rows": rows,
    }
    (out / "smoke.json").write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n")


def _main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    smoke = commands.add_parser("smoke", help="check slice IDs and capture one target per family")
    smoke.add_argument("--upstream", type=Path, required=True)
    smoke.add_argument("--out", type=Path, required=True)
    generate = commands.add_parser("generate", help="capture one-shot predictions without scoring")
    generate.add_argument("--upstream", type=Path, required=True)
    generate.add_argument("--bundle", type=Path, required=True)
    generate.add_argument("--model-python", type=Path, required=True)
    generate.add_argument("--out", type=Path, required=True)
    generate.add_argument("--record-id", action="append", help="generate only these IDs")
    matched = commands.add_parser(
        "prepare-matched", help="validate and materialize a matched cohort offline"
    )
    matched.add_argument("--cohort", choices=_COHORTS, default="matched")
    matched.add_argument("--out", type=Path, required=True)
    matched.add_argument(
        "--include-api-arms",
        action="store_true",
        help="include the cohort's frozen API replay bundles",
    )
    retries = commands.add_parser(
        "prepare-retries", help="replay 300 frozen API predictions and select retry IDs offline"
    )
    retries.add_argument("--out", type=Path, required=True)
    retry_capture = commands.add_parser(
        "capture-retries", help="capture retries for verified Gym execution failures"
    )
    retry_capture.add_argument("--upstream", type=Path, required=True)
    retry_capture.add_argument("--base", type=Path, required=True)
    retry_capture.add_argument("--rates", type=Path, required=True)
    retry_capture.add_argument("--out", type=Path, required=True)
    retry_grade = commands.add_parser("grade-retries", help="grade retries with pinned BenchCAD")
    retry_grade.add_argument("--upstream", type=Path, required=True)
    retry_grade.add_argument("--capture", type=Path, required=True)
    retry_grade.add_argument("--out", type=Path, required=True)
    retry_replay = commands.add_parser(
        "replay-retries", help="replay frozen retry histories offline"
    )
    retry_replay.add_argument("--capture", type=Path, required=True)
    retry_replay.add_argument("--out", type=Path, required=True)
    qwen = commands.add_parser(
        "prepare-qwen", help="validate and materialize Qwen prompt comparison inputs offline"
    )
    qwen.add_argument("--cohort", choices=_QWEN_COHORTS, required=True)
    qwen.add_argument("--out", type=Path, required=True)
    qwen_capture = commands.add_parser(
        "capture-qwen", help="capture a frozen Qwen prompt arm with token telemetry"
    )
    qwen_capture.add_argument("--upstream", type=Path, required=True)
    qwen_capture.add_argument("--bundle", type=Path, required=True)
    qwen_capture.add_argument("--model-python", type=Path, required=True)
    qwen_capture.add_argument("--arm", choices=_QWEN_ARMS, required=True)
    qwen_capture.add_argument("--out", type=Path, required=True)
    qwen_capture.add_argument(
        "--decision", type=Path, help="passing probe decision for confirmation"
    )
    qwen_grade = commands.add_parser(
        "grade-qwen", help="grade a complete Qwen capture or rebuild it from frozen grades"
    )
    grades = qwen_grade.add_mutually_exclusive_group(required=True)
    grades.add_argument("--upstream", type=Path)
    grades.add_argument(
        "--frozen", type=Path, help="directory with frozen upstream and parse grades"
    )
    qwen_grade.add_argument("--bundle", type=Path, required=True)
    qwen_grade.add_argument("--capture", type=Path, required=True)
    qwen_grade.add_argument("--out", type=Path, required=True)
    qwen_grade.add_argument("--workers", type=int, default=1)
    qwen_grade.add_argument("--record-id", help="grade just this ID after validating all inputs")
    qwen_compare = commands.add_parser(
        "compare-qwen", help="verify and compare frozen Qwen prompt arms offline"
    )
    qwen_compare.add_argument("--frozen", type=Path, required=True)
    qwen_compare.add_argument("--out", type=Path, required=True)
    qwen_compare.add_argument("--replays", type=Path, help="verify fresh replays for these arms")
    compare = commands.add_parser(
        "compare-matched", help="aggregate the frozen matched cohort offline"
    )
    compare.add_argument("--cohort", choices=_COHORTS, default="matched")
    compare.add_argument("--out", type=Path, required=True)
    compare.add_argument("--replays", type=Path, help="check and use the cohort's fresh replays")
    grade = commands.add_parser(
        "grade-matched", help="grade the captured API programs with the pinned upstream helper"
    )
    grade.add_argument("--cohort", choices=_COHORTS, default="matched")
    grade.add_argument("--upstream", type=Path, required=True)
    grade.add_argument("--bundle", type=Path, required=True)
    grade.add_argument("--out", type=Path, required=True)
    grade.add_argument("--workers", type=int, default=1)
    capture = commands.add_parser(
        "capture-matched", help="capture the API arms against a frozen matched cohort"
    )
    capture.add_argument("--cohort", choices=_COHORTS, default="matched")
    capture.add_argument("--upstream", type=Path, required=True)
    capture.add_argument("--bundle", type=Path, required=True)
    capture.add_argument("--out", type=Path, required=True)
    capture.add_argument("--budget-usd", type=Decimal, required=True)
    capture.add_argument(
        "--prior-reserved-usd", type=Decimal, help="prior reservation for the original cohort"
    )
    capture.add_argument(
        "--rate-snapshot", type=Path, help="same dated rates as the expansion probes"
    )
    capture.add_argument("--probes", type=Path, help="the expansion probe output directory")
    capture.add_argument("--workers", type=int, default=_DEFAULT_WORKERS)
    replay = commands.add_parser("replay", help="re-score a frozen bundle offline")
    replay.add_argument("--bundle", type=Path, required=True)
    replay.add_argument("--out", type=Path, required=True)
    replay.add_argument("--record-id", help="score just this ID after validating the bundle")
    replay.add_argument("--workers", type=int)
    replay.add_argument("--score-timeout", type=float, default=DEFAULT_SCORE_TIMEOUT)
    args = parser.parse_args()
    if args.command == "smoke":
        _smoke(args.upstream, args.out)
    elif args.command == "generate":
        try:
            with (
                open_upstream(args.upstream) as upstream,
                _model_process(args.model_python) as model,
            ):
                _capture_predictions(
                    args.bundle,
                    args.out,
                    prompt=upstream._prompt,
                    generate=model,
                    extract=upstream.extract,
                    record_ids=args.record_id,
                )
        except (ValueError, OSError, RuntimeError) as exc:
            parser.error(str(exc))
    elif args.command == "capture-matched":
        try:
            api_key = os.environ.get("OPENAI_API_KEY", "")
            _validate_api_key(api_key)
            _connect().close()  # Validate local configuration before reserving a call.
            with open_upstream(args.upstream) as upstream:
                _capture_matched(
                    args.bundle,
                    args.out,
                    budget=args.budget_usd,
                    prior=args.prior_reserved_usd,
                    workers=args.workers,
                    prompt=upstream._prompt,
                    respond=partial(_respond, api_key=api_key),
                    extract=upstream.extract,
                    cohort=args.cohort,
                    rate_snapshot=args.rate_snapshot,
                    probes=args.probes,
                )
        except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
            parser.error(str(exc))
    elif args.command == "prepare-matched":
        try:
            _prepare_matched(args.out, cohort=args.cohort, include_api_arms=args.include_api_arms)
        except (ValueError, OSError, tarfile.TarError) as exc:
            parser.error(str(exc))
    elif args.command == "prepare-retries":
        try:
            _prepare_retries(args.out)
        except (ValueError, OSError, tarfile.TarError) as exc:
            parser.error(str(exc))
    elif args.command == "capture-retries":
        try:
            api_key = os.environ.get("OPENAI_API_KEY", "")
            _validate_api_key(api_key)
            _connect().close()  # Validate local configuration before reserving a call.
            with open_upstream(args.upstream) as upstream:
                _capture_retries(
                    args.base,
                    args.rates,
                    args.out,
                    transport=partial(_send_response, api_key=api_key),
                    extract=upstream.extract,
                )
        except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
            parser.error(str(exc))
    elif args.command == "grade-retries":
        try:
            with open_upstream(args.upstream) as upstream:
                _grade_retries(
                    args.capture, args.out, extract=upstream.extract, grade=upstream.grade
                )
        except (
            ValueError,
            OSError,
            RuntimeError,
            tarfile.TarError,
            subprocess.CalledProcessError,
        ) as exc:
            parser.error(str(exc))
    elif args.command == "replay-retries":
        try:
            _replay_retries(args.capture, args.out)
        except (ValueError, OSError, RuntimeError, tarfile.TarError) as exc:
            parser.error(str(exc))
    elif args.command == "prepare-qwen":
        try:
            _prepare_qwen(args.out, cohort=args.cohort)
        except (ValueError, OSError, tarfile.TarError) as exc:
            parser.error(str(exc))
    elif args.command == "capture-qwen":
        try:
            _capture_qwen(
                args.bundle,
                args.out,
                arm=args.arm,
                worker=_open_qwen_worker(args.upstream, args.model_python),
                decision=args.decision,
            )
        except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
            parser.error(str(exc))
    elif args.command == "grade-qwen":
        try:
            _grade_qwen(
                args.bundle,
                args.capture,
                args.out,
                worker=None if args.upstream is None else _open_qwen_grader(args.upstream),
                frozen=args.frozen,
                record_id=args.record_id,
                workers=args.workers,
            )
        except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
            parser.error(str(exc))
    elif args.command == "compare-qwen":
        try:
            _compare_qwen(args.frozen, args.out, replays=args.replays)
        except (ValueError, OSError, tarfile.TarError) as exc:
            parser.error(str(exc))
    elif args.command == "compare-matched":
        try:
            _compare_matched(args.out, replays=args.replays, cohort=args.cohort)
        except (ValueError, OSError, tarfile.TarError) as exc:
            parser.error(str(exc))
    elif args.command == "grade-matched":
        try:
            expansion = args.cohort == "expansion"
            with open_upstream(args.upstream) as upstream:
                _grade_matched(
                    args.bundle,
                    args.out,
                    _EXPANSION if expansion else _MATCHED,
                    grade=upstream.grade,
                    workers=args.workers,
                    models=_EXPANSION_MODELS if expansion else _MODELS,
                    controls=() if expansion else ("qwen", "bonsai"),
                )
        except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
            parser.error(str(exc))
    else:
        try:
            _replay(
                args.bundle,
                args.out,
                record_id=args.record_id,
                workers=args.workers,
                score_timeout=args.score_timeout,
            )
        except (ValueError, OSError) as exc:
            parser.error(str(exc))


if __name__ == "__main__":
    _main()
