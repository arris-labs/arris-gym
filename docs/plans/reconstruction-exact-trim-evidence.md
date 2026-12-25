# Plan: reconstruction-exact-trim-evidence

- Started: 2026-12-25
- Milestone: [C4 reconstruction grading](../ROADMAP.md#c4--editability-and-b-rep-reconstruction)
- Idea: docs/ideas/reconstruction-exact-trim-evidence.md (absorbed).
  [Decision A](https://github.com/arris-labs/arris-gym/blob/7b3508af/docs/ideas/reconstruction-exact-trim-evidence.md#decision)
  settled independent admission. [ADR-0063](../adr/0063-grade-proved-cylinder-boundaries.md)
  covers cylinders. The remaining plate scope is at `392e3b2e`.
- **[CI]** Run on `plan/reconstruction-exact-trim-evidence`. Seek joint approval for
  a post-review push, both push-triggered `ci.yml` jobs, same-ref fixes
  and reruns as needed. No diagnostic ref anticipated.

## Goal

Prove boundary agreement for axis-aligned rectangular plates with two
vertical through bores on arris 0.15.0. Admit the family under
[ADR-0061](../adr/0061-grade-proven-reconstruction-boundary-agreement.md)
only if equivalent builds match, changed boundaries have exact witnesses
and both native replays agree. Otherwise document the missing proof.

## Non-goals

General profiles, grading blind bores or cavities for credit, mixed-axis
cylinder repairs, dependency changes, editability, C4 closure and release.

## Baseline

The [readback report](../reports/arris-0.15.0.md#c4-reconstruction-readback)
for `2ccfa38b` records the Linux x86-64 probe with CPython 3.12.3, arris
0.15.0 and NumPy 2.3.4 via `uv run --locked pytest -q tests/describe`.
Plate-4001, plate-4002 and plate-split-bore yielded 8/8/9 regions and
36/36/42 directed uses after Full with zero unchecked items.
At `4727f244` both [native gates](../../tests/fixtures/reconstruction/README.md#grading-version-3-on-arris-0150)
reproduced v3 at 1/5 with three undecided plates. Fresh runs required.

## Design deltas

- Architecture §Reconstruction grading and §Determinism. ADR-0064 amends
  ADR-0061 for plates. Preserve the private comparison worker, separate fresh
  models, Full with zero unchecked items, limits and verbatim diagnostics.
  No public type, API form, description v1, reward or attempt changes.
- In `describe/_native.py` reconcile complete [world trim images](../ARRIS_API.md#trimevidence)
  with the whole solid inventory. Handle multiple ordered loops, planar
  line and circle pcurves, vertical planes and reversed face occurrences.
  Verify roles, positions, vertices and two reciprocal, reversed uses per
  edge. Reject extra shells, free or unused entities and unresolved records
  for a plate. Preserve the cylinder inventory and single-loop constraints.
  `reconcile_plate_regions` returns the sole shell's regions in native face
  order after reconciliation. Its cap loops retain native order, which can
  place the outer loop after the holes.
- In private `describe/_plate.py` require congruent XY rectangles at distinct
  heights facing down below and up above. Prove each ordered perimeter and
  four outward side rectangles meet along the same twelve box edges.
  Each cap has two oppositely wound complete inner rings on the same pair
  of circles in XY. Under [arris ADR-0153](../../../arris/docs/adr/0153-certify-cardinal-plate-trims.md)
  use spatial centers even where cap projection loses one representable
  value. Check positive radii, strict clearance to all sides and squared
  center distance greater than squared radius sum with exact dyadics.
- Reuse the wall proof in `_cylinder.py` with explicit inward orientation. Assign
  each patch to its own bore. Prove opposing rims and generators, including
  seams and internal joins, and multiplicity one per angular sector per
  height band from cap to cap. Exclude all remaining material boundaries.
  Compare six box bounds and sorted (x, y, radius) triples exactly with
  signed zeros equal. A proved plate and a proved solid cylinder collection
  differ by the plate's vertical planar patches.
- A failed proof gives no difference. For each negative control independently
  prove a nonempty boundary patch absent from the proved plate, e.g. a
  horizontal region strictly between cap heights. Establish occurrence,
  exact support and nonzero extent even if whole-body evidence is incomplete.
  Never infer a patch from a face count, untrimmed support, rounded vertex,
  Full alone or a refusal. Preserve incomplete evidence by side, including
  in the private frame, rows and counts if a witness coexists with it.

## Steps

**[1]** routine, mechanical tests. **[2]** careful, numeric or geometric
work within the design. **[3]** unproven, establish correctness or settle
a rule. Each grade is its tier.

- [x] Step 1 **[3]** — Build blind-bore and enclosed-cavity variants of
  plate-4001 through `run`. Probe fresh readback in isolation. Demonstrate
  each proposed witness against the authored plate and reject degenerate,
  unreferenced and coincident-cap counterexamples. Record the evidence.
- [x] Step 2 **[2]** — Extend inventory reconciliation. In `test_native.py`
  recover all 36/36/42 uses and reject swapped hole positions, wrong
  roles, missing opposites, endpoint substitutions and unused records.
- [x] Step 3 **[3]** — Prove the exterior and paired cap holes. Test wrong
  winding, displaced sides, mismatched caps, touching and overlapping
  circles, one-step clearance and the original rounded chart discrepancy.
- [x] Step 4 **[3]** — Prove inward walls tile each bore and compare proved forms.
  Test angular, axial and combined subdivisions, a gap or overlap in one
  band, reversed material, exchanged rims and extra walls. Rerun cylinders.
- [x] Step 5 **[3]** — Exercise the proposed comparison in an isolated
  test job with both witnesses and all controls below. Generate valid
  dyadic dimensions, radii and placements with Hypothesis through `run`.
  Check reordered cuts and single-coordinate changes in both orders.
- [x] Step 6 **[3]** — Commission independent proof and counterexample
  review before freezing expectations or native CI. Check both subdivision
  axes separately and together, every rounded-to-exact conversion, topology,
  uniqueness and both witnesses. Add regressions, repeat review after fixes
  and record the decision and proof in ADR-0064.
- [ ] Step 7 **[3]** — Wire reviewed proofs in `sandbox/_comparison.py`
  and v4 in `describe/_grading.py`. Run step 5 through real comparison.
  Move deferred expectations in `tests/describe/test_grader_evidence.py`,
  `test_cylinder_grade.py` and `test_grading.py` together. Test diagnostic
  validation, refusals and counts. Update living docs and only the grade
  pin in `tests/fixtures/reconstruction/digests.json` after assertions pass.
- [ ] Step 8 **[2]** **[CI]** — Verify both Ubuntu 24.04 jobs at one revision
  via `uv sync --locked` and `tools/gate.sh`. Record revision, job links,
  counts and all three hashes in `tests/fixtures/reconstruction/README.md`.

## Acceptance

Run `uv run --locked pytest -q tests/describe` and both native gates.
Require zero wrong or undecided admitted controls in either order. Match
self, reordered cuts and split bores. Prove differences for ±4.001 versus
±4.002 mm, changed bounds, radius or placement, blind bore, hidden cavity
and proved cylinder versus plate. Keep the single-bore reproducer and
uncertified mixed-axis controls undecided. Retain all v3 cylinder proofs.

Rebuild all three distinct targets from description bytes alone with zero
collisions. Repeat the ordered table in fresh workers. Require five target
`ok`, four candidate `ok`, one `syntax`, grades match/match/match/different/none,
credits 1/1/1/0/0, lower bound 3/5 and zero comparison failures or refusals.
Both architectures reproduce the v3 description and outcome pins and the
same new full grade digest.

If a required proof fails, take the deferral path immediately. Independently
review the blocker, retain minimal strict expected failures and undecided
regressions, record ADR-0064 here and file any kernel capability idea in
`../arris/docs/ideas/`. Skip activation, verify v3 and its three pins at
1/5 locally and in step 8. Divergent native evidence blocks admission.

## Docs to update on completion

- `docs/ARCHITECTURE.md` §§Reconstruction grading, Determinism and
  `docs/ROADMAP.md` §C4, including any remaining deferral.
- Reconstruction fixture README and `AGENTS.md` current state. Preserve
  historical reports and ADRs. No new glossary term.

## Open questions

- *Settled in step 1, confirmed in [ADR-0064](../adr/0064-grade-proved-two-bore-plates.md).*
  Full passes for both variants of plate-4001 on arris 0.15.0. The whole-body trim query returns
  `boundary` and no regions for either. The checked native body independently
  proves a nonzero horizontal disc at z = 0 for the blind bore and a
  nonzero horizontal rectangle at z = −0.5 for the cavity. A proved plate
  has horizontal patches only at its cap heights, so each local patch
  strictly between those heights proves a difference. See the
  [fixtures and exact evidence](../../tests/fixtures/reconstruction/README.md#interior-horizontal-witnesses).
