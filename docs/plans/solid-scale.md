# Plan for `Solid.scale`

- Started 2026-12-02.
- Milestone C3 re-scored benchmarks. [Roadmap](../ROADMAP.md#c3--re-scored-benchmarks)
- Idea: `docs/ideas/solid-scale.md` (absorbed). Option A is accepted in `5cd081c`.
- The arris 0.13.0 pin supplies native uniform body scale and a verified
  same-pin baseline for C1, C2 and the 11-arm Vision2Code replay.
  [Pin report](../reports/arris-0.13.0.md) ·
  [Filed with arris](../../../arris/docs/ideas/arris-gym-uniform-body-scale.md)
- CI ref `plan/solid-scale`. Run the Vision2Code, C1 test/rescore and C2
  fidelity matrices together on x86-64 and aarch64. Use the same ref for
  timing probes and rerun affected matrices together after a fix.

## Goal

The `cq` subset runs the scale and placement forms in 14 frozen Vision2Code
programs. A scale maps `p` to `s × p` about the world origin on a reusable
solid or compound. Ten records first reach `Solid.scale`, and four first
reach `Solid.translate` and later scale. The replay measures the next outcome
on each record and the paired scores and useful pairs across all 720 records.
[Val replay](../reports/benchcad-vision2code-workplane-val.md)

## Non-goals

Kernel implementation, dependency bump, STEP-based scaling, nonuniform or
orientation-reversing scale, arbitrary scale centers, standalone rotation,
bare `Workplane()`, other constructor forms, new captures, upstream grading
and changes to the reward calculation.

## Design deltas

- Add `Solid.scale(self, factor: float, /) -> Solid` for one positive finite
  real factor and `Solid.translate(self, vec: tuple[float, float, float] | Vector, /)
  -> Solid` for one world-space displacement. The source remains usable.
  Use the wheel's native scale and rigid motion. Record factor boundary
  behavior and the wheel API in the next ADR, extending ADR-0037 and
  ADR-0041. Unsupported argument forms raise `UnsupportedApi`, and arris
  refusals retain their kind and message verbatim. Return the new body with
  its applicable seam records in world coordinates. Use that body for
  tight bounds, ADR-0015 result selection and ADR-0039 cut tools. Preserve
  the factory-cylinder measures policy for transformed factory values.
- Add `Vector.__neg__(self) -> Vector` for `-bounds.center`, returning a
  frozen vector with each component negated. Keep `Workplane.translate`
  tuple-only. The census keeps `Solid` through both transforms and accepts
  names, calls and expressions in the documented dynamic argument kinds.
  Exercise chained, assigned and imported aliases under ADR-0012.
- Add `Workplane.__init__(self, *, obj: Solid) -> None` for a
  solid-backed default XY plane at the world origin. Seed the stack and seam
  records from the supplied solid or compound, with a fresh drawing context.
  Keep the named-plane API form with optional `origin`. Declare these as
  distinct alternatives with shared static and runtime checks. Add the
  keyword-only `required_keywords: tuple[str, ...] = ()` field to
  `cq.CensusForm` so `obj` is required on the keyword-only alternative.
  Record this extension to ADR-0012 in the new ADR.
  Reject bare `Workplane()`, `obj=None`, and `obj` combined with plane or
  `origin`. Check actual `Solid` and `Vector` values at runtime.
- Migrate the live unsupported examples in `tests/test_cq_val.py`
  (`scale(1)`, vector translation and the 14 frozen blockers) as each form
  lands. Move the factory vector translation row in `tests/test_cq_solid.py`
  and the scale and tuple translation rows in `tests/test_reach.py` to
  admitted cases. Update the declaration property, shared-declaration test
  and `_subset.py` form-count example. Keep the recorded blocker assertions in
  `tests/test_benchcad_workplane_val_replay.py` with their historical data.
- Update Architecture §Dialects and §The re-scored table. The program and
  oracle worker boundaries follow ADR-0001 and ADR-0004. The comparison
  uses the frozen grades and reward version 1 under ADR-0021 and ADR-0034.

## Steps

**[1]** routine with mechanical checks. **[2]** careful within an established
design. **[3]** unproven semantics or algorithm. Grades select tiers in
`.agents/tiers.md`.

- [x] Step 1 **[3]** Compare the pinned native operation and the locked
  CadQuery 2.3.0 oracle via `uv run --locked python tools/oracle_run.py`
  on the controls in Acceptance. Check factors `1`, `0`, negative,
  nonfinite and unrepresentable, provenance, source reuse and moved seam
  placement. Join the 14 programs by arm, official ID and program hash
  from `tests/fixtures/workplane-val/vision2code.jsonl`. Probe their scale
  and placement stages in workers. Save oracle reports and controls in
  `tests/fixtures/solid-scale/`, shrink failures into strict regression
  fixtures, inspect discrepancies and index the ADR.
- [x] Step 2 **[2]** Land `Solid.scale` with its declaration, fixtures and
  public example. Lift scale regressions and migrate live val expectations.
  Use sandboxed Hypothesis programs to check scaled box measures, bounds
  and source reuse across placements and factors, including identity.
- [x] Step 3 **[2]** Land `Solid.translate` and vector negation with public
  examples. Migrate the live translation blockers and lift the
  scaled-and-translated seam regression. Use Hypothesis to check
  tuple/vector equivalence, centering with `-bb.center`, placement before
  and after scaling, and source reuse on the cut and result paths.
- [x] Step 4 **[2]** Land `Workplane(obj=solid)` and required keyword
  declarations with examples. Lift the wrap-and-translate regression.
  Test old declaration construction and static/runtime form agreement.
  Use Hypothesis to verify the default XY plane, compound preservation
  and translation of the wrapped stack.
- [x] Step 5 **[2] [conductor-run]** Run the 11-arm replay in Acceptance.
  Compare the pin-plan artifacts with the val replay and the lifted run.
  Record per-arm digests, changed rows and all remaining blockers in
  `tests/fixtures/benchcad-vision2code/solid-scale/replay.json`. Add offline
  checks for affected programs and both artifact roots. Record counts and
  stage timings in `docs/reports/benchcad-vision2code-solid-scale.md`.
- [ ] Step 6 **[2] [CI] [conductor-run]** Use the val workflow at `bdb8a5c4`
  as the Vision2Code reference, plus `ci.yml` and `fidelity.yml`. Time any
  row near a deadline on both architectures before the full matrix.
  Use `replay --record-id` with its full bundle and the intended worker
  count, reproducing four-way score contention for borderline scores.
  Record the verified digests, machine settings and artifact links.

## Acceptance

- `uv run --locked pytest tests/test_cq_solid_scale.py tests/test_cq_val.py
  tests/test_cq_solid.py tests/test_reach.py tests/test_c2_baseline.py` and
  `tools/gate.sh` pass. The placed `2 × 4 × 6` box centered at `(5,-3,2)`
  has area 352, volume 384 and tight bounds `(8,-10,-2)` to `(12,-2,10)`
  after scaling by 2. Its centroid is `(10,-6,4)`. Scaling the radius-2
  cylinder with radius-1 through bore and height 3 by ½ gives area `6π`
  and volume `9π/8`. A sealed cavity keeps both shells. Two disjoint unit
  cubes scale by 2 to volume 16 with two pieces. A centered scaled cylinder
  of radius 1 cuts through `8 × 8 × 4` stock to volume `256 − 4π`.
  Check result precedence, post-scale bounds, source reuse and copy
  semantics, and compare the oracle reports within ADR-0005.
- Run the [11-arm replay](../../tools/benchcad/README.md#translation-replay)
  at four workers and a 60 s score deadline. The arris 0.13.0 same-pin reference has
  720 records, 310 upstream scores, 250 paired scores and 232 useful pairs.
  Keep official IDs, program hashes, STEP targets and upstream grades
  identical. Attribute each changed row to the pin or to the admitted
  forms via the same-pin control. Report the next outcome, score and
  pairing for the 14 affected records. Require zero Gym timeouts and
  matching Gym and comparison digests across both architectures.
- Reproduce the pin report's 300-record C1 rescore and both C2 fidelity
  tables. Use `tools/cq_corpus.py --replay-oracle-rows` with the committed
  oracle reports and `tools/check_fidelity_replay.py` for C2.
  Keep the C2 reach stem sets at 15,656/17,900 and 968/968, with zero
  timeouts, unclassified rows and in-subset `cq_bug` rows.

## Docs to update on completion

- New ADR and index, `docs/ARCHITECTURE.md` §Dialects and §The re-scored
  table, and `PROVENANCE.md`. Update Unreleased in `CHANGELOG.md` in each
  lift commit, with the public metadata field under Breaking in step 4.
- C3 in `docs/ROADMAP.md`, current state in `AGENTS.md`, the replay report,
  `tools/benchcad/README.md` and the remaining blockers in `docs/BACKLOG.md`.

## Open questions

- **Settled in Step 1.** `Model.scale_body` plus `Solid.apply` copies the
  body, follows face tags and leaves the source usable, including factor
  one. The runtime form admits one positional `num`; the wheel owns its
  numeric-domain refusals, and float conversion overflow is `runtime`.
  [ADR-0042](../adr/0042-cq-solid-scale-copies-about-the-world-origin.md)
  records the controls and the independent arris provenance lookup
  regression. The isolated placement probe reaches `ok` on all 14
  predictions. Step 5 measures their scores through the live API.
- **Settled in Step 2.** The val replay tests compare the 14 blocker
  outcomes with the historical rows and artifact roots. The live val test
  asserts the next outcome for each prediction. Offline scoring still
  reproduces both paired val scores. Step 5 replays all 720 records.
- **Settled in Step 5.** The same-pin lift changes 14 rows. All 14 reach
  paired scoring and are useful pairs, bringing the totals to 264 and
  246. Forty-six upstream-scored records remain unpaired. The local
  replay has zero Gym timeouts. The smallest score wall margin in the
  14 local four-way probes is 55.680 s.
  [Scale replay report](../reports/benchcad-vision2code-solid-scale.md)
