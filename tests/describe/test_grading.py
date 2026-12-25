"""Grade the frozen reconstruction attempts and account for every outcome."""

from __future__ import annotations

import hashlib
import json
from fractions import Fraction
from pathlib import Path

import arris
import pytest
from comparison_faults import (
    EXIT_CODE,
    EXIT_MARKER,
    READBACK_ENTITY,
    READBACK_MARKER,
    READBACK_MESSAGE,
    TRIM_MARKER,
    TRIM_MESSAGE,
    UNCHECKED_MARKER,
    WRITE_MARKER,
    WRITE_MESSAGE,
)
from hypothesis import example, given, settings
from hypothesis import strategies as st
from test_rebuild import _FIXTURES, _frame, _rebuild_program

from arris_gym import Sandbox, run
from arris_gym.describe import _grading
from arris_gym.describe._grading import Attempt, grade_attempts
from arris_gym.describe._json import encode
from arris_gym.describe._records import BoundaryGrade
from arris_gym.sandbox import _program, _zygote
from arris_gym.sandbox._comparison import ComparisonFrame, IncompleteTrim
from arris_gym.sandbox._zygote import Zygote
from arris_gym.sandbox.outcome import ArrisRefusal, BodyRef, ExecResult, Status


def _program_text(slug: str) -> str:
    return (_FIXTURES / slug / "program.py").read_text(encoding="utf-8")


def _attempt(source: str, text: str, target: ExecResult) -> Attempt:
    return Attempt(source, "MIT", run(text), target)


def _frozen_attempts(sandbox: Sandbox, worker: Zygote) -> tuple[Attempt, ...]:
    slugs = ("plate-4001", "plate-4002", "cylinder")
    targets = {slug: sandbox.run(_program_text(slug)) for slug in slugs}
    descriptions = {slug: encode(_frame(worker, target)) for slug, target in targets.items()}
    assert len(set(descriptions.values())) == len(slugs)
    rebuilds = {slug: sandbox.run(_rebuild_program(descriptions[slug])) for slug in slugs}
    return (
        *(Attempt(f"{slug}/program.py", "MIT", rebuilds[slug], targets[slug]) for slug in slugs),
        Attempt("plate-4002/program.py", "MIT", rebuilds["plate-4002"], targets["plate-4001"]),
        Attempt(
            "syntax/program.py", "MIT", sandbox.run(_program_text("syntax")), targets["cylinder"]
        ),
    )


@pytest.fixture(scope="module")
def checked_cylinder() -> ExecResult:
    """The checked radius-two cylinder used in the grading controls."""
    outcome = run(_program_text("cylinder"))
    assert outcome.status is Status.OK, outcome.message
    return outcome


def _frozen_grades_digest() -> str:
    with Sandbox() as sandbox, Zygote() as worker:
        attempts = _frozen_attempts(sandbox, worker)
        table = grade_attempts(worker, attempts)
    assert [row.source for row in table.rows] == [
        "plate-4001/program.py",
        "plate-4002/program.py",
        "cylinder/program.py",
        "plate-4002/program.py",
        "syntax/program.py",
    ]
    assert [row.grade for row in table.rows] == [
        BoundaryGrade.MATCH,
        BoundaryGrade.MATCH,
        BoundaryGrade.MATCH,
        BoundaryGrade.DIFFERENT,
        None,
    ]
    assert [row.credit for row in table.rows] == [1, 1, 1, 0, 0]
    assert table.counts == {
        "candidate": {"ok": 4, "syntax": 1},
        "target": {"ok": 5},
        "candidate_readback_failure": {},
        "target_readback_failure": {},
        "candidate_serialization_refusal": {},
        "target_serialization_refusal": {},
        "candidate_trim_refusal": {},
        "target_trim_refusal": {},
        "candidate_incomplete_trim": {},
        "target_incomplete_trim": {},
        "worker_failure": {},
        "grade": {"match": 3, "different": 1},
    }
    assert table.lower_bound == Fraction(3, 5)
    assert not table.publication_blocked

    for row, attempt in zip(table.rows, attempts, strict=True):
        data = json.loads(row.model_dump_json())
        assert data["grading_version"] == 4
        assert data["licence"] == "MIT"
        for side, outcome in (("candidate", attempt.candidate), ("target", attempt.target)):
            assert data[side] == {
                **outcome.model_dump(mode="json", exclude={"body", "seconds"}),
                "body_sha256": outcome.body.sha256 if outcome.body is not None else None,
            }
    assert table.rows[4].candidate.message == (
        '  File "<program>", line 1\n    if\n      ^\nSyntaxError: invalid syntax'
    )

    hasher = hashlib.sha256()
    for row in table.rows:
        # ADR-0011 keeps Gym's own version in the row but outside the digest.
        data = row.model_dump(
            mode="json",
            exclude={
                "candidate": {"versions": {"arris_gym"}},
                "target": {"versions": {"arris_gym"}},
            },
        )
        line = json.dumps(
            data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        )
        hasher.update(line.encode("utf-8") + b"\n")
    return hasher.hexdigest()


def test_five_frozen_attempts_reproduce_the_grades_digest() -> None:
    digest = _frozen_grades_digest()
    assert _frozen_grades_digest() == digest
    assert digest == json.loads((_FIXTURES / "digests.json").read_bytes())["grades_sha256"]


def test_grade_counts_and_credit_follow_validated_comparison_frames(
    monkeypatch: pytest.MonkeyPatch, checked_cylinder: ExecResult
) -> None:
    attempts = (
        _attempt("cylinder/program.py", _program_text("cylinder"), checked_cylinder),
        _attempt(
            "cylinder-shifted/program.py", _program_text("cylinder-shifted"), checked_cylinder
        ),
        _attempt("tied-caps/program.py", _program_text("tied-caps"), checked_cylinder),
    )
    grades = (BoundaryGrade.MATCH, BoundaryGrade.DIFFERENT, BoundaryGrade.UNDECIDED)
    replies = iter(
        ComparisonFrame(grade=grade, candidate_failure=None, target_failure=None)
        for grade in grades
    )
    monkeypatch.setattr(_grading, "compare", lambda *_: next(replies))
    with Zygote() as worker:
        table = grade_attempts(worker, attempts)
    assert tuple(row.grade for row in table.rows) == grades
    assert [row.credit for row in table.rows] == [1, 0, 0]
    assert table.counts["grade"] == {"match": 1, "different": 1, "undecided": 1}
    assert table.lower_bound == Fraction(1, 3)
    assert not table.publication_blocked


def test_failed_builds_skip_comparison_and_keep_diagnostics(
    monkeypatch: pytest.MonkeyPatch, checked_cylinder: ExecResult
) -> None:
    refusal_fixture = _FIXTURES.parent / "sandbox/arris-refusal-fillet"
    refused = run((refusal_fixture / "program.py").read_text(encoding="utf-8"))
    expected = json.loads((refusal_fixture / "expected.json").read_bytes())["refusal"]
    violations = ("first violation\n  face 3", "second violation")
    diagnostic = checked_cylinder.model_copy(
        update={"status": Status.CHECKER_FAIL, "measures": None, "violations": violations}
    )

    def unexpected(*_: object) -> None:
        pytest.fail("a failed build reached comparison")

    monkeypatch.setattr(_grading, "compare", unexpected)
    with Zygote() as worker:
        table = grade_attempts(
            worker,
            (
                Attempt("checker diagnostic", "MIT", diagnostic, checked_cylinder),
                Attempt(
                    "sandbox/arris-refusal-fillet/program.py", "MIT", checked_cylinder, refused
                ),
            ),
        )
    first, second = table.rows
    assert first.candidate.status is Status.CHECKER_FAIL
    assert first.candidate.violations == violations
    assert diagnostic.body is not None
    assert first.candidate.body_sha256 == diagnostic.body.sha256
    assert second.target.status is Status.ARRIS_REFUSAL
    assert second.target.message == expected["message"]
    assert second.target.refusal is not None
    assert second.target.refusal.model_dump(mode="json") == expected
    assert all(row.grade is None and row.credit == 0 for row in table.rows)
    assert table.counts["candidate"] == {"ok": 1, "checker_fail": 1}
    assert table.counts["target"] == {"arris_refusal": 1, "ok": 1}
    assert table.lower_bound == 0
    assert table.publication_blocked


def test_invalid_target_readback_blocks_publication(checked_cylinder: ExecResult) -> None:
    bad = b"not a body"
    with pytest.raises(arris.ArrisError) as refused:
        arris.Model().read_body(bad)
    invalid = checked_cylinder.model_copy(update={"body": BodyRef.of(bad)})
    with Zygote() as worker:
        table = grade_attempts(
            worker,
            (
                Attempt("unreadable target", "MIT", checked_cylinder, invalid),
                Attempt("unreadable candidate", "MIT", invalid, checked_cylinder),
            ),
        )
    target_row, candidate_row = table.rows
    target_failure = target_row.target_readback_failure
    candidate_failure = candidate_row.candidate_readback_failure
    assert target_failure is not None
    assert candidate_failure == target_failure
    assert target_failure.status is Status.RUNTIME
    assert target_failure.message == _program.exception_line(refused.value)
    assert target_failure.refusal == ArrisRefusal(
        kind=type(refused.value).__name__, message=str(refused.value), entities=()
    )
    assert target_row.candidate_readback_failure is None
    assert candidate_row.target_readback_failure is None
    assert target_row.target.status is Status.OK
    assert target_row.target.body_sha256 == hashlib.sha256(bad).hexdigest()
    assert all(row.grade is None and row.credit == 0 for row in table.rows)
    assert table.counts["target_readback_failure"] == {"runtime": 1}
    assert table.counts["candidate_readback_failure"] == {"runtime": 1}
    assert table.counts["worker_failure"] == {}
    assert table.publication_blocked


def test_readback_refusal_keeps_native_entity_text(
    monkeypatch: pytest.MonkeyPatch, checked_cylinder: ExecResult
) -> None:
    monkeypatch.setattr(_zygote, "_ENTRY", "comparison_faults")
    monkeypatch.setitem(_zygote.ENVIRONMENT, "PYTHONPATH", str(Path(__file__).parent))
    marked = checked_cylinder.model_copy(update={"body": BodyRef.of(READBACK_MARKER)})
    with Zygote() as worker:
        table = grade_attempts(
            worker, (Attempt("readback refusal", "MIT", checked_cylinder, marked),)
        )
    (row,) = table.rows
    assert row.grade is None
    assert row.credit == 0
    assert row.target_readback_failure is not None
    assert row.target_readback_failure.status is Status.RUNTIME
    assert row.target_readback_failure.refusal == ArrisRefusal(
        kind="BodyPrecisionError", message=READBACK_MESSAGE, entities=(READBACK_ENTITY,)
    )
    assert row.candidate_readback_failure is None
    assert table.publication_blocked


def test_incomplete_trim_evidence_is_retained_and_counted_by_side(
    checked_cylinder: ExecResult,
) -> None:
    tied_caps = run(_program_text("tied-caps"))
    assert tied_caps.status is Status.OK
    with Zygote() as worker:
        table = grade_attempts(
            worker,
            (
                Attempt("candidate tied-caps", "MIT", tied_caps, checked_cylinder),
                Attempt("target tied-caps", "MIT", checked_cylinder, tied_caps),
                Attempt("both tied-caps", "MIT", tied_caps, tied_caps),
                Attempt("complete trim evidence", "MIT", checked_cylinder, checked_cylinder),
            ),
        )
    expected = IncompleteTrim(reason="boundary", entity=("Face", 0))
    for row, sides in zip(
        table.rows, [("candidate",), ("target",), ("candidate", "target"), ()], strict=True
    ):
        data = json.loads(row.model_dump_json())
        assert row.candidate_trim_refusal is row.target_trim_refusal is None
        assert row.candidate_serialization_refusal is row.target_serialization_refusal is None
        assert row.candidate_readback_failure is row.target_readback_failure is None
        assert row.worker_failure is None
        if sides:
            assert row.grade is BoundaryGrade.UNDECIDED
            assert row.credit == 0
        else:
            assert row.grade is BoundaryGrade.MATCH
            assert row.credit == 1
        for side in ("candidate", "target"):
            key = f"{side}_incomplete_trim"
            if side in sides:
                assert getattr(row, key) == expected
                assert data[key] == {"reason": "boundary", "entity": ["Face", 0]}
            else:
                assert getattr(row, key) is None
                assert key not in data
    assert table.counts["candidate_incomplete_trim"] == {"boundary": 2}
    assert table.counts["target_incomplete_trim"] == {"boundary": 2}
    assert not table.publication_blocked


@pytest.mark.parametrize(("slug", "face"), [("plate-blind-bore", 6), ("plate-cavity", 4)])
def test_witnessed_difference_retains_incomplete_trim_in_rows_and_counts(
    slug: str, face: int
) -> None:
    plate = run(_program_text("plate-4001"))
    variant = run(_program_text(slug))
    assert plate.status is variant.status is Status.OK
    with Zygote() as worker:
        table = grade_attempts(
            worker,
            (
                Attempt(f"{slug}/program.py", "MIT", variant, plate),
                Attempt("plate-4001/program.py", "MIT", plate, variant),
            ),
        )
    expected = IncompleteTrim(reason="boundary", entity=("Face", face))
    for row, side in zip(table.rows, ("candidate", "target"), strict=True):
        assert row.grade is BoundaryGrade.DIFFERENT
        assert row.credit == 0
        data = json.loads(row.model_dump_json())
        for name in ("candidate", "target"):
            key = f"{name}_incomplete_trim"
            if name == side:
                assert getattr(row, key) == expected
                assert data[key] == {"reason": "boundary", "entity": ["Face", face]}
            else:
                assert getattr(row, key) is None
                assert key not in data
    assert table.counts["candidate_incomplete_trim"] == {"boundary": 1}
    assert table.counts["target_incomplete_trim"] == {"boundary": 1}
    assert table.counts["grade"] == {"different": 2}
    assert table.lower_bound == 0
    assert not table.publication_blocked


@pytest.mark.parametrize(
    ("marker", "field", "message"),
    [
        (TRIM_MARKER, "trim_refusal", TRIM_MESSAGE),
        (WRITE_MARKER, "serialization_refusal", WRITE_MESSAGE),
        (UNCHECKED_MARKER, None, None),
    ],
)
def test_refusal_or_unchecked_report_prevents_the_local_witness(
    monkeypatch: pytest.MonkeyPatch, marker: bytes, field: str | None, message: str | None
) -> None:
    plate = run(_program_text("plate-4001"))
    variant = run(_program_text("plate-cavity"))
    assert plate.status is variant.status is Status.OK
    assert variant.body is not None
    marked = variant.model_copy(update={"body": BodyRef.of(marker + variant.body.data)})
    monkeypatch.setattr(_zygote, "_ENTRY", "comparison_faults")
    monkeypatch.setitem(_zygote.ENVIRONMENT, "PYTHONPATH", str(Path(__file__).parent))
    with Zygote() as worker:
        table = grade_attempts(
            worker,
            (
                Attempt("faulted candidate", "MIT", marked, plate),
                Attempt("faulted target", "MIT", plate, marked),
                Attempt("plate-cavity/program.py", "MIT", variant, plate),
            ),
        )
    candidate, target, control = table.rows
    assert candidate.grade is target.grade is BoundaryGrade.UNDECIDED
    assert control.grade is BoundaryGrade.DIFFERENT
    assert candidate.candidate_incomplete_trim is candidate.target_incomplete_trim is None
    assert target.candidate_incomplete_trim is target.target_incomplete_trim is None
    if field is not None:
        assert message is not None
        expected = ArrisRefusal(kind="StaleHandleError", message=message, entities=("+f0",))
        assert getattr(candidate, f"candidate_{field}") == expected
        assert getattr(target, f"target_{field}") == expected
        assert getattr(candidate, f"target_{field}") is None
        assert getattr(target, f"candidate_{field}") is None
        assert table.counts[f"candidate_{field}"] == {"StaleHandleError": 1}
        assert table.counts[f"target_{field}"] == {"StaleHandleError": 1}
    assert table.counts["grade"] == {"undecided": 2, "different": 1}
    assert table.lower_bound == 0


@pytest.mark.parametrize("side", ["candidate", "target", "both"])
def test_native_trim_query_refusal_retains_diagnostic_and_the_next_grade(
    monkeypatch: pytest.MonkeyPatch, checked_cylinder: ExecResult, side: str
) -> None:
    monkeypatch.setattr(_zygote, "_ENTRY", "comparison_faults")
    monkeypatch.setitem(_zygote.ENVIRONMENT, "PYTHONPATH", str(Path(__file__).parent))
    assert checked_cylinder.body is not None
    marked = checked_cylinder.model_copy(
        update={"body": BodyRef.of(TRIM_MARKER + checked_cylinder.body.data)}
    )
    candidate = marked if side in ("candidate", "both") else checked_cylinder
    target = marked if side in ("target", "both") else checked_cylinder
    with Zygote() as worker:
        table = grade_attempts(
            worker,
            (
                Attempt("trim query refusal", "MIT", candidate, target),
                Attempt("cylinder/program.py", "MIT", checked_cylinder, checked_cylinder),
            ),
        )
    row, next_row = table.rows
    assert row.grade is BoundaryGrade.UNDECIDED
    assert row.credit == 0
    assert row.candidate_readback_failure is row.target_readback_failure is None
    assert row.candidate_serialization_refusal is row.target_serialization_refusal is None
    assert row.candidate_incomplete_trim is row.target_incomplete_trim is None
    assert row.worker_failure is None
    refusal = ArrisRefusal(kind="StaleHandleError", message=TRIM_MESSAGE, entities=("-f0",))
    data = json.loads(row.model_dump_json())
    for name in ("candidate", "target"):
        key = f"{name}_trim_refusal"
        if side in (name, "both"):
            assert getattr(row, key) == refusal
            assert data[key] == refusal.model_dump(mode="json")
            assert table.counts[key] == {"StaleHandleError": 1}
        else:
            assert getattr(row, key) is None
            assert key not in data
            assert table.counts[key] == {}
    assert next_row.grade is BoundaryGrade.MATCH
    assert next_row.candidate_trim_refusal is next_row.target_trim_refusal is None
    assert next_row.credit == 1
    assert table.counts["grade"] == {"match": 1, "undecided": 1}
    assert table.lower_bound == Fraction(1, 2)
    assert not table.publication_blocked


@pytest.mark.parametrize("side", ["candidate", "target", "both"])
def test_json_write_refusal_is_undecided_and_retains_native_diagnostic_by_side(
    monkeypatch: pytest.MonkeyPatch, checked_cylinder: ExecResult, side: str
) -> None:
    monkeypatch.setattr(_zygote, "_ENTRY", "comparison_faults")
    monkeypatch.setitem(_zygote.ENVIRONMENT, "PYTHONPATH", str(Path(__file__).parent))
    assert checked_cylinder.body is not None
    marked = checked_cylinder.model_copy(
        update={"body": BodyRef.of(WRITE_MARKER + checked_cylinder.body.data)}
    )
    candidate = marked if side in ("candidate", "both") else checked_cylinder
    target = marked if side in ("target", "both") else checked_cylinder
    with Zygote() as worker:
        table = grade_attempts(
            worker,
            (
                Attempt("native JSON write refusal", "MIT", candidate, target),
                Attempt("cylinder/program.py", "MIT", checked_cylinder, checked_cylinder),
            ),
        )
    row, next_row = table.rows
    assert row.grade is BoundaryGrade.UNDECIDED
    assert row.credit == 0
    assert row.candidate_readback_failure is row.target_readback_failure is None
    assert row.worker_failure is None
    # Face 0 of the constructed cylinder is its downward-facing cap.
    refusal = ArrisRefusal(kind="StaleHandleError", message=WRITE_MESSAGE, entities=("-f0",))
    data = json.loads(row.model_dump_json())
    for name in ("candidate", "target"):
        key = f"{name}_serialization_refusal"
        if side in (name, "both"):
            assert getattr(row, key) == refusal
            assert data[key] == refusal.model_dump(mode="json")
            assert table.counts[key] == {"StaleHandleError": 1}
        else:
            assert getattr(row, key) is None
            assert key not in data
            assert table.counts[key] == {}
    assert next_row.grade is BoundaryGrade.MATCH
    assert next_row.candidate_serialization_refusal is next_row.target_serialization_refusal is None
    assert next_row.credit == 1
    assert table.counts["grade"] == {"match": 1, "undecided": 1}
    assert table.lower_bound == Fraction(1, 2)
    assert not table.publication_blocked


def test_unchecked_full_report_leaves_an_otherwise_proved_pair_undecided(
    monkeypatch: pytest.MonkeyPatch, checked_cylinder: ExecResult
) -> None:
    monkeypatch.setattr(_zygote, "_ENTRY", "comparison_faults")
    monkeypatch.setitem(_zygote.ENVIRONMENT, "PYTHONPATH", str(Path(__file__).parent))
    assert checked_cylinder.body is not None
    unchecked = checked_cylinder.model_copy(
        update={"body": BodyRef.of(UNCHECKED_MARKER + checked_cylinder.body.data)}
    )
    with Zygote() as worker:
        table = grade_attempts(
            worker,
            (
                Attempt("unchecked candidate", "MIT", unchecked, checked_cylinder),
                Attempt("unchecked target", "MIT", checked_cylinder, unchecked),
                Attempt("cylinder/program.py", "MIT", checked_cylinder, checked_cylinder),
            ),
        )
    assert [row.grade for row in table.rows] == [
        BoundaryGrade.UNDECIDED,
        BoundaryGrade.UNDECIDED,
        BoundaryGrade.MATCH,
    ]
    assert [row.credit for row in table.rows] == [0, 0, 1]
    assert table.lower_bound == Fraction(1, 3)


def test_comparison_worker_failure_keeps_the_row_and_the_next_grade(
    monkeypatch: pytest.MonkeyPatch, checked_cylinder: ExecResult
) -> None:
    monkeypatch.setattr(_zygote, "_ENTRY", "comparison_faults")
    monkeypatch.setitem(_zygote.ENVIRONMENT, "PYTHONPATH", str(Path(__file__).parent))
    marked = checked_cylinder.model_copy(update={"body": BodyRef.of(EXIT_MARKER)})
    with Zygote() as worker:
        table = grade_attempts(
            worker,
            (
                Attempt("comparison worker exit", "MIT", marked, checked_cylinder),
                Attempt("cylinder/program.py", "MIT", checked_cylinder, checked_cylinder),
            ),
        )
    failed, next_row = table.rows
    assert failed.candidate.status is failed.target.status is Status.OK
    assert failed.grade is None
    assert failed.credit == 0
    assert failed.worker_failure is not None
    assert failed.worker_failure.status is Status.CRASH
    assert failed.worker_failure.message == f"the comparison worker exited with code {EXIT_CODE}"
    assert next_row.grade is BoundaryGrade.MATCH
    assert next_row.worker_failure is None
    assert next_row.credit == 1
    assert table.counts["worker_failure"] == {"crash": 1}
    assert table.counts["grade"] == {"match": 1}
    assert table.lower_bound == Fraction(1, 2)
    assert not table.publication_blocked


@settings(max_examples=40, deadline=None)
@given(
    texts=st.lists(st.text(alphabet=st.characters(exclude_categories=()), max_size=200), max_size=4)
)
@example(texts=["\ud800", "\x00", "if", "if"])
def test_arbitrary_program_text_keeps_one_row_per_attempt(
    checked_cylinder: ExecResult, texts: list[str]
) -> None:
    attempts = (
        _attempt(f"attempt {index}", text, checked_cylinder) for index, text in enumerate(texts)
    )
    with Zygote() as worker:
        table = grade_attempts(worker, attempts)
    assert len(table.rows) == len(texts)
    for index, (row, text) in enumerate(zip(table.rows, texts, strict=True)):
        assert row.source == f"attempt {index}"
        assert (
            row.candidate.program_sha256
            == hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()
        )
        assert isinstance(row.candidate.status, Status)
        assert json.loads(row.model_dump_json())["credit"] == row.credit
