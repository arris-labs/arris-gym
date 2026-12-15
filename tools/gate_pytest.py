"""Record gate evidence with ``pytest -p gate_pytest --gate-report report.json``."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from typing import Literal, TypedDict

import pytest
from _pytest.skipping import xfailed_key
from pydantic import BaseModel, ConfigDict, Field

type _Mode = Literal["collect", "run"]
type _Phase = Literal["setup", "call", "teardown"]
type _Outcome = Literal["passed", "failed", "skipped", "xfail", "xpass", "strict_xpass"]


class PhaseReport(BaseModel):
    """One pytest phase for an exact node ID, with its duration in seconds."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    nodeid: str
    phase: _Phase
    outcome: _Outcome
    reason: str | None
    duration: float = Field(ge=0, allow_inf_nan=False)


class CollectionIssue(BaseModel):
    """A collector that failed or skipped, distinct from a selected test."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    nodeid: str
    outcome: Literal["failed", "skipped"]
    reason: str


class PytestReport(BaseModel):
    """A pytest session's selection in collection order and its recorded outcomes."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mode: _Mode
    selected: tuple[str, ...]
    collection_finished: bool
    collection_issues: tuple[CollectionIssue, ...]
    phases: tuple[PhaseReport, ...]
    exitstatus: int


class _CanonicalOutcomes(TypedDict):
    mode: _Mode
    exitstatus: int
    collection_issues: list[tuple[str, str, str]]
    cases: dict[str, dict[_Phase, tuple[_Outcome, str | None]]]


def canonical_outcomes(report: PytestReport) -> _CanonicalOutcomes:
    """Return sorted, JSON-ready outcomes without durations.

    Raise ``ValueError`` for incomplete collection, repeated or unknown node
    IDs, or phases inconsistent with collection mode or the setup outcome.

    >>> report = PytestReport(mode="collect", selected=("test_part.py::test_box",),
    ...                       collection_finished=True, collection_issues=(),
    ...                       phases=(), exitstatus=0)
    >>> canonical_outcomes(report)["cases"]
    {'test_part.py::test_box': {}}
    """
    if not report.collection_finished:
        raise ValueError("pytest did not finish selecting tests")
    cases: dict[str, dict[_Phase, tuple[_Outcome, str | None]]] = {}
    for nodeid in sorted(report.selected):
        if nodeid in cases:
            raise ValueError(f"duplicate selected node ID: {nodeid}")
        cases[nodeid] = {}

    if report.mode == "collect" and report.phases:
        raise ValueError("collection-only report contains executed phases")
    for event in report.phases:
        if event.nodeid not in cases:
            raise ValueError(f"phase for unselected node ID: {event.nodeid}")
        phases = cases[event.nodeid]
        if event.phase in phases:
            raise ValueError(f"duplicate phase {event.phase}: {event.nodeid}")
        phases[event.phase] = event.outcome, event.reason

    if report.mode == "run":
        for nodeid, phases in cases.items():
            expected: tuple[_Phase, ...] = ("setup", "call", "teardown")
            if phases.get("setup", (None, None))[0] != "passed":
                expected = ("setup", "teardown")
            if tuple(phases) != expected:
                raise ValueError(
                    f"incomplete or out-of-order phases for {nodeid}: "
                    f"expected {expected}, got {tuple(phases)}"
                )

    return {
        "mode": report.mode,
        "exitstatus": report.exitstatus,
        "collection_issues": sorted(
            (issue.nodeid, issue.outcome, issue.reason) for issue in report.collection_issues
        ),
        "cases": cases,
    }


def compare_reports(reference: PytestReport, candidate: PytestReport) -> None:
    """Raise ``ValueError`` when evidence differs by mode, selected ID, or outcome.

    Both reports must independently contain complete phases for every selected
    case in execution mode. Report and selection order across cases may differ.

    >>> report = PytestReport(mode="collect", selected=("test_part.py::test_box",),
    ...                       collection_finished=True, collection_issues=(),
    ...                       phases=(), exitstatus=0)
    >>> compare_reports(report, report)
    """
    if reference.mode != candidate.mode:
        raise ValueError(f"pytest mode changed: {reference.mode} -> {candidate.mode}")
    before = canonical_outcomes(reference)
    after = canonical_outcomes(candidate)
    reference_cases = before["cases"]
    candidate_cases = after["cases"]
    missing = sorted(reference_cases.keys() - candidate_cases.keys())
    unexpected = sorted(candidate_cases.keys() - reference_cases.keys())
    if missing or unexpected:
        raise ValueError(f"pytest selection changed: missing {missing}, unexpected {unexpected}")
    changed = [
        nodeid for nodeid in reference_cases if reference_cases[nodeid] != candidate_cases[nodeid]
    ]
    if changed:
        raise ValueError(f"pytest phase outcomes changed: {changed}")
    if before["collection_issues"] != after["collection_issues"]:
        raise ValueError("pytest collection issues changed")
    if reference.exitstatus != candidate.exitstatus:
        raise ValueError(
            f"pytest exit status changed: {reference.exitstatus} -> {candidate.exitstatus}"
        )


def _reason(report: pytest.CollectReport | pytest.TestReport) -> str:
    if isinstance(report.longrepr, tuple):
        return report.longrepr[2]
    return report.longreprtext


class _Recorder:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.selected: tuple[str, ...] = ()
        self.collection_finished = False
        self.collection_issues: list[CollectionIssue] = []
        self.phases: list[PhaseReport] = []

    @pytest.hookimpl(trylast=True)
    def pytest_collection_finish(self, session: pytest.Session) -> None:
        self.selected = tuple(item.nodeid for item in session.items)
        self.collection_finished = True

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        if report.outcome != "passed":
            self.collection_issues.append(
                CollectionIssue(
                    nodeid=report.nodeid, outcome=report.outcome, reason=_reason(report)
                )
            )

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_runtest_makereport(
        self, item: pytest.Item, call: pytest.CallInfo[None]
    ) -> Generator[None, pytest.TestReport, pytest.TestReport]:
        report = yield
        outcome: _Outcome = report.outcome
        reason = _reason(report) if report.skipped else None
        if hasattr(report, "wasxfail"):
            outcome = "xfail" if report.skipped else "xpass"
            reason = report.wasxfail
        elif report.failed and report.when == "call" and call.excinfo is None:
            # Pytest attaches wasxfail to non-strict XPASS only. Read the
            # already evaluated mark used to produce the strict-XPASS failure.
            xfailed = item.stash.get(xfailed_key, None)
            if xfailed is not None and xfailed.strict and not item.config.getoption("runxfail"):
                outcome, reason = "strict_xpass", xfailed.reason
        self.phases.append(
            PhaseReport(
                nodeid=report.nodeid,
                phase=report.when,
                outcome=outcome,
                reason=reason,
                duration=report.duration,
            )
        )
        return report

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_sessionfinish(self, session: pytest.Session) -> Generator[None, None, None]:
        yield
        evidence = PytestReport(
            mode="collect" if session.config.getoption("collectonly") else "run",
            selected=self.selected,
            collection_finished=self.collection_finished,
            collection_issues=tuple(self.collection_issues),
            phases=tuple(self.phases),
            exitstatus=session.exitstatus,
        )
        self.path.write_text(evidence.model_dump_json() + "\n", encoding="utf-8")


def pytest_addoption(parser: pytest.Parser) -> None:
    """Register the optional path for a typed gate report."""
    parser.addoption(
        "--gate-report", type=Path, help="write typed pytest gate evidence to this path"
    )


def pytest_configure(config: pytest.Config) -> None:
    """Activate recording for a session with a gate report path."""
    path: Path | None = config.getoption("--gate-report")
    if path is not None:
        config.pluginmanager.register(_Recorder(path))
