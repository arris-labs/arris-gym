# Plan for `cq.Solid.fuse` in the venturi predictions

- Started 2026-12-05.
- Milestone C3 re-scored benchmarks. [Roadmap](../ROADMAP.md#c3--re-scored-benchmarks)
- Idea: `docs/ideas/solid-fuse.md` (absorbed). The human parked the
  standalone lift in `ded19a2` pending a successful cone-and-fuse probe.
  The earlier knob probes are in `ebd0c62`.
- CI ref `plan/solid-fuse` for the lift path. Group the Vision2Code,
  C1 gate, fidelity and rescore, and C2 fidelity jobs on x86-64 and
  aarch64. Use the same ref for targeted timing and reruns.

## Goal

Determine whether arris 0.13.0 can build and score a frozen venturi
prediction that needs both `Solid.makeCone` and `Solid.fuse`. If one
does, admit the forms needed by the successful predictions and
replay all 720 frozen records. If both fuse paths fail, record their
first failing operations and close this plan with the deferral in place.

## Non-goals

The knob-only `Solid.cut(tool)` and `Solid.clean()` forms, `Solid.makeLoft`,
general cone and Boolean options, kernel changes, new captures and
upstream regrading. A cone-only result belongs to its own backlog item.

## Design deltas

- Probe Matched Sol `venturi_tube_009069_s20260505` (upstream voxel IoU
  0.4924, cone and cylinder fused as a cut tool) and Expansion Terra
  `venturi_tube_005998_s20260505` (0.0658, four fuse tools and two cut
  tools). Also probe Terra `venturi_tube_001778_s20260505` (0.0310) as a
  cone-only control. Record the first blocker and outcome for each.
  [Frozen inputs and blockers](../../tests/fixtures/benchcad-vision2code/cq-plane/replay.json)
- For a successful fuse path, add the positional form
  `Solid.makeCone(radius1: float, radius2: float, height: float,
  pnt: Vector, dir: Vector, /) -> Solid` to the caller API and worker
  dialect. Build a full revolution of an axial profile in world
  coordinates, following ADR-0018's use of the pinned revolve. Step 1
  settles direction normalization, numeric boundaries and the checked
  result's seam and bounds behavior. Add `Solid.fuse(self, *others:
  Solid) -> Solid` for the measured arities (one or four tools), with
  the one-operand form exposed as positional-only if it is the sole
  admission. Add `Solid.cut(self, first: Solid, second: Solid, /) -> Solid`
  only if the four-tool Terra prediction reaches scoring.
- Dispatch binary fuse to the pinned binary operation. Probe the pinned
  multi-operand fuse and cut with tools in argument order before admitting
  those forms. Return a frozen solid or compound with reusable operands
  (ADR-0016 and ADR-0042). Apply the measured seam propagation under
  ADR-0020 and preserve the existing bounds queries under ADR-0039.
  Kernel refusals retain their kind and message. Cone construction and
  Boolean calls stay in `cq` over arris and the oracle stays isolated.
  [Wheel API](../ARRIS_API.md#solid) ·
  [Bore precedent](../adr/0018-a-cq-bore-cuts-cadquerys-pieces-at-every-point-in-one-call.md)
- If the Matched Sol path passes, support its `mouth + axis * lead`
  expression with `Vector.__mul__(self, scalar: float, /) -> Vector`
  and `Vector.__add__(self, other: Vector, /) -> Vector`. Steps 1 and 2
  establish the numeric forms and check the arithmetic through worker
  programs. Share method declarations between runtime and reach under
  ADR-0012. Track `Solid` through direct, aliased and assigned factory
  calls and Boolean chains in the census and update the
  `subset().forms` doctest.
- Migrate the live absent-method example in
  `tests/test_cq_solid.py::test_unadmitted_solid_forms_end_unsupported`
  to the diagnostic for the three-argument cone form. Update live checks
  for affected rows in `tests/test_benchcad_cq_solid_replay.py` and
  `tests/test_benchcad_translate_replay.py` in the commit that moves them.
  Keep the archived expectations as controls. The `half-cone` and
  `whole-cone` examples in `tests/fixtures/selectors/constructed.json`
  are oracle controls for `newObject`, outside the planned forms.

## Steps

**[1]** routine with an established design and mechanical checks.
**[2]** careful with numeric, geometric or semantic checks.
**[3]** unproven with semantics or an algorithm to establish.
Grades select tiers in `.agents/tiers.md`.

- [x] Step 1 **[3]** Verify the three program and target hashes from the
  frozen arm bundles. Replay each original with `vision2code.py replay
  --record-id` for its baseline, then run transient native substitutions
  through the Gym sandbox. Compare each construction, fused tool or
  body, and final cut against `uv run --locked python tools/oracle_run.py
  --out <oracle.jsonl> <programs>` using the locked oracle. Score the
  resulting candidates against the frozen targets at the C3 deadlines.
  Use the inspect skill. Commit status, measure, score and hash evidence
  under `tests/fixtures/solid-fuse/` and shrink any new disagreement to
  a strict regression fixture. If neither fuse program scores, record the blockers,
  close the open questions and remove steps 2–5 in this commit.
- [x] Step 2 **[2]** Add the five-argument cone form and any needed
  vector operators. Land numeric and Hypothesis cases, the live cone
  check migrations, census tests and runnable public docstrings.
  Record the cone contract in a new ADR, its index, the API docs and
  Unreleased changelog. Check the normal worker entry points.
- [x] Step 3 **[2]** Add the measured Boolean forms, compound and
  operand reuse controls, Hypothesis and reach checks. Move superseded
  live replay assertions with the lift. Record the measured Boolean
  contract in the ADR, and update the API docs and Unreleased changelog.
- [x] Step 4 **[2] [conductor-run]** Run the 11-arm offline sequence.
  Time changed rows with `tools/benchcad/timing.py <bundle> --record-id
  <id>`. Record all deltas from the explicit-plane control, remaining
  first blockers and deadlines in a replay fixture, offline replay test
  and `docs/reports/benchcad-vision2code-solid-fuse.md`.
- [ ] Step 5 **[2] [CI] [conductor-run]** Reproduce the acceptance
  matrices and verify artifact digests. Probe any close deadline on
  both architectures at four workers before the full matrix.

## Acceptance

- On the deferral path, reproduce both fuse programs' stages and record
  the status and next blocker of each, plus the cone-only control.
- Use ADR-0005 tolerances for oracle and closed-form controls. A frustum
  with radii 2 and 1 and height 3 has volume 7π along either sign of X
  or Y. With a radius-1, height-2 cylinder fused to its small end it
  has volume 9π and one solid. For each admitted fuse arity, check one
  disjoint result with two solids and the measured follow-on cuts.
  Run `uv run --locked pytest tests/test_cq_solid.py tests/test_reach.py
  tests/test_regression.py` and `tools/gate.sh`. Generate finite numeric
  forms and invalid argument kinds, check measures and typed outcomes,
  and verify aliases, chains and the measured form boundaries.
- On the lift path, run the [11-arm offline sequence](../../tools/benchcad/README.md#translation-replay)
  at four workers, 5 s program and target deadlines and 60 s scoring.
  Retain 720 records, 310 upstream scores and every frozen input hash.
  Require a paired score on each fuse prediction used to justify a
  form. Compare all Gym rows with the explicit-plane control and explain
  every change. Count paired scores, useful pairs and status totals
  from the rows. Require zero Gym timeouts and matching Gym and
  comparison digests across local replay and both CI architectures.
- On the lift path reproduce C1's 300 fidelity agreements and
  300 `ok` rescores with exact IoU 1. Replay C2 with
  `tools/cq_corpus.py --replay-oracle-rows` at 240 s for BenchCAD and
  30 s for CAD-Recode. Run both matrices on both architectures.
  Match the control digests and reach of 15,656/17,900 and 968/968, with
  zero timeouts, unclassified rows and in-subset `cq_bug` rows.
  [Control digests](../reports/benchcad-vision2code-cq-plane.md#cross-architecture-verification)

## Docs to update on completion

- On the lift path, update Architecture §§Dialects, The census and The
  re-scored table, the ADR index, the glossary's **Receiver**, provenance
  for oracle behavior read from source, and the Unreleased changelog.
- Record verified outcomes and the next blocker in the replay report,
  tools README, C3 roadmap and `AGENTS.md`. Update the cone backlog item
  with whichever forms the probes leave open.

## Settled

- Both fuse predictions reach paired scoring. Admit the binary and
  four-tool `Solid.fuse`, two-tool `Solid.cut`, the five-argument cone
  and the two Vector operators. Terra's cone-only control also scores.
  All 24 frozen geometry stages agree under ADR-0005.
- Normalize the finite world direction before setting the axial profile.
  A single zero radius gives a tip. The locked oracle refuses a nonzero
  radius, height or radius difference below `1e-7` and a direction with
  an unrepresentable or zero norm. Keep those domain failures as `runtime`
  and preserve arris refusals for profiles the wheel cannot represent.
- Keep the checked tight bounds for selected standalone values and the
  existing padded bounds for Workplane values. Carry cylindrical seam
  records in operand order, with unknown placement preserved. Apply the
  existing bounded selection rule for conical seams. The probe checks the
  axial and oblique cone meridians and a later selection of a fused tool's
  cylindrical seam. [Probe evidence](../../tests/fixtures/solid-fuse/README.md)
- Parallel selectors also bound conical seam directions by their fixed
  inclination to the cone axis. The `(1, 1, 0)` regression demonstrates
  differing worker selections when the direction depends on the meridian.
  Keep the native construction and refuse that selection under ADR-0020.
  [Regression](../../tests/fixtures/regression/cq-oblique-cone-parallel-seam/)
