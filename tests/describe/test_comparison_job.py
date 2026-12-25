"""Verify the comparison worker's isolation, checked readback and failure handling."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import arris
import pytest
from comparison_faults import EXIT_CODE, EXIT_MARKER

from arris_gym import Dialect, Status
from arris_gym.describe._compare import compare
from arris_gym.describe._records import BoundaryGrade
from arris_gym.sandbox import _comparison, _program, _run, _zygote
from arris_gym.sandbox._comparison import ComparisonFrame, ComparisonJob, IncompleteTrim
from arris_gym.sandbox._zygote import JobKind, Outcome, Zygote

_CANDIDATE_PROGRAM = "import arris.build as b\nresult = b.Solid.box((0, 0, 0), (1, 2, 3))"
_TARGET_PROGRAM = "import arris.build as b\nresult = b.Solid.box((0, 0, 1), (2, 3, 5))"
_BOX_TRIM = IncompleteTrim(reason="boundary", entity=("Face", 0))
_UNDECIDED = ComparisonFrame(
    grade=BoundaryGrade.UNDECIDED,
    candidate_failure=None,
    target_failure=None,
    candidate_incomplete_trim=_BOX_TRIM,
    target_incomplete_trim=_BOX_TRIM,
)


def _build(zygote: Zygote, program: str) -> bytes:
    result = _run.run_program(
        zygote, program, Dialect.ARRIS, timeout=_run.DEFAULT_TIMEOUT, memory=_run.DEFAULT_MEMORY
    ).result
    assert result.status is Status.OK, result.message
    assert result.body is not None
    return result.body.data


@pytest.fixture(scope="module")
def bodies() -> tuple[bytes, bytes]:
    """Checked bodies from two distinct program runs."""
    with Zygote() as zygote:
        return _build(zygote, _CANDIDATE_PROGRAM), _build(zygote, _TARGET_PROGRAM)


def test_identical_bytes_with_no_boundary_proof_are_undecided(bodies: tuple[bytes, bytes]) -> None:
    candidate, _ = bodies
    with Zygote() as zygote:
        assert compare(zygote, candidate, candidate) == _UNDECIDED


def test_only_the_comparison_job_gets_both_bodies(
    monkeypatch: pytest.MonkeyPatch, bodies: tuple[bytes, bytes]
) -> None:
    _, target = bodies
    execute = Zygote.execute
    jobs = []

    def trace(
        self: Zygote, kind: JobKind, payload: bytes, *, deadline: float, memory: int
    ) -> Outcome:
        jobs.append((kind, payload, memory))
        return execute(self, kind, payload, deadline=deadline, memory=memory)

    monkeypatch.setattr(Zygote, "execute", trace)
    with Zygote() as zygote:
        candidate = _build(zygote, _CANDIDATE_PROGRAM)
        assert candidate != target
        assert compare(zygote, candidate, target) == _UNDECIDED
        assert _build(zygote, _CANDIDATE_PROGRAM) == candidate
    memory = _run.DEFAULT_MEMORY
    program_job = (
        JobKind.PROGRAM,
        _program.payload(Dialect.ARRIS, _CANDIDATE_PROGRAM.encode()),
        memory,
    )
    body_job = (JobKind.BODY, candidate, memory)
    assert jobs[:2] == jobs[3:] == [program_job, body_job]
    kind, pair, limit = jobs[2]
    assert kind is JobKind.COMPARE_BODIES
    assert limit == memory
    assert ComparisonJob.model_validate_json(pair) == ComparisonJob(
        candidate=candidate, target=target
    )


@pytest.mark.parametrize("side", ["candidate", "target", "both"])
def test_unreadable_body_is_attributed_to_its_side_and_the_next_pair_succeeds(
    bodies: tuple[bytes, bytes], side: str
) -> None:
    bad = b"not a body"
    with pytest.raises(arris.ArrisError) as refused:
        arris.Model().read_body(bad)
    candidate, target = bodies
    with Zygote() as zygote:
        failed = compare(
            zygote,
            bad if side in ("candidate", "both") else candidate,
            bad if side in ("target", "both") else target,
        )
        assert isinstance(failed, ComparisonFrame)
        assert failed.grade is None
        for name, failure in (
            ("candidate", failed.candidate_failure),
            ("target", failed.target_failure),
        ):
            if side in (name, "both"):
                assert failure is not None
                assert failure.status is Status.RUNTIME
                assert failure.message == _program.exception_line(refused.value)
                assert not failure.violations
            else:
                assert failure is None
        assert compare(zygote, *bodies) == _UNDECIDED


@pytest.mark.parametrize("failure_index", [0, 1])
def test_full_checks_use_two_fresh_models_and_keep_the_checker_words(
    monkeypatch: pytest.MonkeyPatch, bodies: tuple[bytes, bytes], failure_index: int
) -> None:
    real_model = arris.Model
    checks = []
    violations = ("first violation\n  face 3", "second violation")

    class Model:
        def __init__(self) -> None:
            self.model = real_model()

        def read_body(self, data: bytes) -> arris.Imported:
            return self.model.read_body(data)

        def check(self, body: arris.Body, level: str) -> arris.Report | SimpleNamespace:
            report = self.model.check(body, level)
            assert report.ok
            checks.append((self.model, level))
            if len(checks) - 1 == failure_index:
                return SimpleNamespace(ok=False, violations=violations)
            return report

    monkeypatch.setattr(arris, "Model", Model)
    payload = ComparisonJob(candidate=bodies[0], target=bodies[1]).model_dump_json().encode()
    with tempfile.TemporaryFile() as output:
        fd = os.memfd_create("comparison-test")
        _program.write_all(fd, payload)
        os.lseek(fd, 0, os.SEEK_SET)
        _comparison.execute(fd, output.fileno())
        output.seek(0)
        frame = ComparisonFrame.model_validate_json(output.read(), strict=True)
    (candidate_model, candidate_level), (target_model, target_level) = checks
    assert candidate_model is not target_model
    assert candidate_level == target_level == "full"
    assert frame.grade is None
    failures = (frame.candidate_failure, frame.target_failure)
    failure = failures[failure_index]
    assert failure is not None
    assert failure.status is Status.CHECKER_FAIL
    assert failure.violations == violations
    assert failures[1 - failure_index] is None


@pytest.mark.parametrize(
    "changes",
    [
        None,
        {"grade": "guessed"},
        {"grade": None},
        {
            "grade": "match",
            "candidate_incomplete_trim": None,
            "target_incomplete_trim": None,
            "candidate_serialization_refusal": {
                "kind": "NativeEncodeError",
                "message": "native JSON write refused",
                "entities": [],
            },
        },
        {"grade": "match", "target_incomplete_trim": None},
        {"grade": "different"},
        {
            "grade": "different",
            "candidate_incomplete_trim": None,
            "target_incomplete_trim": None,
            "candidate_serialization_refusal": {
                "kind": "StaleHandleError",
                "message": "native JSON write refused",
                "entities": [],
            },
        },
        {
            "grade": "different",
            "target_incomplete_trim": None,
            "target_trim_refusal": {
                "kind": "StaleHandleError",
                "message": "native trim query refused",
                "entities": [],
            },
        },
        {"target_incomplete_trim": {"reason": "boundary"}},
        {"target_incomplete_trim": {"reason": "boundary", "entity": ["Face", "0"]}},
        {
            "target_trim_refusal": {
                "kind": "StaleHandleError",
                "message": "native trim query refused",
                "entities": [],
            }
        },
        {"target_failure": {"status": "timeout"}},
        {
            "target_failure": {
                "status": "runtime",
                "message": "readback refused",
                "measures": None,
                "violations": [],
            }
        },
    ],
)
def test_malformed_reply_costs_one_job(
    monkeypatch: pytest.MonkeyPatch, bodies: tuple[bytes, bytes], changes: dict[str, object] | None
) -> None:
    execute = Zygote.execute

    def damage(
        self: Zygote, kind: JobKind, payload: bytes, *, deadline: float, memory: int
    ) -> Outcome:
        outcome = execute(self, kind, payload, deadline=deadline, memory=memory)
        fields = json.loads(outcome.data)
        return replace(
            outcome, data=b"{" if changes is None else json.dumps(fields | changes).encode()
        )

    with Zygote() as zygote:
        with monkeypatch.context() as patch:
            patch.setattr(Zygote, "execute", damage)
            failed = compare(zygote, *bodies)
        assert isinstance(failed, _run.Verdict)
        assert failed.status is Status.CRASH
        assert (
            failed.message == "the comparison worker delivered a result that is not a valid frame"
        )
        assert compare(zygote, *bodies) == _UNDECIDED


def test_comparison_worker_exit_costs_one_job(
    monkeypatch: pytest.MonkeyPatch, bodies: tuple[bytes, bytes]
) -> None:
    monkeypatch.setattr(_zygote, "_ENTRY", "comparison_faults")
    monkeypatch.setitem(_zygote.ENVIRONMENT, "PYTHONPATH", str(Path(__file__).parent))
    with Zygote() as zygote:
        failed = compare(zygote, EXIT_MARKER, bodies[1])
        assert isinstance(failed, _run.Verdict)
        assert failed.status is Status.CRASH
        assert failed.message == f"the comparison worker exited with code {EXIT_CODE}"
        assert compare(zygote, *bodies) == _UNDECIDED


def test_comparison_deadline_costs_one_job(bodies: tuple[bytes, bytes]) -> None:
    with Zygote() as zygote:
        failed = compare(zygote, *bodies, timeout=1e-6)
        assert isinstance(failed, _run.Verdict)
        assert failed.status is Status.TIMEOUT
        assert failed.message == "the comparison worker ran past the 1e-06 s deadline"
        assert compare(zygote, *bodies) == _UNDECIDED
