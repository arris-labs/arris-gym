# Plan for positional `cq.Vector` in `Workplane.translate`

- Started: 2026-12-07
- Milestone: C3 re-scored benchmarks. [Roadmap](../ROADMAP.md#c3--re-scored-benchmarks)
- Idea: `docs/ideas/workplane-translate-vector.md` (absorbed).
  Option A was accepted in `065eb83`.
- CI ref `plan/workplane-translate-vector`. Group the 11 Vision2Code
  arms, gate, C1 fidelity and rescore, and C2 fidelity on x86-64 and
  aarch64. Use the same ref for targeted timing and reruns.

## Goal

`Workplane.translate` accepts a positional `cq.Vector` on a solid,
compound or single plain pending rectangle. Its three components supply
the world-space displacement under ADR-0037. Replay the original frozen
Matched Bonsai prediction and measure the addition to paired scoring.

## Non-goals

Translation keywords, new Vector constructors or operators, new stack
contexts, changes to `Solid.translate`, wheel or reward changes, new
model captures and upstream regrading.

## Design deltas

- Extend the public method to
  `Workplane.translate(self, vec: tuple[float, float, float] | list[int] | list[float] | Vector, /) -> Workplane`.
  Append the decision to ADR-0037. Use the genuine Vector type and its
  subclasses as in ADR-0042, reading the stored components. Tuple and list
  validation continues through `numbers_of`. All three forms use the
  same geometry path. The current solid still moves through
  `arris.build.Solid.moved`, carrying seam, revolve and unified edge
  selection metadata. The translated rectangle keeps the pending wire
  at its drawing placement for plain extrusion. The drawing plane,
  parent link and source branch follow ADR-0007 and ADR-0037.
  [Translation contract](../adr/0037-cq-translate-moves-the-current-solid-in-world-coordinates.md) ·
  [Wheel API](../ARRIS_API.md#solid)
- Declare positional `call` via the existing `census_form` runtime alias
  mechanism (ADR-0012). Check the type in the method because `call` also
  covers unrelated objects and a user-defined class named `Vector`.
  Preserve `unsupported_api` and the form message for those objects and
  existing refusals for unsupported stack contexts. The kernel's typed
  nonfinite-displacement refusal remains verbatim.
  [Standalone Vector precedent](../adr/0042-cq-solid-scale-copies-about-the-world-origin.md)
- Move the live positive Vector example from the refusal in
  `tests/test_cq_translate.py::test_census_matches_a_dynamic_argument_before_the_worker_knows_its_kind`
  into the admitted-form tests in step 2. Keep the dynamic-form test
  with an unrelated call that the census admits and the worker refuses.
  The archived `Workplane.translate(call)` rows in
  `tests/fixtures/benchcad-vision2code/*/replay.json` and the standalone
  cut report are historical controls. The similarly named Vector
  subclass and impostor fixtures under `regression/` exercise
  `Solid.translate`. Keep the C1 historical subset in `tests/fixture_cases.py`.
  *Settled:* The gate also exercises the live Bonsai arm in
  `test_benchcad_matched.py` and `test_benchcad_translate_replay.py`.
  Update the live comparison digest, pair count and translated record
  outcome in step 2. Keep the archived replay rows.
- The layer boundary keeps this argument handling in `cq` and CadQuery
  in the locked oracle worker. Architecture §Dialects describes the
  public form and §The re-scored table records the replay. The existing
  glossary terms **Vector** and **Stack** describe the same values.
  ADR-0021 keeps reward version 1 for the newly scoreable program.

## Steps

**[1]** routine with an established design and mechanical checks.
**[2]** careful with numeric, geometric or semantic checks.
**[3]** unproven with semantics or an algorithm to establish.
Grades select tiers in `.agents/tiers.md`.

- [x] Step 1 **[2]** Materialize Matched Bonsai with
  `vision2code.py prepare-matched --include-api-arms`. Verify the frozen
  program and target hashes and reproduce the first blocker with
  `replay --record-id phone_stand_007980_s20260505`. Use
  `tools/oracle_run.py` in the locked environment to compare Vector and
  tuple programs for that record and the constructed controls below.
  Record the numeric oracle evidence and the tuple probe score, with
  source and licence, under `tests/fixtures/translate/`. Keep corpus
  source in the frozen bundle.
- [x] Step 2 **[2]** Admit the form and land the ADR-0037 amendment,
  runnable docstring, numeric fixtures and live test migration. Extend
  the box displacement Hypothesis property to compare Vector, tuple and
  list body hashes. Cover reach, subclass acceptance, impostors, stack
  and argument refusals, and native nonfinite errors in the same commit.
  Update Architecture §Dialects, provenance and the Unreleased changelog.
- [x] Step 3 **[2] [conductor-run]** Run the 11-arm offline Vision2Code
  sequence against the standalone cut control. Run
  `tools/benchcad/timing.py <bonsai-bundle> --record-id phone_stand_007980_s20260505`
  locally. Record the row diff, per-arm digests, counts, timing margins and
  remaining blockers in
  `tests/fixtures/benchcad-vision2code/workplane-translate-vector/replay.json`,
  its offline test and `docs/reports/benchcad-vision2code-workplane-translate-vector.md`.
  Prepare the branch-scoped verification jobs for step 4.
- [x] Step 4 **[2] [CI] [conductor-run]** Verify the matrices in Acceptance.
  If a changed score runs close to a deadline, verify four-worker timing
  on both architectures before the full matrix. Record run links and
  artifact digests in the replay report.

## Acceptance

- Compare against the locked oracle under ADR-0005. The moved YZ box has
  volume 48, area 88, centroid `(8, -3, 6)` and bounds `(7, -5, 3)` to
  `(9, -1, 9)`. The moved two-cube compound has two solids, volume 16,
  area 48 and centroid `(6, -1, 6)`. For an XZ rectangle of size 2 by 4
  moved by `(7, -5, 3)`, plain extrusion by 3 has volume 24 and centroid
  `(0, -1.5, 0)`. Check the visible wire's moved origin independently
  and preserve the original pending placement. Require matching oracle
  STEP digests for the Vector and tuple versions of the frozen prediction.
- Run `uv run --locked --offline pytest tests/test_cq_translate.py tests/test_reach.py
  tests/test_regression.py` and `tools/gate.sh`. Compare the generated
  box body hashes across accepted forms, including zero displacement.
  In a nonfinite displacement, match the equivalent tuple's status,
  native kind, message and entities for solids and pending rectangles.
- Run the [11-arm offline sequence](../../tools/benchcad/README.md#translation-replay)
  with four workers, 5 s program and target deadlines and a 60 s scoring
  deadline. Keep 720 records, 310 upstream scores, frozen input hashes
  and zero Gym timeouts. Expect 295 paired scores and 275 useful pairs.
  Reconcile every Gym row against the standalone cut control. Match all
  eleven Gym and comparison digest pairs across local and both CI runs.
  [Control](../reports/benchcad-vision2code-solid-cut.md#verification-after-retirement-review)
- On both architectures reproduce C1's 300 fidelity agreements and 300
  `ok` rescores with exact IoU 1. Replay C2 with `tools/cq_corpus.py
  --replay-oracle-rows` at 240 s for BenchCAD and 30 s for CAD-Recode.
  Match the control digests and reach of 15,656/17,900 and 968/968 with
  zero timeouts, unclassified rows and in-subset `cq_bug` rows.
  [C1 commands](../../tests/fixtures/c1/README.md) ·
  [C2 control digests](../reports/benchcad-vision2code-solid-cut.md#cross-architecture-verification)

## Docs to update on completion

- Reconcile the ADR-0037 amendment, Architecture §§Dialects and The
  re-scored table, `PROVENANCE.md` and the Unreleased changelog.
- Record the verified totals and next blocker in the replay report,
  BenchCAD tools README, C3 roadmap and `AGENTS.md` current state.

## Open questions

None. Option A sets the scope. Steps 3 and 4 measure the replay gain.
