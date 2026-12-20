# Plan: reconstruction-grader

- Started: 2026-12-20
- Milestone: [C4 exact reconstruction grading](../ROADMAP.md#c4--editability-and-b-rep-reconstruction)
- Idea: docs/ideas/reconstruction-grader.md (absorbed)
- Decision: A, D, F accepted 2026-12-20 (`955545fb:docs/ideas/reconstruction-grader.md`).
  [ADR-0061](../adr/0061-grade-proven-reconstruction-boundary-agreement.md).
- Ref: `plan/reconstruction-grader`. Run both native CI jobs together
  on step 6. Retry transient failures on that revision, both jobs after
  fixes. No diagnostic ref anticipated.

## Goal

Grade a candidate against a private target for exact **boundary agreement**
in world coordinates. Start with vertical cylinders and
axis-aligned rectangular plates with two disjoint vertical through bores.
Reproduce the complete graded fixture table on both architectures. Report
proven matches over all frozen attempts as a lower bound.

## Non-goals

General trim equivalence, kernel changes, new dialect forms, public API,
editability, held-out task selection, baseline runs, training and release
stay outside this plan. Keep the C4 baseline ceiling of 0.9 for release.

## Design deltas

- **ARCHITECTURE §Reconstruction description** gains a sibling section on
  grading. ADR-0061 adopts the [glossary definition](../../GLOSSARY.md#programs-and-outcomes).
  Compare exact defining coordinates (signed zeros equal). Ignore equivalent
  frames, traversal, seams and subdivisions. Preserve material side, every
  component and cavity. Description v1 and its collision rules stay fixed
  (ADR-0060). Body bytes, measures, face counts, adjacency, selection
  grouping and reward cannot certify a match (ADRs 0001, 0005, 0008,
  0009, 0022). No tolerance, alignment or sampled fallback.
- **§Modules and §The sandbox** add a private comparison job under the
  existing limits. Keep geometry and frozen records in `describe/`, dispatch
  in `sandbox/`. Only program workers run programs. Pass checked body bytes
  to a separate worker, reread each in a fresh model and require full checks.
  Keep diagnostics verbatim and diagnostic bodies out of grading (ADR-0050).
  No oracle or harness imports. No public API, Status, reward
  or reward version changes (ADR-0021).
- **§Outcomes and §Determinism** separate execution and job failures from
  match, proven difference and undecided. Only a match earns 1. Count all
  others as zero and each reason separately. Retain invalid target rows
  and block publication. Version the grading rule independently. Order
  rows by frozen attempt, preserve exact values and exclude timing.

## Steps

Grade sets tier. **[1]** routine, mechanical checks. **[2]** careful,
numeric or semantic work within the design. **[3]** unproven, establish
an algorithm or isolation guarantee. **[CI]** requires native CI.

- [x] Step 1 **[3]** — Establish what arris 0.14.0 exposes on checked
  split cylinder and bore walls, changed seams and complementary arcs.
  Use constructed fixtures and isolated readback. Assert actual distinct
  patches survive readback. Record the proof obligations, evidence limits,
  grading rules and family admission criteria in ADR-0061. Endpoints
  alone cannot select an arc. Follow the deferral rule below for gaps.
- [x] Step 2 **[3]** — Wire the private job and validated reply through
  the zygote. Return undecided for unproved pairs. Test bad bytes on
  either side, checker failures, malformed frames, crash, timeout and
  successful reuse after failure. Verify only the comparison worker
  receives both bodies and no target reaches a program worker.
- [x] Step 3 **[3]** — Apply the family deferral rule to the vertical cylinder.
  Keep the [angular](../../tests/fixtures/regression/arris-cylinder-angular-trim/)
  and [axial](../../tests/fixtures/regression/arris-cylinder-axial-subdivision/)
  subdivision reproducers and test their undecided grades. Keep the
  desired matches as strict expected failures. [ADR-0062](../adr/0062-defer-cylinder-grading-with-rounded-angular-trims.md)
  records the proof blocker and the arris capability needed for admission.
- [x] Step 4 **[3]** — Apply the family deferral rule to the two-bore plate.
  Keep the [single-bore reproducer](../../tests/fixtures/regression/arris-bore-cap-trim-center/)
  and test its undecided grade, along with same-plate, shifted-bore and
  split-bore comparisons. [ADR-0061](../adr/0061-grade-proven-reconstruction-boundary-agreement.md#plate-proof-deferred)
  records the proof blocker and the arris capability needed for admission.
- [x] Step 5 **[3]** — Grade frozen attempts from execution outcomes.
  Test the five rows below plus separate undecided, invalid target and
  worker failure cases. Check counts, publication block, verbatim errors
  and absence of comparison on failed builds. Use Hypothesis over arbitrary
  program text through the fixture driver to assert one row per attempt.
- [x] Step 6 **[2]** — Replay rebuilds from description bytes alone and
  run the admission controls. Check description collisions. After checking
  authored expectations pin SHA-256 of ordered compact UTF-8 JSON rows
  with one LF each in `tests/fixtures/reconstruction/digests.json` under
  a new key. Repeat in fresh workers and assert the same digest.
- [x] Step 7 **[2]** **[CI]** — Verify the pins through both native gates.
  Record revision, job links, locked versions, commands, admitted families,
  counts and digests in `tests/fixtures/reconstruction/README.md`. The
  version 2 diagnostic grade digest reproduced on both architectures at
  `cb5d9f9e` (run `50569052721`). Both families are deferred, so grader
  acceptance remains open under the deferral rule.

## Acceptance

Run `uv run --locked pytest -q tests/describe` and `tools/gate.sh` offline.
[Prior evidence](../../tests/fixtures/reconstruction/README.md) at
`7590a0b8` on Ubuntu 24.04 x86-64 and aarch64 with locked CPython 3.12.3,
arris 0.14.0 and NumPy 2.3.4 covers 36 description tests, three descriptions
and four outcomes via the same pytest command. Preserve both existing
pins. The idea's 3/5 is an expectation. Fresh grading evidence is required.

- Freeze attempts in order for plate-4001, plate-4002 and cylinder rebuilt
  from their own descriptions, plate-4002 against plate-4001, then `if`
  against cylinder. Expect four `ok`, one `syntax`, three matches, one
  proven difference, one failed build, zero undecided and 3/5 credit.
  Include source, licence, dialect, program and target digests, versions,
  statuses, diagnostics, available measures, grade and credit in each row.
- Use the existing radius 2 × height 3 mm cylinder and 20 × 20 × 2 mm
  plates with radius 1 mm bores at x = ±4.001 or ±4.002 mm, y = 0.
  Require zero collisions for known distinct targets, zero wrong or
  undecided admission controls per admitted family and identical graded
  table digests on x86-64 and aarch64.
- **Deferral rule.** Before freezing, defer a family if a required proof
  is unavailable. Keep its minimal reproducer, document the missing
  capability in `../arris/docs/ideas/` and record the evidence in ADR-0061
  or a follow-up ADR. For a deferred family, replace its proof step with
  a test of the undecided outcome on the reproducer. Keep all five diagnostic attempts, mark unproved
  comparisons undecided and report actual counts. Never claim 3/5 or
  admission of both families without proof. If neither family qualifies, report the
  blocker and leave grader acceptance open.

## Docs to update on completion

- Verify ARCHITECTURE sections above, ADR-0061 and the fixture README.
- Update ROADMAP §C4 and AGENTS.md Current state with admitted families,
  deferred families and native evidence. Keep C4 open.

## Open questions

- *Settled in step 1:* `write_body_json` on arris 0.14.0 exposes
  oriented faces and both uses of a seam in ordered coedges, with analytic
  curve ranges and chart curves. Use a fail-closed adapter to native v1
  to verify the narrow wall proof. Complementary arcs have identical
  unordered endpoints. The checked split constructions preserve their
  separate chart intervals.
- *Settled in step 4:* The [single-bore reproducer](../../tests/fixtures/regression/arris-bore-cap-trim-center/)
  preserves the one-representable-value difference between each cap's
  mapped trim center and its shared 3D rim on arris 0.14.0. Defer the
  plate family under the deferral rule. Keep its three diagnostic attempts
  with undecided grades and count them in the denominator.
- *Settled in the step 3 repair:* The native binary64 angular parameters
  and the declared period do not prove exact shared trim images. The
  original wall proof also did not cover genuine axial partitions.
  Defer vertical cylinders under the deferral rule in
  [ADR-0062](../adr/0062-defer-cylinder-grading-with-rounded-angular-trims.md).
  Grading version 2 preserves five attempts with four undecided grades
  and one failed build. Grader acceptance remains open.
