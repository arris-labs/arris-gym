"""Run fixed pytest groups and verify their selection against complete collection."""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import selectors
import signal
import subprocess
import sys
import time
from collections import deque
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from types import FrameType

from pydantic import TypeAdapter

from gate_pytest import PytestReport, canonical_outcomes

# Configuration verified by the paired gate comparisons (ADR-0056).
DEFAULT_CAP = 3
DEFAULT_ASSIGNMENTS = Path(__file__).with_name("gate-groups.json").resolve()
_COMPOUND = "tests/test_benchcad_compound_replay.py"
_PYTHONPATH = str(Path(__file__).resolve().parent)
_PR_SET_CHILD_SUBREAPER = 36  # Linux prctl(2), to adopt and reap detached test descendants.


@dataclass(frozen=True)
class _Job:
    name: str
    modules: tuple[str, ...] = ()
    expected: tuple[str, ...] | None = None  # None selects complete collection.


@dataclass(frozen=True)
class _Result:
    job: _Job
    returncode: int | None
    seconds: float
    report: PytestReport | None
    error: str | None


@dataclass(frozen=True)
class _Child:
    job: _Job
    process: subprocess.Popen[bytes]
    started: float


def _assignments(path: Path) -> tuple[dict[str, str], tuple[str, ...]]:
    groups = TypeAdapter(dict[str, list[str]]).validate_json(path.read_bytes())
    assignments = {_COMPOUND: "compound"}
    for name, modules in groups.items():
        if name in {"collection", "compound", "default"} or not re.fullmatch(
            r"[a-z][a-z0-9_-]*", name
        ):
            raise ValueError(f"invalid group name: {name!r}")
        for module in modules:
            if module in assignments:
                raise ValueError(f"module assigned twice: {module}")
            assignments[module] = name
    return assignments, ("compound", *groups, "default")


def _group_jobs(
    selected: tuple[str, ...], assignments: dict[str, str], names: tuple[str, ...]
) -> list[_Job]:
    ids: dict[str, list[str]] = {name: [] for name in names}
    modules: dict[str, dict[str, None]] = {name: {} for name in names}
    for nodeid in selected:
        module = nodeid.split("::", 1)[0]
        group = assignments.get(module, "default")
        ids[group].append(nodeid)
        modules[group][module] = None
    return [_Job(name, tuple(modules[name]), tuple(ids[name])) for name in names if ids[name]]


def _start(job: _Job, directory: Path) -> subprocess.Popen[bytes]:
    temporary = directory / "tmp"
    temporary.mkdir(parents=True)
    env = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(filter(None, (_PYTHONPATH, os.environ.get("PYTHONPATH")))),
        "TMPDIR": str(temporary),
        "HYPOTHESIS_STORAGE_DIRECTORY": str(directory / "hypothesis"),
    }
    args = [
        sys.executable,
        "-m",
        "pytest",
        "-p",
        "gate_pytest",
        "--gate-report",
        str(directory / "report.json"),
        "--basetemp",
        str(directory / "pytest-tmp"),
        "-o",
        f"cache_dir={directory / 'pytest-cache'}",
        "-m",
        "not oracle",
    ]
    args.extend(["--collect-only"] if job.expected is None else ["--", *job.modules])
    with (directory / "pytest.log").open("wb") as log:
        return subprocess.Popen(
            args, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True
        )


def _finish(child: _Child, directory: Path, collection: PytestReport | None) -> _Result:
    job = child.job
    code = child.process.wait()
    seconds = time.monotonic() - child.started
    try:
        report = PytestReport.model_validate_json((directory / "report.json").read_bytes())
        if report.exitstatus != code:
            raise ValueError(
                f"report exit status {report.exitstatus} differs from process exit {code}"
            )
        canonical_outcomes(report)
        if collection is None:
            if report.mode != "collect":
                raise ValueError("expected a collection report")
        else:
            if report.mode != "run":
                raise ValueError("expected an execution report")
            if report.selected != job.expected:
                assert job.expected is not None
                missing = sorted(set(job.expected) - set(report.selected))
                unexpected = sorted(set(report.selected) - set(job.expected))
                raise ValueError(f"selection changed: missing {missing}, unexpected {unexpected}")
            if any(issue not in collection.collection_issues for issue in report.collection_issues):
                raise ValueError("unexpected collection issue during group execution")
    except (OSError, ValueError) as error:
        return _Result(job, code, seconds, None, f"pytest exit {code}, invalid report: {error}")
    return _Result(job, code, seconds, report, f"pytest exit {code}" if code else None)


def _kill_group(process: subprocess.Popen[bytes]) -> None:
    with suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGKILL)


def _reap_detached_children() -> None:
    # The scheduler is the sole reaper of its adopted children. A PID here
    # stays reserved until waitpid, even if the child exits before the signal.
    children = Path("/proc/thread-self/children")
    while True:
        for child_pid in children.read_text().split():
            with suppress(ProcessLookupError):
                os.kill(int(child_pid), signal.SIGKILL)
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return
        if pid == 0:
            time.sleep(0.01)


class _Interrupted(Exception):
    pass


class _Scheduler:
    def __init__(self, out: Path, cap: int, started: float) -> None:
        self.out = out
        self.cap = cap
        self.started = started
        self.first_failure_seconds: float | None = None
        self.signum: int | None = None

    def interrupt(self, signum: int, _frame: FrameType | None) -> None:
        # Record the signal so cleanup cannot run halfway through spawning.
        self.signum = signum

    def _finished(self, result: _Result) -> None:
        name = result.job.name
        if result.error is None:
            print(f"gate pytest: {name}: passed", flush=True)
            return
        if self.first_failure_seconds is None:
            self.first_failure_seconds = time.monotonic() - self.started
        print(f"gate pytest: {name}: {result.error}", flush=True)
        log = self.out / name / "pytest.log"
        if log.is_file():
            print(log.read_text(errors="replace"), end="", flush=True)

    def run(self, jobs: list[_Job], collection: PytestReport | None = None) -> list[_Result]:
        pending = deque(jobs)
        completed: dict[str, _Result] = {}
        live: dict[int, _Child] = {}
        with selectors.DefaultSelector() as selector:
            try:
                while pending or live:
                    if self.signum is not None:
                        raise _Interrupted
                    while pending and len(live) < self.cap and self.signum is None:
                        job = pending.popleft()
                        started = time.monotonic()
                        try:
                            process = _start(job, self.out / job.name)
                            try:
                                fd = os.pidfd_open(process.pid)
                            except OSError:
                                _kill_group(process)
                                process.wait()
                                raise
                        except OSError as error:
                            result = _Result(
                                job, None, time.monotonic() - started, None, str(error)
                            )
                            completed[job.name] = result
                            self._finished(result)
                            continue
                        live[fd] = _Child(job, process, started)
                        selector.register(fd, selectors.EVENT_READ)
                    if not live:
                        continue
                    for key, _ in selector.select(timeout=0.1):
                        child = live[key.fd]
                        result = _finish(child, self.out / child.job.name, collection)
                        selector.unregister(key.fd)
                        os.close(key.fd)
                        del live[key.fd]
                        completed[child.job.name] = result
                        self._finished(result)
            finally:
                for child in live.values():
                    _kill_group(child.process)
                for fd, child in live.items():
                    child.process.wait()
                    os.close(fd)
        return [completed[job.name] for job in jobs]


def _write_summary(out: Path, scheduler: _Scheduler, cpus: int, results: list[_Result]) -> int:
    red = [result.job.name for result in results if result.error is not None]
    summary = {
        "cap": scheduler.cap,
        "cpu_count": cpus,
        "first_failure_seconds": scheduler.first_failure_seconds,
        "groups": [
            {
                "name": result.job.name,
                "modules": result.job.modules,
                "exitstatus": result.returncode,
                "seconds": result.seconds,
                "error": result.error,
            }
            for result in results
        ],
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        "gate pytest: summary: "
        + ", ".join(f"{item.job.name}={'red' if item.error else 'green'}" for item in results),
        flush=True,
    )
    return int(bool(red))


def _run(args: argparse.Namespace, started: float) -> int:
    assignments, names = _assignments(args.assignments)
    out = args.out.resolve()
    out.mkdir(parents=True)
    cpus = len(os.sched_getaffinity(0))
    scheduler = _Scheduler(out, min(args.cap, cpus), started)
    prctl = ctypes.CDLL(None, use_errno=True).prctl
    if prctl(_PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0) != 0:
        errno = ctypes.get_errno()
        raise OSError(errno, os.strerror(errno))
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, scheduler.interrupt)
    try:
        results = scheduler.run([_Job("collection")])
        reference = results[0].report
        if results[0].error is None and reference is not None:
            jobs = _group_jobs(reference.selected, assignments, names)
            groups = scheduler.run(jobs, reference)
            results.extend(groups)
            reports = [result.report for result in groups if result.report is not None]
            if len(reports) == len(groups):
                merged = PytestReport(
                    mode="run",
                    selected=reference.selected,
                    collection_finished=True,
                    # A module can skip before producing any node IDs.
                    collection_issues=reference.collection_issues,
                    phases=tuple(phase for report in reports for phase in report.phases),
                    exitstatus=int(any(result.error is not None for result in groups)),
                )
                (out / "report.json").write_text(merged.model_dump_json() + "\n", encoding="utf-8")
        if scheduler.signum is not None:
            raise _Interrupted
        return _write_summary(out, scheduler, cpus, results)
    except _Interrupted:
        assert scheduler.signum is not None
        print(f"gate pytest: interrupted by {signal.Signals(scheduler.signum).name}", flush=True)
        return 128 + scheduler.signum
    finally:
        _reap_detached_children()


def _main() -> int:
    started = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="fresh evidence directory")
    parser.add_argument("--cap", type=int, default=DEFAULT_CAP, help="maximum live group processes")
    parser.add_argument(
        "--assignments",
        type=Path,
        default=DEFAULT_ASSIGNMENTS,
        help="JSON mapping group names to modules",
    )
    args = parser.parse_args()
    if args.cap < 1:
        parser.error("--cap must be positive")
    try:
        return _run(args, started)
    except (OSError, ValueError) as error:
        print(f"gate pytest: {error}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(_main())
