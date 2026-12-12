# ADR-0048 — Admit verified compound STEP targets

- Status: accepted
- Date: 2026-12-12
- Amends the target admission in [ADR-0011](0011-a-target-is-the-oracles-step-read-in-a-step-worker-and-committed.md)
  and the preflight in [ADR-0032](0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md).

## Context

The pinned BenchCAD cohort contains 827 oracle successes with two to nine
material pieces. The frozen upstream exports retain the same solid
counts. The render and both grade inputs have complete, attributed
world-coordinate meshes on 820 IDs. Among those, 643 give self-IoU 1
and 177 hit a voxelization `MemoryError`. The remaining seven fail
tessellation. The upstream grader returns zero in both failure cases.
The separated-box controls penalize either omitted piece, and the moved
box's world bounds detect the translation before normalization.
[Capture evidence](../../tests/fixtures/benchcad-compound-targets/#frozen-c2-cohort) ·
[Upstream controls](../../tests/fixtures/benchcad-compound-targets/controls/)

## Decision

**Use one checked target body for every caller.** Keep the single-solid
path as in ADR-0011. For several imported solids, require the following
evidence from the pinned wheel in the step worker. Use the same policy
for every source. [Wheel API](../ARRIS_API.md#stepread)

1. Establish one coordinate system with `StepRead.products`. Require
   one root with an exact identity placement. The root may own all the
   indices directly and have no children. In a tree with children,
   require each leaf to own one or more indices and each internal
   occurrence to own none. Require a product ID at each occurrence and
   use every product ID, solid `file_id` and index exactly once.
   The leaf or root indices must cover precisely the indices in
   `StepRead.solids`, and every `StepSolid.instance` must be zero.
2. Require an explicit finite 4 × 4 placement at every occurrence.
   Beyond the root, permit the identity and pure translations, with
   the identity 3 × 3 linear part and final row `[0, 0, 0, 1]`.
   Compare those entries exactly. `read_step` has already applied placements
   on the ancestor path to returned bodies. Use those world-space
   bodies as returned. Support for rotations, other transforms and
   assembly reuse needs its own evidence.
3. Check all bodies and require a known count of one material piece per
   imported solid. Use `interference` on each pair in solid index order.
   Require `apart` for every pair. A pair's bounding boxes can overlap
   while its material stays apart. Call `fuse_many` in
   `StepRead.solids` order only after all pairs pass.
4. Require the fused body to preserve volume and area sums, the
   volume-weighted centroid, and the per-axis union of the component
   padded bounds. Accumulate in solid index order using `math.fsum`.
   Compare finite values with finite positive volume and area. For
   volume and area use absolute error at most `1e-12` times the
   greater magnitude of the two values. Use the same factor for
   each centroid and bounds coordinate, with the scale at least one.
   Require an exact known material count equal to the number of input
   solids and an exact shell count equal to the sum of input shell
   counts. The difference between shell and material counts counts
   sealed cavities. Use the existing body measures, including their
   material count, and compare the independent body worker's checked
   readback with the same component expectations under the original
   shared deadline. The single-solid padded bounds convention stays
   in force.

The geometry controls bound the measured residuals by `1e-12` in
each displayed unit. The Gridfinity export gives volume, area,
centroid and bounds residuals of at most `6.4e-11`, `2e-12`,
`1e-12` and `1e-12` respectively. The relative factor with a
coordinate floor covers these observations and permits comparisons
near zero without making the volume or area allowance absolute for
small pieces. The bounds comparison uses the same arris query on both
sides. Compare with component measures and closed forms, given the
known Open CASCADE compound centroid discrepancy.
[Geometry evidence](../../tests/fixtures/benchcad-compound-targets/geometry.json) ·
[Compound measures](0016-a-cq-compound-is-one-solid-whose-body-holds-a-shell-per-piece.md)

**Keep native refusals and return the whole target or its failure.**
Preserve a `read_step` exception and the first reported solid refusal
in `StepRead.solids` file order with its kind, message and entity.
Inspect all solid refusals before missing bodies or placement policy.
If there is no solid refusal, preserve the first reported occurrence
placement refusal in root-first tree order. Check pairs in
lexicographic order, stopping at the first failure. Preserve native
exceptions from the kernel calls, including a refusal from
`interference` or `fuse_many`. Zero solids, missing evidence,
unsupported placement, a verdict other than `apart` and a failed
preservation check each give `runtime` with a specific reason. The
body worker's checker failures retain the checker violations. Invalid
worker frames, worker loss and deadline expiry use the existing crash
and timeout rules. No failure delivers a target body.
[Placement and contact controls](../../tests/test_benchcad_compound_geometry.py)

`rescore` retains program failure precedence. A successful program
with a failed target ends at `target` with reward −1. A failed
program ends at `program` even when its target also fails. The score
schema, formula, config and reward version continue to apply to every
pair reaching scoring.
[Reward version](0021-an-arris-bump-moves-the-recorded-arris-version-not-the-rewards.md)

**Preflight every selected BenchCAD ID.** Keep the oracle
self-comparison targets on the ADR-0011 export path. For the upstream
comparison, verify the pinned program identity and both hashes of
the upstream STEP. Use those same frozen bytes for Gym, the render
and the upstream grade. Include an ID on the dispatch eligibility
list only when the verified export yields a checked Gym target,
the canonical render succeeds, all material pieces are traced in the
render and both grade mesh inputs, and the upstream self-grade
completes with IoU 1. Reuse the capture's existing face triangulation
evidence where it completes attribution. Record each failed or
unavailable check, including missing export, rejected target, failed
render, missing or incomplete trace, and failed upstream self-grade.
Mesh evidence alone leaves the 177 voxelization failures ineligible. Check Gym
admission for each verified STEP, including exports with known upstream
failures. Keep every selected ID in preflight and all-task denominators.
Failed preflight IDs receive no model dispatch or fabricated grade.
Compute paired means only for actual pairs and report their denominators alongside
the all-task counts, following ADR-0034.
[Frozen BenchCAD cohort](../../tests/fixtures/benchcad-compound-targets/#frozen-c2-cohort) ·
[Aggregation rules](0034-aggregate-matched-vision2code-grades-over-frozen-inputs.md)

## Consequences

- `gridfinity_bin_003403_s20260505` has one identity root and two
  identity leaves. Its pieces are apart and readback preserves two
  pieces and two shells. The upstream render and both grade meshes
  attribute all 44 triangles to those same pieces in their export
  positions. Together with self-IoU 1, this establishes eligibility
  from the frozen STEP and the upstream checks.
  [Real export check](../../tests/test_benchcad_compound_geometry.py)
- The duplicate boxes fail the pair check. Reuse, multiple roots and
  an occurrence owning both solids and children fail placement, even
  with successful individual bodies. The translated boxes pass
  placement without a second translation, and the cavity control
  preserves two pieces and three shells. The ball knob encounters the
  sphere's native STEP refusal before placement is considered.
  [Geometry controls](../../tests/fixtures/benchcad-compound-targets/)
- `hollow_tube_013566_s20260505` passes placement, separation and
  upstream checks. Its volume differs from the component sum by
  `7.8761e-5` mm³ before serialization, outside the decided bound.
  Body readback reproduces that value. Keep the target ineligible
  while the discrepancy is outstanding.
  [Hollow tube regression](../../tests/fixtures/regression/step-compound-volume/)
- Replay all 827 IDs and the C1 single-solid control on x86-64 and
  aarch64 before landing the admission change. Replay determines
  how many targets pass these rules.
  [C3 acceptance](../ROADMAP.md#c3--re-scored-benchmarks)

## Alternatives considered

- Accept several bodies without product evidence. The multiple-root
  and mixed-placement controls have the same valid bodies and
  separation as the accepted boxes, with insufficient placement evidence.
- Use one assembly transform pass over the bodies. The translated
  control shows that this applies its translation twice.
- Use the upstream self-score alone as a preservation check. The
  omission, placement and voxelization controls show why world-space
  attribution and a completed grade are both needed.
