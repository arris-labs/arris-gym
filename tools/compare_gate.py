"""Profile the serial gate or compare two orders of complete offline gates."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from gate_pytest import PytestReport, canonical_outcomes, compare_reports

type _Mode = Literal["serial", "grouped"]
_ROOT = Path(__file__).resolve().parents[1]
_STAGES = (
    "adr-index",
    "lock",
    "workflows",
    "layers",
    "fixtures",
    "bash-guard",
    "pre-commit",
    "release-check",
    "arris-api",
    "ruff-format",
    "ruff-lint",
    "mypy-coverage",
    "mypy",
    "mypy-cadrecode-inference",
    "pytest",
)
_STAGE_START = re.compile(r"gate: ([a-z-]+)")
_STAGE_END = re.compile(r"gate: ([a-z-]+) elapsed=(\d+)s")


@dataclass(frozen=True)
class _Run:
    name: str
    seconds: float
    reports: dict[str, PytestReport]
    summary: dict[str, object]
    errors: list[str]


def _git_state() -> str:
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=_ROOT, text=True).strip()
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=_ROOT, text=True):
        raise ValueError("gate comparison requires a clean checkout")
    return sha


def _write_json(path: Path, value: object) -> str:
    data = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def _validate_stages(log_path: Path, oracle_stage: str, exitstatus: int) -> dict[str, int]:
    events: list[tuple[str, str]] = []
    times: dict[str, int] = {}
    verdicts: list[str] = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if line == "gate: green" or line.startswith("gate: RED: "):
            verdicts.append(line.removeprefix("gate: "))
        elif match := _STAGE_START.fullmatch(line):
            events.append(("start", match[1]))
        elif match := _STAGE_END.fullmatch(line):
            events.append(("end", match[1]))
            times[match[1]] = int(match[2])
    expected = [(event, name) for name in (*_STAGES, oracle_stage) for event in ("start", "end")]
    if events != expected:
        raise ValueError(f"incomplete gate stages: {events}")
    if len(verdicts) != 1 or (verdicts[0] == "green") != (exitstatus == 0):
        raise ValueError(f"gate verdict {verdicts} differs from exit {exitstatus}")
    return times


def _capture(log_path: Path, env: dict[str, str]) -> tuple[int, float]:
    with log_path.open("w", encoding="utf-8") as log:
        start = time.monotonic()
        with subprocess.Popen(
            ["tools/gate.sh"],
            cwd=_ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        ) as process:
            assert process.stdout is not None
            for line in process.stdout:
                log.write(line)
                log.flush()
                print(line, end="", flush=True)
            return process.wait(), time.monotonic() - start


def _run_gate(
    out: Path, name: str, mode: _Mode, oracle_stage: str, cap: int, assignments: Path | None
) -> _Run:
    out.mkdir()
    log = out / "gate.log"
    print(f"compare gate: {name}", flush=True)
    env = {
        **os.environ,
        "ARRIS_GATE_MODE": mode,
        "ARRIS_GATE_EVIDENCE": str(out),
        "ARRIS_GATE_CAP": str(cap),
        "ARRIS_GATE_ASSIGNMENTS": str(assignments) if assignments is not None else "",
    }
    exitstatus, seconds = _capture(log, env)
    errors: list[str] = []
    if exitstatus:
        errors.append(f"gate exit {exitstatus}")
    summary: dict[str, object] = {
        "name": name,
        "mode": mode,
        "cap": cap if mode == "grouped" else 1,
        "exitstatus": exitstatus,
        "wall_seconds": seconds,
    }
    try:
        summary["stage_seconds"] = _validate_stages(log, oracle_stage, exitstatus)
    except ValueError as error:
        errors.append(str(error))
    reports: dict[str, PytestReport] = {}
    for stage in ("pytest", "oracle"):
        try:
            report = PytestReport.model_validate_json((out / stage / "report.json").read_bytes())
            expected_mode = (
                "collect" if stage == "oracle" and oracle_stage == "collect-oracle" else "run"
            )
            if report.mode != expected_mode:
                raise ValueError(f"expected a {expected_mode} report, got {report.mode}")
            canonical_outcomes(report)
            reports[stage] = report
            if report.exitstatus:
                errors.append(f"{stage} report exit {report.exitstatus}")
        except (OSError, ValueError) as error:
            errors.append(f"{stage} report: {error}")
    summary["counts"] = {
        stage: {
            "selected": len(report.selected),
            "collection_issues": len(report.collection_issues),
            "phase_outcomes": dict(Counter(phase.outcome for phase in report.phases)),
        }
        for stage, report in reports.items()
    }
    summary["outcomes_sha256"] = _write_json(
        out / "outcomes.json",
        {stage: canonical_outcomes(report) for stage, report in reports.items()},
    )
    return _Run(name, seconds, reports, summary, errors)


def _profile(out: Path, report: PytestReport) -> None:
    modules: dict[str, float] = {}
    for phase in report.phases:
        module = phase.nodeid.split("::", 1)[0]
        modules[module] = modules.get(module, 0.0) + phase.duration
    _write_json(
        out / "module-times.json",
        [
            {"module": module, "seconds": seconds}
            for module, seconds in sorted(modules.items(), key=lambda item: (-item[1], item[0]))
        ],
    )


def _compare(runs: list[_Run]) -> list[str]:
    errors: list[str] = []
    for reference, grouped in ((runs[0], runs[1]), (runs[3], runs[2])):
        if grouped.seconds >= reference.seconds:
            errors.append(
                f"{grouped.name} ({grouped.seconds:.3f}s) did not beat "
                f"{reference.name} ({reference.seconds:.3f}s)"
            )
    reference = runs[0]
    for run in runs[1:]:
        for stage, report in reference.reports.items():
            if stage in run.reports:
                try:
                    compare_reports(report, run.reports[stage])
                except ValueError as error:
                    errors.append(f"{run.name} {stage}: {error}")
    return errors


def _main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="fresh evidence directory")
    parser.add_argument(
        "--profile", action="store_true", help="run one serial gate with module timings"
    )
    parser.add_argument("--cap", type=int, default=1, help="maximum live group processes")
    parser.add_argument("--assignments", type=Path, help="JSON mapping group names to modules")
    args = parser.parse_args()
    if args.cap < 1:
        parser.error("--cap must be positive")
    if os.environ.get("PYTEST_ADDOPTS"):
        parser.error("gate comparison requires the repository's pytest options")
    out = args.out.resolve()
    try:
        sha = _git_state()
        cpus = sorted(os.sched_getaffinity(0))
        cap = min(args.cap, len(cpus))
        oracle_python = _ROOT / "tools/oracle/.venv/bin/python"
        oracle_stage = "pytest-oracle" if os.access(oracle_python, os.X_OK) else "collect-oracle"
        assignments = args.assignments.resolve() if args.assignments is not None else None
        assignments_sha = (
            hashlib.sha256(assignments.read_bytes()).hexdigest() if assignments else None
        )
        out.mkdir(parents=True)
        schedule: tuple[tuple[str, _Mode], ...] = (
            (("profile", "serial"),)
            if args.profile
            else (
                ("serial-first", "serial"),
                ("grouped-second", "grouped"),
                ("grouped-first", "grouped"),
                ("serial-second", "serial"),
            )
        )
        runs = [
            _run_gate(out / name, name, mode, oracle_stage, cap, assignments)
            for name, mode in schedule
        ]
        errors = [f"{run.name}: {error}" for run in runs for error in run.errors]
        if args.profile:
            if "pytest" in runs[0].reports:
                _profile(out, runs[0].reports["pytest"])
        else:
            errors.extend(_compare(runs))
        try:
            if _git_state() != sha:
                raise ValueError("checkout SHA changed during gate comparison")
            if (
                assignments
                and hashlib.sha256(assignments.read_bytes()).hexdigest() != assignments_sha
            ):
                raise ValueError("group assignments changed during gate comparison")
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            errors.append(str(error))
        _write_json(
            out / "summary.json",
            {
                "sha": sha,
                "architecture": platform.machine(),
                "cpus": cpus,
                "cpu_count": len(cpus),
                "oracle_mode": oracle_stage,
                "cap": cap,
                "assignments_sha256": assignments_sha,
                "runs": [run.summary for run in runs],
                "errors": errors,
            },
        )
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"compare gate: {error}", file=sys.stderr)
        return 1
    for diagnostic in errors:
        print(f"compare gate: {diagnostic}", file=sys.stderr)
    print(f"compare gate: evidence in {out}", flush=True)
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(_main())
