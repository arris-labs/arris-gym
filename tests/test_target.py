"""`read_target`: one status per STEP text (ADR-0011, ADR-0048).

Every STEP here is built by arris from a part of known shape, then edited by
hand where a case needs a fault: the expected values come from that
construction, never from `read_target`'s own output.
"""

from __future__ import annotations

import doctest
import hashlib
import json
import math
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import arris
import arris.build as b
import pydantic
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

import arris_gym as ag
from arris_gym.sandbox import _program, _step, outcome
from arris_gym.sandbox._frame import BodyFrame, StepFrame
from arris_gym.sandbox._zygote import JobKind, Outcome, Zygote
from arris_gym.sandbox.outcome import TARGET_STATUSES
from benchcad._compound_geometry import _edits, _frozen, _native_step

# Within `fixture_cases.DEFAULT_TOLERANCE`'s reasoning: the kernel rounds a
# sum in its last bits; far below any modelling error.
TOLERANCE = 1e-6
# A box from the origin to (1, 2, 3): volume 1·2·3, area 2(1·2 + 1·3 + 2·3).
BOX_HIGH = (1.0, 2.0, 3.0)
BOX_VOLUME = 6.0
BOX_AREA = 22.0
# One corner of the box, as `write_step` writes its point: moving it far off
# leaves the edges through it running backwards on their lines.
ORIGIN_POINT = "CARTESIAN_POINT('',(0.,0.,0.));"
FAR_POINT = "CARTESIAN_POINT('',(50.,50.,50.));"


def _box_step() -> str:
    box = b.Solid.box((0.0, 0.0, 0.0), BOX_HIGH)
    return box.model.write_step([box.body])


BOX_STEP = _box_step()
HEADER = BOX_STEP[: BOX_STEP.index("DATA;")]
TRAILER = "ENDSEC;\nEND-ISO-10303-21;\n"


_BUNDLE = Path(__file__).parent / "fixtures" / "benchcad-compound-targets"
_BALL_KNOB = "ball_knob_000027_s20260506"
_HINGE = "hinge_000013_s20260506"
_GRIDFINITY = "gridfinity_bin_003403_s20260505"
_HOLLOW_TUBE = "hollow_tube_013566_s20260505"


def _data_sha256(step: str) -> str:
    return hashlib.sha256(step[step.index("DATA;") :].encode()).hexdigest()


@pytest.fixture(scope="module")
def sandbox() -> Iterator[ag.Sandbox]:
    with ag.Sandbox() as shared:
        yield shared


def test_a_box_step_is_a_target_with_the_boxs_measures(sandbox: ag.Sandbox) -> None:
    target = ag.read_target(BOX_STEP, sandbox=sandbox)
    assert target.status is ag.Status.OK, target.message
    assert target.measures is not None
    assert target.body is not None
    assert target.measures.volume == pytest.approx(BOX_VOLUME, abs=TOLERANCE)
    assert target.measures.area == pytest.approx(BOX_AREA, abs=TOLERANCE)
    assert target.measures.faces == 6
    assert target.measures.shells == 1
    assert target.measures.genus == 0
    assert target.step_sha256 == _data_sha256(BOX_STEP)
    assert target.versions.arris == arris.__version__


def test_a_targets_body_bytes_repeat_across_runs() -> None:
    with ag.Sandbox() as first, ag.Sandbox() as second:
        one = first.read_target(BOX_STEP)
        two = second.read_target(BOX_STEP)
    assert one.body is not None
    assert two.body is not None
    assert one.body.data == two.body.data
    assert one == two


def test_a_targets_body_is_a_body_score_reads(sandbox: ag.Sandbox) -> None:
    target = ag.read_target(BOX_STEP, sandbox=sandbox)
    box = ag.run("import arris.build as b\nresult = b.Solid.box((0, 0, 0), (1, 2, 3))")
    assert target.body is not None
    s = ag.score(box, target.body, sandbox=sandbox)
    assert s.status is ag.Status.OK
    assert s.reward == 1.0


@pytest.mark.parametrize(
    "step",
    [
        pytest.param("hello world", id="garbage"),
        pytest.param("", id="empty"),
        pytest.param(BOX_STEP.replace("DATA;", "DATA;\0", 1), id="nul-byte"),
    ],
)
def test_a_file_the_kernel_cannot_parse_is_its_refusal(sandbox: ag.Sandbox, step: str) -> None:
    target = sandbox.read_target(step)
    assert target.status is ag.Status.ARRIS_REFUSAL
    assert target.refusal is not None
    assert target.refusal.kind == arris.StepParseError.__name__
    assert target.message == target.refusal.message
    assert target.body is None
    assert target.measures is None


def test_a_step_with_no_solid_is_runtime_naming_the_count(sandbox: ag.Sandbox) -> None:
    target = sandbox.read_target(HEADER + "DATA;\n" + TRAILER)
    assert target.status is ag.Status.RUNTIME
    assert target.message == "the STEP holds 0 solids; a target requires a body"
    assert target.body is None
    assert target.refusal is None


@pytest.mark.parametrize(
    ("case", "kind"),
    [("touching", "touching"), ("overlap", "overlapping"), ("duplicate", "overlapping")],
)
def test_solid_pairs_must_be_apart(sandbox: ag.Sandbox, case: str, kind: str) -> None:
    target = sandbox.read_target(_native_step(case))
    assert target.status is ag.Status.RUNTIME
    assert target.message == f"the STEP solids at indices 0 and 1 are {kind}; they must be apart"
    assert target.body is None
    assert target.measures is None
    assert target.refusal is None


@pytest.fixture(scope="module")
def compound_steps() -> dict[str, str]:
    steps = {
        case: _frozen(_BUNDLE / "controls" / f"{case}.step.gz")
        for case in ("boxes", "box-occurrence", _BALL_KNOB, _HINGE)
    }
    return steps | _edits(steps["boxes"], steps["box-occurrence"])


@pytest.mark.parametrize(
    ("case", "volume", "area", "centroid", "low", "high", "shells"),
    [
        ("two-cubes", 2, 12, (2, 0.5, 0.5), (0, 0, 0), (4, 1, 1), 2),
        ("boxes", 13, 38, (66.5 / 13, 12.5 / 13, 12.5 / 13), (0, 0, 0), (7, 2, 2), 2),
        ("boxes-reordered", 13, 38, (66.5 / 13, 12.5 / 13, 12.5 / 13), (0, 0, 0), (7, 2, 2), 2),
        ("box-occurrence", 13, 38, (66.5 / 13, -11.5 / 13, 48.5 / 13), (0, -2, 0), (7, 1, 5), 2),
        ("bounds-overlap", 8, 36, (1.5, 1.5, 0.5), (0, 0, 0), (4, 4, 1), 2),
        ("sealed-cavity", 68, 152, (202 / 68, 124 / 68, 124 / 68), (0, 0, 0), (9, 4, 4), 3),
    ],
)
def test_compound_target_preserves_placed_geometry(
    sandbox: ag.Sandbox,
    compound_steps: dict[str, str],
    case: str,
    volume: float,
    area: float,
    centroid: tuple[float, float, float],
    low: tuple[float, float, float],
    high: tuple[float, float, float],
    shells: int,
) -> None:
    step = compound_steps[case] if case in compound_steps else _native_step(case)
    target = ag.read_target(step, sandbox=sandbox)
    assert target == sandbox.read_target(step)
    assert target.status is ag.Status.OK, target.message
    assert target.body is not None
    assert target.measures is not None
    assert target.measures.volume == pytest.approx(volume, rel=0, abs=TOLERANCE)
    assert target.measures.area == pytest.approx(area, rel=0, abs=TOLERANCE)
    assert target.measures.centroid == pytest.approx(centroid, rel=0, abs=TOLERANCE)
    assert (target.measures.solids, target.measures.shells) == (2, shells)
    # ADR-0048 keeps the padded bounds convention (two model tolerances per side).
    padding = 2 * arris.Model().tolerance
    assert target.measures.bounds[0] == pytest.approx(
        tuple(value - padding for value in low), rel=0, abs=1e-12
    )
    assert target.measures.bounds[1] == pytest.approx(
        tuple(value + padding for value in high), rel=0, abs=1e-12
    )


@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ("reuse", "the STEP repeats product #54"),
        ("missing-placement", "the STEP has 2 product roots; a compound target requires one"),
        ("mixed-placement", "owns both solids and children"),
        (_HINGE, "the STEP solids at indices 0 and 1 are touching; they must be apart"),
    ],
)
def test_compound_target_policy_keeps_no_partial_body(
    sandbox: ag.Sandbox, compound_steps: dict[str, str], case: str, reason: str
) -> None:
    target = sandbox.read_target(compound_steps[case])
    assert target.status is ag.Status.RUNTIME, target.message
    assert reason in target.message
    assert target.body is None
    assert target.measures is None
    assert target.refusal is None


@pytest.mark.parametrize(("case", "index"), [(_BALL_KNOB, 1), ("refused-placement", 1)])
def test_a_mixed_step_preserves_its_native_solid_refusal(
    sandbox: ag.Sandbox, compound_steps: dict[str, str], case: str, index: int
) -> None:
    recorded = json.loads((_BUNDLE / "geometry.json").read_bytes())["cases"][case]
    assert recorded["solids"][0]["refusal"] is None
    refusal = ag.ArrisRefusal.model_validate(recorded["solids"][index]["refusal"])
    target = sandbox.read_target(compound_steps[case])
    assert target.status is ag.Status.ARRIS_REFUSAL
    assert target.refusal == refusal
    assert target.message == refusal.message
    assert target.body is None
    assert target.measures is None


def test_a_native_interference_refusal_reaches_the_target(sandbox: ag.Sandbox) -> None:
    case = "hinge-middle-tangency"
    recorded = json.loads((_BUNDLE / "geometry.json").read_bytes())["cases"][case]
    (pair,) = recorded["pairs"]
    refusal = ag.ArrisRefusal.model_validate(pair["refusal"])
    step = _frozen(_BUNDLE.parent / "regression" / "step-hinge-tangency" / "middle.step.gz")
    target = sandbox.read_target(step)
    assert target.status is ag.Status.ARRIS_REFUSAL
    assert target.refusal == refusal
    assert target.message == refusal.message
    assert target.body is None


def _occurrence(product: int | None, solids: list[int], **changes: object) -> SimpleNamespace:
    placement = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    fields = {
        "product": product,
        "solids": solids,
        "placement": placement,
        "placement_refusal": None,
        "children": [],
    }
    return SimpleNamespace(**(fields | changes))


def _mock_import(
    monkeypatch: pytest.MonkeyPatch, roots: list[SimpleNamespace], *solids: SimpleNamespace
) -> None:
    """Supply wheel metadata for conditions the STEP writer cannot express."""
    imported = SimpleNamespace(
        products=roots,
        solids=list(solids)
        or [SimpleNamespace(file_id=i, instance=0, body=object(), refusal=None) for i in (42, 43)],
    )
    monkeypatch.setattr(arris, "Model", lambda: SimpleNamespace(read_step=lambda step: imported))


@pytest.mark.parametrize(
    ("root", "failure"),
    [
        (_occurrence(None, [0, 1]), "a STEP occurrence has no product ID"),
        (_occurrence(1, [0, 1], placement=None), "the STEP product #1 has no placement"),
        (_occurrence(1, [0, 1], placement=[[1, 0], [0, 1]]), "requires a finite 4 by 4 placement"),
        (
            _occurrence(
                1, [0, 1], placement=[[1, 0, 0, 1], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
            ),
            "the STEP product #1 requires an identity placement",
        ),
        (
            _occurrence(
                1,
                [],
                children=[
                    _occurrence(
                        2, [0], placement=[[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]]
                    ),
                    _occurrence(3, [1]),
                ],
            ),
            "the STEP product #2 requires an identity or pure translation placement",
        ),
        (
            _occurrence(
                1,
                [],
                children=[
                    _occurrence(
                        2,
                        [0, 1],
                        placement=[[1, 0, 0, math.nan], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]],
                    ),
                ],
            ),
            "requires a finite 4 by 4 placement",
        ),
        (_occurrence(1, [0, 0]), "the STEP repeats solid index 0"),
        (_occurrence(1, [0, 2]), "owns out-of-range solid index 2"),
        (_occurrence(1, []), "the STEP leaf product #1 owns no solids"),
        (_occurrence(1, [0]), "the STEP product tree does not cover every solid index"),
    ],
)
def test_missing_or_unproven_occurrence_evidence_fails_before_geometry(
    monkeypatch: pytest.MonkeyPatch, root: SimpleNamespace, failure: str
) -> None:
    _mock_import(monkeypatch, [root])
    frame = _step.classify("mocked wheel import")
    assert frame.status is ag.Status.RUNTIME
    assert failure in frame.message
    assert frame.body is None


@pytest.mark.parametrize(("with_solid_refusals", "expected_entity"), [(True, 44), (False, 51)])
def test_native_solid_refusals_precede_root_first_placement_refusals(
    monkeypatch: pytest.MonkeyPatch, with_solid_refusals: bool, expected_entity: int
) -> None:
    def refusal(entity: int) -> SimpleNamespace:
        return SimpleNamespace(
            kind="Malformed", message=f"native refusal on #{entity}", entity=entity
        )

    root = _occurrence(
        1,
        [],
        placement=None,
        children=[
            _occurrence(2, [0], children=[_occurrence(3, [1], placement_refusal=refusal(51))]),
            _occurrence(4, [2], placement_refusal=refusal(50)),
        ],
    )
    solids = [
        SimpleNamespace(
            file_id=entity,
            instance=0,
            body=None,
            refusal=refusal(entity) if with_solid_refusals and entity != 42 else None,
        )
        for entity in (42, 44, 43)
    ]
    _mock_import(monkeypatch, [root], *solids)
    frame = _step.classify("mocked wheel import")
    assert frame.status is ag.Status.ARRIS_REFUSAL
    assert frame.refusal == ag.ArrisRefusal(
        kind="Malformed",
        message=f"native refusal on #{expected_entity}",
        entities=(f"#{expected_entity}",),
    )
    assert frame.message == f"native refusal on #{expected_entity}"
    assert frame.body is None


@pytest.mark.parametrize(
    ("changes", "failure"),
    [
        ({"file_id": 42}, "the STEP solid #42 is reused"),
        ({"instance": 1}, "the STEP solid #43 is reused"),
        ({"body": None}, "the STEP solid #43 has neither a body nor a refusal"),
    ],
)
def test_solid_identity_and_body_evidence_must_be_complete(
    monkeypatch: pytest.MonkeyPatch, changes: dict[str, object], failure: str
) -> None:
    first = SimpleNamespace(file_id=42, instance=0, body=object(), refusal=None)
    second = SimpleNamespace(**(vars(first) | {"file_id": 43} | changes))
    _mock_import(monkeypatch, [_occurrence(1, [0, 1])], first, second)
    frame = _step.classify("mocked wheel import")
    assert frame.status is ag.Status.RUNTIME
    assert frame.message == failure
    assert frame.body is None


def test_compound_component_measurement_requires_a_known_piece_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_import(monkeypatch, [_occurrence(1, [0, 1])])
    measures = ag.Measures(
        volume=1,
        area=6,
        centroid=(0.5, 0.5, 0.5),
        bounds=((0, 0, 0), (1, 1, 1)),
        faces=6,
        shells=1,
        solids=None,
        genus=0,
        face_kinds=(("plane", 6),),
    )
    monkeypatch.setattr(_step, "_checked_measures", lambda *args: measures)
    frame = _step.classify("mocked wheel import")
    assert frame.status is ag.Status.RUNTIME
    assert frame.message == "the STEP solid #42 has an unknown material piece count"
    assert frame.body is None


def test_frozen_real_exports_require_geometry_preservation(sandbox: ag.Sandbox) -> None:
    ready = sandbox.read_target(_frozen(_BUNDLE / "exports" / f"{_GRIDFINITY}.step.gz"))
    assert ready.status is ag.Status.OK, ready.message
    assert ready.body is not None
    assert ready.measures is not None
    assert (ready.measures.solids, ready.measures.shells) == (2, 2)

    drift = sandbox.read_target(_frozen(_BUNDLE / "exports" / f"{_HOLLOW_TUBE}.step.gz"))
    assert drift.status is ag.Status.RUNTIME
    assert drift.message == "the combined STEP body does not preserve component volume"
    assert drift.body is None
    assert drift.measures is None


def test_a_solid_the_kernel_refuses_is_arris_refusal_in_its_words(sandbox: ag.Sandbox) -> None:
    assert BOX_STEP.count(ORIGIN_POINT) > 0
    # Every copy of the origin moves, the box's corner vertex among them.
    broken = BOX_STEP.replace(ORIGIN_POINT, FAR_POINT)
    want = arris.Model().read_step(broken).solids[0].refusal
    assert want is not None
    target = sandbox.read_target(broken)
    assert target.status is ag.Status.ARRIS_REFUSAL
    assert target.refusal == ag.ArrisRefusal(
        kind=want.kind, message=want.message, entities=(f"#{want.entity}",)
    )
    assert target.message == want.message


def test_text_the_kernel_cannot_take_is_runtime(sandbox: ag.Sandbox) -> None:
    target = sandbox.read_target("\ud800")
    assert target.status is ag.Status.RUNTIME
    assert target.message.startswith("UnicodeEncodeError")
    assert target.step_sha256 is None


def test_the_callers_mistakes_raise(sandbox: ag.Sandbox) -> None:
    with pytest.raises(TypeError):
        sandbox.read_target(BOX_STEP.encode())  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="timeout"):
        sandbox.read_target(BOX_STEP, timeout=0.0)
    with pytest.raises(ValueError, match="memory"):
        sandbox.read_target(BOX_STEP, memory=0)


@pytest.mark.parametrize(
    "fields",
    [
        {"status": "syntax", "message": "m", "refusal": None, "body": None},
        {"status": "ok", "message": "", "refusal": None, "body": None},
        {"status": "runtime", "message": "m", "refusal": None, "body": "AA=="},
        {"status": "arris_refusal", "message": "m", "refusal": None, "body": None},
    ],
)
def test_a_step_frame_that_contradicts_its_status_is_refused(fields: dict[str, object]) -> None:
    with pytest.raises(pydantic.ValidationError):
        StepFrame.model_validate(fields)


@pytest.mark.parametrize(
    "changes",
    [
        {"volume": math.inf},
        {"area": 0.0},
        {"centroid": (0.0, math.nan, 0.0)},
        {"bounds": ((1, 0, 0), (0, 1, 1))},
        {"solids": 1},
        {"shells": 2, "solids": 3},
    ],
)
def test_invalid_compound_expectations_crash_the_step_job_and_it_recovers(
    sandbox: ag.Sandbox, monkeypatch: pytest.MonkeyPatch, changes: dict[str, object]
) -> None:
    step = _native_step("two-cubes")
    execute = Zygote.execute
    damaged = False

    def damage(
        self: Zygote, kind: JobKind, payload: bytes, *, deadline: float, memory: int
    ) -> Outcome:
        nonlocal damaged
        outcome = execute(self, kind, payload, deadline=deadline, memory=memory)
        if damaged:
            return outcome
        assert kind is JobKind.STEP
        fields = json.loads(outcome.data)
        assert fields["status"] == "ok"
        assert fields["compound"]["solids"] == 2
        fields["compound"].update(changes)
        damaged = True
        return replace(outcome, data=json.dumps(fields).encode())

    monkeypatch.setattr(Zygote, "execute", damage)
    target = sandbox.read_target(step)
    assert target.status is ag.Status.CRASH
    assert target.message == "the step worker delivered a result that is not a valid frame"
    assert target.body is None
    assert sandbox.read_target(step).status is ag.Status.OK


@pytest.mark.parametrize(
    ("changes", "failure"),
    [
        ({"volume": 2.01}, "does not preserve component volume"),
        ({"area": 11.99}, "does not preserve component area"),
        ({"centroid": (2, 0.49, 0.5)}, "does not preserve component centroid"),
        ({"bounds": ((0, 0, 0), (4, 1, 1))}, "does not preserve component bounds"),
        ({"solids": None}, "has an unknown material piece count"),
        ({"solids": 1}, "does not preserve the material piece count"),
        ({"shells": 3}, "does not preserve the shell count"),
    ],
)
def test_the_checked_readback_must_match_component_expectations(
    sandbox: ag.Sandbox, monkeypatch: pytest.MonkeyPatch, changes: dict[str, object], failure: str
) -> None:
    execute = Zygote.execute
    limits: list[tuple[float, int]] = []

    def damage(
        self: Zygote, kind: JobKind, payload: bytes, *, deadline: float, memory: int
    ) -> Outcome:
        limits.append((deadline, memory))
        outcome = execute(self, kind, payload, deadline=deadline, memory=memory)
        if kind is not JobKind.BODY:
            return outcome
        frame = BodyFrame.model_validate_json(outcome.data)
        assert frame.measures is not None
        damaged = frame.model_copy(update={"measures": frame.measures.model_copy(update=changes)})
        return replace(outcome, data=damaged.model_dump_json().encode())

    monkeypatch.setattr(Zygote, "execute", damage)
    target = ag.read_target(_native_step("two-cubes"), sandbox=sandbox)
    assert len(limits) == 2
    assert limits[0] == limits[1]
    assert target.status is ag.Status.RUNTIME
    assert target.message == f"the STEP body read back {failure}"
    assert target.body is None
    assert target.measures is None


def test_a_compound_checker_failure_keeps_the_complete_diagnostic_body(
    sandbox: ag.Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    step = _native_step("two-cubes")
    good = sandbox.read_target(step)
    assert good.body is not None
    execute = Zygote.execute
    violations = ("first violation", "second violation")

    def damage(
        self: Zygote, kind: JobKind, payload: bytes, *, deadline: float, memory: int
    ) -> Outcome:
        outcome = execute(self, kind, payload, deadline=deadline, memory=memory)
        if kind is not JobKind.BODY:
            return outcome
        frame = BodyFrame(
            status=ag.Status.CHECKER_FAIL,
            message="checker refused",
            measures=None,
            violations=violations,
        )
        return replace(outcome, data=frame.model_dump_json().encode())

    monkeypatch.setattr(Zygote, "execute", damage)
    result = sandbox.read_target(step)
    assert result.status is ag.Status.CHECKER_FAIL
    assert result.message == "checker refused"
    assert result.violations == violations
    assert result.measures is None
    assert result.body == good.body


@pytest.mark.parametrize("kind", [JobKind.STEP, JobKind.BODY])
def test_worker_exit_costs_one_target_and_the_next_succeeds(
    sandbox: ag.Sandbox, monkeypatch: pytest.MonkeyPatch, kind: JobKind
) -> None:
    execute = Zygote.execute
    failed = False

    def exit_once(
        self: Zygote, job: JobKind, payload: bytes, *, deadline: float, memory: int
    ) -> Outcome:
        nonlocal failed
        if job is kind and not failed:
            failed = True
            job = JobKind.PROGRAM
            payload = _program.payload(ag.Dialect.ARRIS, b"import os\nos._exit(17)")
        return execute(self, job, payload, deadline=deadline, memory=memory)

    monkeypatch.setattr(Zygote, "execute", exit_once)
    step = _native_step("two-cubes")
    crashed = sandbox.read_target(step)
    assert crashed.status is ag.Status.CRASH
    assert crashed.message == f"the {kind.name.lower()} worker exited with code 17"
    assert crashed.body is None
    assert sandbox.read_target(step).status is ag.Status.OK


def test_a_compound_deadline_costs_one_target_and_the_next_succeeds(sandbox: ag.Sandbox) -> None:
    step = _native_step("two-cubes")
    expired = sandbox.read_target(step, timeout=1e-6)
    assert expired.status is ag.Status.TIMEOUT
    assert expired.message == "the step worker ran past the 1e-06 s deadline"
    assert expired.body is None
    assert sandbox.read_target(step).status is ag.Status.OK


def test_a_target_never_ends_as_only_a_program_can() -> None:
    assert ag.Status.SYNTAX not in TARGET_STATUSES
    assert ag.Status.UNSUPPORTED_API not in TARGET_STATUSES
    versions = ag.Versions(arris="0", numpy="0", arris_gym="0")
    with pytest.raises(pydantic.ValidationError):
        ag.TargetResult(
            status=ag.Status.SYNTAX,
            message="m",
            refusal=None,
            body=None,
            measures=None,
            violations=(),
            step_sha256=None,
            versions=versions,
        )


ANY_TEXT = st.text(alphabet=st.characters(exclude_categories=()), max_size=200)


# Arbitrary text, surrogates and NULs included, alone or inside a STEP's
# frame: `read_target` returns, and the kernel refuses it or the count
# does; it never crashes the worker.
@settings(max_examples=40, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(text=ANY_TEXT, framed=st.booleans())
def test_read_target_never_raises_on_any_text(text: str, framed: bool) -> None:
    step = HEADER + "DATA;\n" + text + "\n" + TRAILER if framed else text
    target = ag.read_target(step, timeout=2.0)
    assert target.status in (ag.Status.ARRIS_REFUSAL, ag.Status.RUNTIME), target.message
    assert target.body is None
    assert target.measures is None
    assert (target.refusal is not None) == (target.status is ag.Status.ARRIS_REFUSAL)


@settings(max_examples=30, deadline=None)
@given(
    origin=st.tuples(*(st.integers(-20, 20) for _ in range(3))),
    widths=st.tuples(st.integers(1, 5), st.integers(1, 5)),
    height=st.integers(1, 5),
    depth=st.integers(1, 5),
    gap=st.integers(1, 5),
    reorder=st.booleans(),
)
def test_generated_separated_boxes_round_trip_with_all_their_material(
    sandbox: ag.Sandbox,
    origin: tuple[int, int, int],
    widths: tuple[int, int],
    height: int,
    depth: int,
    gap: int,
    reorder: bool,
) -> None:
    x, y, z = origin
    left, right = widths
    start = x + left + gap
    model = arris.Model()
    a, _ = model.primitive_box(origin, (x + left, y + height, z + depth))
    b, _ = model.primitive_box((start, y, z), (start + right, y + height, z + depth))
    step = model.write_step([b, a] if reorder else [a, b])
    target = sandbox.read_target(step)
    assert target.status is ag.Status.OK, target.message
    assert target.body is not None
    assert target.measures is not None
    assert target.measures.volume == pytest.approx((left + right) * height * depth)
    assert target.measures.area == pytest.approx(
        2 * ((left + right) * (height + depth) + 2 * height * depth)
    )
    expected_x = (left * (x + left / 2) + right * (start + right / 2)) / (left + right)
    assert target.measures.centroid == pytest.approx((expected_x, y + height / 2, z + depth / 2))
    assert (target.measures.solids, target.measures.shells) == (2, 2)


def test_the_doctests_run() -> None:
    assert doctest.testmod(outcome).failed == 0
