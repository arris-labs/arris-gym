# Plan: reconstruction-cylinder-admission

- Started: 2026-12-25
- Milestone: [C4 reconstruction grading](../ROADMAP.md#c4--editability-and-b-rep-reconstruction)
- Idea: docs/ideas/reconstruction-exact-trim-evidence.md (cylinder part absorbed,
  [decision A](../ideas/reconstruction-exact-trim-evidence.md#decision), `7b3508af`)
- **[CI]** Run on `plan/reconstruction-cylinder-admission`. Seek approval together for
  one push after independent review, push-triggered CI (`ci.yml`, both native
  jobs), same-ref fixes and CI reruns if needed. No diagnostic ref expected.

## Goal

Grade vertical solid cylinders on arris 0.15.0 by proving boundary agreement
across seams, angular splits and axial splits. Admit them independently under
[ADR-0061](../adr/0061-grade-proven-reconstruction-boundary-agreement.md)
only after every cylinder control and both native replays pass.

## Non-goals

- Next milestone — two-bore plate admission, including split inward walls.
- General surface overlays, editability, held-out release and dependency changes.

## Baseline

At `2ccfa38b`, Ubuntu 24.04 x86-64 and aarch64 with locked arris 0.15.0
and NumPy 2.3.4 reproduced grading v2 at 0/5 (four undecided, one syntax)
via `uv sync --locked` and `tools/gate.sh`. The [readback report](../reports/arris-0.15.0.md#c4-reconstruction-readback)
records all three pins and the local Linux x86-64 CPython 3.12.3 probe
(`uv run --locked pytest -q tests/describe`). Original, turned, angular
and axial cylinders yielded 6, 6, 12 and 10 directed uses. Fresh runs required.

## Design deltas

- [Architecture §Reconstruction grading](../ARCHITECTURE.md#reconstruction-grading).
  ADR-0063 supersedes [ADR-0062](../adr/0062-defer-cylinder-grading-with-rounded-angular-trims.md)
  for proved cylinders only. Trust complete [TrimEvidence](../ARRIS_API.md#trimevidence)
  under [arris ADR-0152](../../../arris/docs/adr/0152-decode-cardinal-cylinder-trims.md).
  Never infer exact rays from raw radians, rounded pcurves or tolerance.
- Keep fresh Full checks and dispatch in `sandbox/_comparison.py`. Private
  `describe/` geometry runs inside that worker. Account for all solid
  topology, including free entities, using native JSON for inventory only.
  Reject unknown records and unresolved references. Handles stay local.
- Per shell require two complete opposite disks facing down below and up
  above, common axis XY and positive radius, outward walls only. Partition
  at every exact Z endpoint between caps. In each band mark the four sectors
  between cardinal rays by start ray and signed half-turn sweep, modulo
  one turn. Require multiplicity one everywhere and exact opposing joins.
  Check closure at band boundaries, both seam uses and every cap rim.
- Compare nonempty sorted collections of (axis XY, radius, low Z, high Z)
  only after both proofs succeed. Require strict pairwise separation in Z
  or squared XY distance greater than squared summed radii using exact
  dyadics. Signed zeros agree. Equal collections match, unequal ones prove
  difference. An incomplete proof or unchecked item leaves the grade undecided.
- Private `ComparisonFrame` and `_grading` rows retain incomplete evidence
  reason and entity per side when present. Count reasons separately.
  Preserve native write refusals verbatim and readback and worker failures
  as distinct outcomes. No public API, description v1 (ADR-0060),
  reward (ADR-0021), glossary or layer change.

## Steps

**[1]** routine, mechanical checks. **[2]** careful, geometry or semantics
within this design. **[3]** unproven, correctness must be established.
Grade sets the execution tier.

- [x] Step 1 **[3]** — Establish evidence sufficiency before changing credit.
  Extend the isolated probe to all cylinder controls below. Check observed
  supports, directed uses and component inventory against construction,
  especially reversed axes, adjacent radii and the two-shell body.
- [x] Step 2 **[3]** — Reconcile each checked body's complete regions with
  native inventory in `describe/`. Require reciprocal positions, same edge,
  reversed bounded images and correct loop roles. Test missing seam copies,
  unused geometry, duplicate occurrences, broken references and free entities.
- [x] Step 3 **[3]** — Prove disk closure and exact wall tiling per shell.
  Test wraps, complementary half turns, the z = 1 join, simultaneous splits
  in both directions and defects confined to one band. Reject gaps, overlaps,
  wrong material sides, extra winding and mismatched incident patches.
- [x] Step 4 **[2]** — Compare proved collections privately. Test both orders
  below, reordered components, strict separation, touching and nested shells.
  Use Hypothesis through `run` for exactly representable constructions,
  equivalent builds and single-coordinate changes with independent expectations.
- [ ] Step 5 **[3]** — Obtain independent proof review before freezing grades
  or starting CI. Have a separate reviewer challenge each subdivision direction,
  their combination, topology completeness and every rounded-to-exact conversion.
  Record findings in the plan, fix counterexamples with regression
  fixtures and rerun the proof tests before accepting the rule.
- [ ] Step 6 **[2]** — Carry incomplete trim diagnostics through private frames,
  rows and counts. Check tied-caps (`boundary`, Face 0) on either or both sides,
  missing fields on success, query errors and existing refusal and isolation
  controls. Adjust tied-caps assertions in `test_cylinder_grade.py` here.
  Keep the v2 frozen grades until activation.
- [ ] Step 7 **[2]** — Activate grading v3, write ADR-0063 with review
  findings and index it. Run the cylinder proof controls through the normal
  comparison worker and remove their temporary isolated proof probe.
  Replace deferred cylinder expectations in `test_cylinder_grade.py`
  (including strict xfails) and `test_grading.py` (including recovery after
  faults). Update `_comparison.py`,
  `_grading.py`, reconstruction and both cylinder regression READMEs,
  Architecture and Roadmap together. Keep historical ADRs and reports.
  Assert the rows below before measuring and pinning only `grades_sha256`.
- [ ] Step 8 **[2]** **[CI]** — Run both locked gates at one reviewed revision.
  Record revision, job links, counts and all three matching SHA-256 values
  in `tests/fixtures/reconstruction/README.md`. Admit only on agreement.

## Acceptance

Run `uv run --locked pytest -q tests/describe` and both native CI gates.
Use [constructed fixtures](../../tests/fixtures/reconstruction/README.md)
in both argument orders with zero wrong and zero undecided cylinder grades.

- Match original, turned seam, reversed axis, split cylinder and both
  `arris-cylinder-angular-trim` and `arris-cylinder-axial-subdivision`
  against the original. Prove difference for shifted, shorter, next radius
  and extra material. Keep tied-caps and plate comparisons undecided.
- Require the generated properties, raw chart regressions, description-only
  rebuilds and zero collisions among the three distinct targets.
- Replay twice in fresh workers. Five targets ok, four candidates ok and
  one syntax. Ordered grades are undecided, undecided, match, undecided,
  no grade. Credit 1/5, zero readback failures, write refusals or worker
  failures. Keep description and outcome pins in `digests.json` unchanged.

## Docs to update on completion

- Verify Architecture §Reconstruction grading, ADR index, fixture evidence
  and Roadmap C4 against native runs. Update `AGENTS.md` current state.
  Keep plate admission and overall C4 acceptance open.

## Open questions

- **Settled in step 1.** Fresh isolated readback after Full checking yields
  complete supports and reciprocal directed uses for all ten cylinder
  programs. The native inventory accounts for every record, including both
  outward shells of the extra-material control. The reversed chart has an
  outward wall with sweep −2 and the cap normals still point down and up
  in increasing Z order. The adjacent binary64 radius survives in both
  disks and the wall. Tied-caps has two native shells and incomplete
  evidence at `Face` 0 with reason `boundary`. See the
  [constructed controls](../../tests/fixtures/reconstruction/README.md#grading-version-2-on-arris-0150).
  Step 2 verifies topology in the comparison path. If review finds an
  unresolved proof gap, retain a minimal undecided reproducer, record the
  missing capability for arris and keep v2 under ADR-0061.
