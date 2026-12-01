# Plan for `Workplane.val`

- Started 2026-12-01.
- Milestone C3 re-scored benchmarks. [Roadmap](../ROADMAP.md#c3--re-scored-benchmarks)
- Requested by the human as “Workplane.val”.
- CI ref `plan/workplane-val`. Run the Vision2Code, C1 test/rescore and C2
  fidelity matrices together on x86-64 and aarch64. Use the same ref for
  any timing run and rerun the affected matrices together after a fix.

## Goal

The `cq` subset exposes the current stack's solid or compound through
`Workplane.val()`. Programs can return that value, use it as a cut tool,
or read its world-space bounds with `Solid.BoundingBox()`. The bounds
query gives two of the 16 first blockers a path through the existing
`Workplane.translate()`. The frozen Vision2Code replay measures the
paired scores, useful pairs and the next blocker on each affected record.

## Non-goals

Other stack objects, `vals()`, standalone scaling and translation,
`Workplane(obj=...)`, explicit bounds tolerance, and other `BoundBox`
operations. Keep new captures, upstream grading, dependency bumps and
reward changes outside this replay. Rank the deferred forms from the
replay and record the candidates in the C3 backlog.

## Design deltas

- Add `Workplane.val(self) -> Solid` with a zero-argument subset
  declaration. Read the first object on the current stack, including a
  compound as one value under ADR-0016. Wrap its existing arris solid
  and seam records in the frozen `cq.Solid` used by ADR-0039. The
  wrapper uses the existing result and cut paths. Empty, point, wire,
  sketch, face and edge stacks raise `UnsupportedApi` at
  `Workplane.val`, even when a parent holds stock. CadQuery's
  empty-stack plane-origin fallback is outside this form.
- Add `Solid.BoundingBox(self) -> BoundBox` with a zero-argument subset
  declaration, also usable on `Solid.makeCylinder` values. Expose read-only
  `xmin`, `ymin`, `zmin`, `xmax`, `ymax`, `zmax`, `xlen`, `ylen`,
  `zlen` and `center: Vector` on `cq.BoundBox` in the library and worker.
  Lengths are max minus min and center is the midpoint. Direct construction
  and other public members raise `UnsupportedApi`. Use the pinned wheel's
  `Model.tight_bounds` in the program worker. Observe the oracle's
  `Shape.BoundingBox()` semantics with the controls in step 1, using
  ADR-0005's bounds tolerances for comparison. Record the contract in
  ADR-0041. Use the glossary's **Stack** and **Compound**.
- Keep ADR-0015 result precedence and ADR-0039's tight-bounds policy
  for factory cylinders. A selected `val()` result follows the same
  body delivery and measures as its source Workplane. Track its
  origin on the wrapper so a type check alone cannot set the
  `standalone_cylinder` flag. Keep the existing worker frame and the
  `cq` dependency on arris. CadQuery and OCP run in the oracle worker.
- Teach the census receiver transition `Workplane.val()` → `Solid`
  for chains and assigned names. Use that receiver for `BoundingBox`
  and unsupported follow-on calls. The committed BenchCAD census
  records 312 `val()` calls across 156 `twisted_drill` programs with
  other missing forms. Adding the two declarations to the committed
  censuses leaves both C2 reach stem sets equal.
- Replace `val` in the unsupported-name test in `tests/test_cq.py`.
  Move current-code assertions for the affected records from
  `tests/test_benchcad_translate_replay.py`,
  `tests/test_benchcad_box_centered_replay.py` and
  `tests/test_benchcad_workplane_clean_replay.py` in the lift commit.
  The earlier replay records, reports and ADR-0040 remain historical
  evidence. Update C3's next blocker in the roadmap after the replay.

## Steps

**[1]** routine, with mechanical checks and an established design.
**[2]** careful, with numeric, geometric or semantic checks within the design.
**[3]** unproven, with semantics or an algorithm to establish. Grades select
tiers in `.agents/tiers.md`.

- [x] Step 1 **[3]** Use `uv run --locked python tools/oracle_run.py`
  with the locked oracle. Check `val()` on a placed box, a compound and
  a non-solid stack, and `BoundingBox()` on a curved cut and the two
  matched Sol prefixes ending in bounds-driven `Workplane.translate()`.
  Compare the prefix geometry and bounds with the pinned wheel and
  inspect any discrepancy. Record the next call for all 16 predictions
  by arm, official ID and program hash. Save constructed controls, oracle
  rows and strict regression fixtures under `tests/fixtures/`, and index
  ADR-0041 with the measured scope and tolerances.
- [x] Step 2 **[3]** Land both operations, the bounds value, census receiver
  transition, and result and cut controls with public docstrings and
  examples. Lift the regression marks and migrate the historical live
  assertions to current outcome tests. Add sandboxed Hypothesis checks
  over positive box dimensions and world placement for bounds, center,
  equal body digests and measures through both result paths, and an
  equivalent cut using a Workplane or its `val()`. Update the dialect
  docs, provenance and Unreleased changelog in the same commit.
- [x] Step 3 **[2] [conductor-run]** Run the 11-arm replay in Acceptance.
  Compare all rows with the cleanup control and save the changed rows
  and per-arm digests in
  `tests/fixtures/benchcad-vision2code/workplane-val/replay.json`. Add an
  offline replay test for the changed programs and an artifact check for
  both replay roots. Record counts, remaining blockers and timings in
  `docs/reports/benchcad-vision2code-workplane-val.md`.
- [ ] Step 4 **[2] [CI] [conductor-run]** Run the Vision2Code matrix
  using the cleanup workflow at `3ba99b17` as a reference, plus
  `ci.yml` and `fidelity.yml`. If step 3 finds a row near the deadline,
  time it on each architecture first with `replay --record-id` against
  its full bundle, at four workers and the 60 s score deadline. Verify
  the replay, C1 and C2 evidence and record machine settings and links.

## Acceptance

- `uv run --locked pytest tests/test_cq_val.py tests/test_reach.py tests/test_c2_baseline.py`
  and `tools/gate.sh` pass. A `2 × 4 × 6` box centered at
  `(5, -3, 2)` gives bounds `(4, -5, -1)` to `(6, -1, 5)`,
  lengths `(2, 4, 6)`, volume 48 and one solid. A compound of two unit
  cubes at lower corners `(0, 0, 0)` and `(3, 0, 0)` gives bounds
  `(0, 0, 0)` to `(4, 1, 1)` and two solids. Check each control through
  `show_object`, `result` and `r`. Check malformed forms, non-solid
  stacks with stock in the chain, and the factory cylinder's result
  policy. Curved bounds and follow-on placement meet step 1's controls.
- Run the [11-arm replay](../../tools/benchcad/README.md#translation-replay)
  at four workers with a 60 s score deadline. Use the reviewed cleanup
  artifacts or regenerate the control at `3ba99b17`. Verify 720
  records, 310 upstream scores, and the control's 248 paired scores and
  230 useful pairs. Account for all 16 former `val` blockers. Check paired
  scoring on `lobed_knob_007888_s20260505` and
  `lobed_knob_008970_s20260505` in matched Sol against the step 1
  controls. Expect 250 paired scores, ten `Solid.scale` blockers
  and four `Solid.translate` blockers. Verify equality for the other
  704 Gym rows, zero Gym timeouts and matching digests across architectures.
- Reproduce C1's 300-program rescore digest and zero timeouts. Run C2's
  `tools/cq_corpus.py --replay-oracle-rows` and
  `tools/check_fidelity_replay.py` through the fidelity workflow. Require
  reach of 15,656/17,900 and 968/968, agreements of 12,791 and 893,
  zero unclassified rows, timeouts and in-subset `cq_bug` rows, and equal
  full fidelity digests across architectures at the same commit.
  [Cleanup controls](../reports/benchcad-vision2code-workplane-clean.md#cross-architecture-verification)

## Docs to update on completion

- ADR-0041 and index, `docs/ARCHITECTURE.md` §Dialects and §The re-scored
  table, `GLOSSARY.md` **Stack** and **Receiver**, `PROVENANCE.md`, and
  Unreleased in `CHANGELOG.md`.
- `docs/ROADMAP.md` C3, `AGENTS.md` current state, the replay report,
  `tools/benchcad/README.md`, and the follow-on candidates in `docs/BACKLOG.md`.

## Open questions

- Settled in step 1. Tight bounds agree on both frozen Sol prefixes.
  Both kernels give the same translation vectors, and the moved bodies
  agree within ADR-0005. The curved cut also agrees. A sandbox probe
  reaches ten `Solid.scale` blockers, four `Solid.translate` blockers
  and two completed programs.
  [ADR-0041](../adr/0041-cq-val-reads-the-current-solid-and-bounds-are-in-world-coordinates.md)
- Settled in step 3. Both new paired scores are useful.
  The slowest of the 251 Gym score calls was an unchanged matched Terra
  row at 11.23 s against the 60 s deadline. The slowest new score took
  7.08 s. Proceed with the full matrices.
  [Val replay report](../reports/benchcad-vision2code-workplane-val.md)
