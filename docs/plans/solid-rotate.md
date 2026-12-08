# Plan for `Solid.rotate`

- Started 2026-12-08.
- Milestone C3 re-scored benchmarks. [Roadmap](../ROADMAP.md#c3--re-scored-benchmarks)
- Idea: `docs/ideas/solid-rotate.md` (absorbed). The idea was parked in
  `54b23ae`. The subsequent `$plan it` reopens the narrow tuple form
  from option B. The probe is recorded in `63a48cd`.
- CI ref `plan/solid-rotate`. Use the same ref for timing diagnostics and
  reruns. Group the gate, C1 fidelity and rescore, both C2 corpora and the
  eleven Vision2Code arms on x86-64 and aarch64. The CI step requires a push.

## Goal

`cq.Solid.rotate(start, end, angle, /)` returns a rotated copy of a solid
or compound about a directed world line. Run the frozen Matched Luna
`phone_stand_007788_s20260505` through both turns and its final fuse to a
paired score. The probe projects 297 paired scores and 276 useful pairs
across the 720 records. Both normalized voxel IoUs for Luna are expected to be
zero. [Standalone wire control](../reports/benchcad-vision2code-cq-wire.md)

## Non-goals

Vector or list endpoints, keywords, rotation of other shape types, local
function return inference, and fixes for native rotated circular-cap bounds
or oblique revolve selection. Use the existing frozen inputs, upstream
grades, arris 0.13.0 and reward version 1.

## Design deltas

- Add `Solid.rotate(self, axisStartPoint: tuple[float, float, float],
  axisEndPoint: tuple[float, float, float], angleDegrees: float, /) -> Solid`.
  Require two actual three-number tuples and a signed angle in degrees.
  Accept real `int` and `float` values while excluding `bool` and objects
  that imitate the admitted kinds. Wrong forms raise `UnsupportedApi`
  naming `Solid.rotate`. Conversion overflow is `runtime`. A valid zero
  angle returns a fresh copy. A compound moves as one body and the source
  remains usable. [ADR-0016](../adr/0016-a-cq-compound-is-one-solid-whose-body-holds-a-shell-per-piece.md) ·
  [Existing solid transforms](../adr/0042-cq-solid-scale-copies-about-the-world-origin.md)
- Share ADR-0043's world-line motion and cylindrical seam transform within
  `cq`. Preserve rounding, finite direction rescaling, the distant-pivot
  calculation and native validation order and refusal details. Use the
  wheel's `Solid.moved` and the checked body path. Transform known seam
  points, axes and sides with their body, and carry the standalone cleanup
  marker and bounds policy. `Workplane.rotate` owns its drawing context,
  verified revolve meridian and selection marker as before. CadQuery/OCP
  run in the locked oracle worker. Amend ADR-0043 with the standalone
  contract and its link to ADR-0046. [ADR-0043](../adr/0043-cq-workplane-rotate-turns-the-current-solid-about-a-world-line.md) ·
  [ADR-0046](../adr/0046-cq-solid-clean-unifies-edge-selection-when-wrapped.md) ·
  [Wheel API](../ARRIS_API.md#solid)
- Declare `Solid.rotate(tuple, tuple, num)` once for runtime and static
  reach under ADR-0012. Test receiver continuity through a factory alias,
  assignment and chain, plus a solid from `Workplane.val()`. Luna's local
  `make_panel` receiver remains unresolved in the census. Its gain is
  measured by runtime replay. [ADR-0012](../adr/0012-reach-is-decided-statically-from-the-subsets-declarations.md)
- Migrate the live Luna blocker assertions in `tests/test_cq_wire.py` and
  `test_replay_rescores_changed_record_offline` in
  `tests/test_benchcad_cq_wire_replay.py` with the lift. The prism test keeps
  its prism check and compares the full Luna program with the original
  oracle. Move live Luna scoring to the new rotation checks. Keep the
  historical assertions over `cq-wire/replay.json` and the archived
  `cq-wire/stages.jsonl`. The recorder re-creates the stage evidence from the
  introducing checkout. Clarify that checkout in the fixture README and
  update the live subset-count doctest from 74 to 75.

## Steps

**[1]** routine with an established design and mechanical checks.
**[2]** careful with numeric, geometric or semantic checks.
**[3]** unproven with semantics or an algorithm to establish.
Grades select tiers in `.agents/tiers.md`.

- [x] Step 1 **[3]** Use `tools/oracle_run.py` for standalone box,
  compound and cleaned cylinder controls. Contrast the frozen original
  and the rotation-only Workplane substitution using `vision2code.py
  prepare-matched --include-api-arms` and `replay --record-id` for the
  control. Record hash-verified input provenance, oracle measures and
  closed forms under `tests/fixtures/solid-rotate/`. Check standalone
  numeric edge cases against ADR-0043 and inspect the curved and Luna bodies.
- [x] Step 2 **[2]** Share the native motion and seam transform underneath
  `Workplane.rotate`. Compare existing control statuses, refusal details,
  measures and body hashes before and after the extraction using
  `tests/test_cq_rotate.py` and the rotation regressions. Exercise the
  drawing context and full-revolve selectors.
- [x] Step 3 **[2]** Add the public form, runnable docstring, seam and
  cleanup carry-through and census tests. Migrate the live blocker checks.
  Generate boxes, offsets and signed quarter turns with Hypothesis and
  check source reuse, closed forms and repeatable body digests. Check
  compounds, zero turns, malformed forms and native axis or angle refusals.
  Score frozen Luna once against its original target. Amend ADR-0043 and
  update the dialect docs, provenance and Unreleased changelog.
- [x] Step 4 **[2] [conductor-run]** Run the [eleven-arm offline replay](../../tools/benchcad/README.md#translation-replay)
  and compare it with the standalone wire replay. Store input hashes,
  Luna's before and after rows, remaining blockers and all per-arm digests
  in `tests/fixtures/benchcad-vision2code/solid-rotate/replay.json` with an
  offline verification test. Time Luna with `tools/benchcad/timing.py --record-id`
  on its full Matched bundle. Record the results in
  `docs/reports/benchcad-vision2code-solid-rotate.md` and prepare the CI jobs.
- [x] Step 5 **[2] [CI] [conductor-run]** Run the grouped verification on
  `plan/solid-rotate` after push authorization. If a probe approaches a
  deadline, time Luna on each architecture with four workers before the full
  matrix. Record machine settings, smallest margins, digests and artifact
  links in the replay report.

## Acceptance

- `uv run --locked --offline pytest tests/test_cq_rotate.py tests/test_cq_solid_rotate.py tests/test_cq_wire.py tests/test_reach.py tests/test_census_program.py tests/test_regression.py`
  and `tools/gate.sh` pass. A 2 × 4 × 6 box centered at `(3, 5, 7)` turned
  by −90° about the line through `(1, 2, 0)` and `(1, 2, 1)` gives centroid
  `(4, 0, 7)` and bounds `(2, −1, 4)` to `(6, 1, 10)`, with volume 48 and
  area 88. Compare admitted controls with their closed forms and the locked
  oracle under ADR-0005. The native circular-cap bounds regression stays strict.
- Luna yields one checked solid with 14 planar faces and agrees with
  the oracle's volume `0.024363246022858488`, area, centroid and bounds.
  Both normalized voxel IoUs are 0. The edited control's exact IoU was
  `1.876292898954676e-7` and reward `0.20218979850253974`. Record and explain
  any difference on the frozen original. Verify the replay via
  `tests/test_benchcad_solid_rotate_replay.py` with both artifact roots.
  Require 297 paired scores, 276 useful pairs, 310 upstream scores, zero
  Gym timeouts and equality of the other 719 Gym rows against the control.
  All eleven digest pairs agree across architectures at four workers with
  5 s program and target deadlines and a 60 s scoring deadline.
- Match the [standalone wire control digests](../reports/benchcad-vision2code-cq-wire.md#cross-architecture-verification)
  for C1's 300 fidelity agreements and 300 exact-IoU-1 scores. Run C2
  `tools/cq_corpus.py --replay-oracle-rows` against the committed oracle
  reports and verdicts at four workers with 240 s for BenchCAD and 30 s
  for CAD-Recode. Match control digests, reach of 15,656/17,900 and 968/968,
  and 12,824 and 916 agreements. Require zero timeouts, unclassified rows
  and in-subset `cq_bug` rows.

## Docs to update on completion

Reconcile ADR-0043, Architecture §§The census, Dialects and The re-scored
table, `PROVENANCE.md`, the Unreleased changelog and the affected fixture
READMEs. Record replay commands, quantities and the next blocker in the
BenchCAD tools README, C3 roadmap and `AGENTS.md` current state.

## Open questions

- *Settled* in step 1. The standalone and Workplane oracle reports agree
  across all 14 boundary cases. Both oracle forms give incorrect placements
  on the two distant-axis controls. The Gym closed forms and native refusal
  contract govern step 3. [Numeric boundary controls](../../tests/fixtures/solid-rotate/README.md#numeric-boundaries)
- *Settled* in step 4. The frozen original's body digest and full score
  match the Workplane substitution. The diagnostic fixture recorded
  geometry and scores. The original's minimum concurrent scoring margin
  is 59.541 s in the local probe. Step 5 verifies the margins and digests
  on both architectures. [Local replay and timing](../reports/benchcad-vision2code-solid-rotate.md)
- *Verified* in step 5. All 14 jobs pass on the verification ref. The
  eleven replay digest pairs and C1 and C2 controls reproduce on both
  architectures. Luna's smallest concurrent margins are 59.239 s on
  x86-64 and 59.345 s on aarch64.
  [CI evidence](../reports/benchcad-vision2code-solid-rotate.md#cross-architecture-verification)
