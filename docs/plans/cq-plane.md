# Plan for explicit `cq.Plane` construction

- Started 2026-12-04.
- Milestone C3 re-scored benchmarks. [Roadmap](../ROADMAP.md#c3--re-scored-benchmarks)
- Idea: `docs/ideas/cq-plane.md` (absorbed). The human accepted option A in
  `66270c9`. The control and prediction probes are recorded in `3d6aeb7`.
- CI ref `plan/cq-plane`. Group Vision2Code, the C1 gate, fidelity and
  rescore, and both C2 fidelity matrices on x86-64 and aarch64. Use this
  ref for any targeted diagnostics and reruns.

## Goal

Programs can construct a frozen drawing plane from an explicit world
origin, x direction and normal, then start a fresh `cq.Workplane` on it.
The C3 replay measures paired scoring on the six original phone-stand
predictions that first stop at `cq.Plane`, across all 720 frozen records.

## Non-goals

Wider CadQuery constructors, omitted directions, positional `Plane`
arguments, vector and list inputs, `Plane.named` and plane manipulation
methods. The work uses the pinned wheel and frozen benchmark inputs.

## Design deltas

- Export the frozen `cq.Plane(*, origin: tuple[float, float, float],
  xDir: tuple[float, float, float], normal: tuple[float, float, float])`
  from the caller API and the worker's `cadquery` module. Add the
  positional-only `Workplane.__init__(self, inPlane: Plane, /) -> None` form.
  A plane may seed multiple independent Workplanes. Each starts at
  the supplied origin with empty stack, no parent and fresh drawing
  context. The existing sketch, extrusion and cut paths use its local axes.
- Use `arris.build.Workplane.of(origin, normal, x_axis=xDir)` with the
  validation and direction scaling established in step 1. Local +Z follows
  the normal, +X follows the supplied x direction within the admitted
  roundoff, and +Y follows Z × X. Require finite three-number tuples and
  nonzero, perpendicular directions. The roundoff boundary is measured
  by step 1. Preserve kernel refusals verbatim.
  [Pinned wheel API](../ARRIS_API.md#workplane)
- Share declarations between runtime and static reach under ADR-0012.
  Require all three tuple-valued keywords on `cq.Plane` and one dedicated
  `Plane` runtime kind on the positional `cq.Workplane` form. Keep this
  form separate from the string form with optional `origin` and the
  required `obj=Solid` form under ADR-0042. The declaration must exclude
  `cq.Workplane(plane, origin=…)` and `cq.Workplane(plane, obj=…)` at
  runtime. Static `name`, `expr` and `call` remain dynamic. Update
  `subset()` discovery and its form-count doctest in `cq/_subset.py`.
- In the lift commit, move the live missing-module-name check in
  `tests/fixtures/cq/unsupported-module-attribute/{program.py,expected.json}`
  from `cq.Plane.named("XZ")` to an absent symbol such as `cq.Sketch`.
  Add a separate check that `Plane.named` ends `unsupported_api`.
  Keep historical `cq.Plane` blockers in the frozen Vision2Code
  predictions, replay fixtures and reports as comparison evidence.
- Record the constructor contract in ADR-0044, building on ADR-0007
  and ADR-0012. Update Architecture §§Dialects and The census for the
  new placement and declarations. Extend the existing **Drawing plane**
  glossary entry with how `cq.Plane` supplies it. Keep placement in `cq`
  using only the pinned arris API. CadQuery observations come from the
  oracle worker. Reward version 1 scores the new execution results.

## Steps

**[1]** routine with an established design and mechanical checks.
**[2]** careful with numeric, geometric or semantic checks.
**[3]** unproven with semantics or an algorithm to establish.
Grades select tiers in `.agents/tiers.md`.

- [x] Step 1 **[3]** Run the controls with
  `uv run --locked python tools/oracle_run.py --out <oracle.jsonl> <programs>`
  against the locked CadQuery 2.3.0 oracle, and compare with native
  `Workplane.of` on arris 0.13.0. Test translated YZ and tilted placement,
  signed and both-direction extrusions, and all seven frozen axis pairs.
  Probe scaled directions, zero, parallel, skew on both sides of the
  proposed boundary, nonfinite components and extreme finite magnitudes.
  Record useful numeric ranges, diagnostics and the known-good prism
  as a strict xfail in `tests/fixtures/regression/cq-explicit-plane/`
  using the inspect skill.
- [ ] Step 2 **[2]** Implement both constructor forms, lift the xfail,
  and add the numeric, Hypothesis and reach checks in Acceptance.
  Migrate the live missing-module-name check. Land runnable docstrings,
  ADR-0044 and its index entry, the dialect and census docs, glossary,
  provenance for any CadQuery behavior read from source, and the
  Unreleased changelog with the lift.
- [ ] Step 3 **[2] [conductor-run]** Run the 11-arm offline sequence.
  Verify the pending rectangle control digests and compare by arm,
  official record ID and program hash. Measure changed rows with
  `tools/benchcad/timing.py <bundle> --record-id <id>` using full bundles.
  Commit deadline margins, digests, changed rows and first blockers in
  `tests/fixtures/benchcad-vision2code/cq-plane/replay.json`, with an
  offline verification test using `tests/benchcad_replay_cases.py` and the report
  `docs/reports/benchcad-vision2code-cq-plane.md`.
- [ ] Step 4 **[2] [CI] [conductor-run]** Reproduce the matrices in
  Acceptance. For any row step 3 finds near a deadline, run a targeted
  timing probe on both architectures at the intended concurrency before
  starting the full matrices. Verify the artifacts and record machine
  settings, digests and artifact links in the replay report.

## Acceptance

- Run `uv run --locked pytest tests/test_cq.py tests/test_cq_planes.py
  tests/test_cq_explicit_plane.py tests/test_reach.py tests/test_regression.py`
  and `tools/gate.sh`. With origin `(2, 3, 5)`, x direction `(0, 2, 0)`
  and normal `(3, 0, 4)`, a 4 × 6 rectangle centred at local `(2, -1)`
  and extruded by 5 has volume 120, area 148, centroid `(4.3, 5, 6.4)`,
  bounds `(0.4, 3, 2.6)` to `(8.2, 7, 10.2)` and six planar faces
  on one checker-valid solid. With `both=True`, require volume 240, area
  248 and centroid `(2.8, 5, 4.4)`. Require oracle agreement under ADR-0005.
  Generate perpendicular directions with positive direction scalings,
  shifted origins, local offsets and signed depths with Hypothesis.
  Check closed-form measures and independent branches built from one
  Plane through the sandbox. Cover direct and bound Plane arguments,
  naming of unsupported forms, and step 1's numeric boundary. Check
  that static reach admits the declared forms and rejects literal
  arguments of disallowed kinds and missing keywords.
- Run the [11-arm offline sequence](../../tools/benchcad/README.md#translation-replay)
  with four workers, 5 s program and target deadlines and a 60 s scoring
  deadline. Keep 720 records, 310 upstream scores and every frozen input hash.
  Require the six records to clear their original blocker and compare
  the other 714 Gym rows field for field with the pending rectangle
  control. Investigate and account for any additional changed rows.
  The probe projects 289 paired scores and 271 useful pairs. Attribute
  any shortfall to specific records and downstream outcomes, and fix
  any in-scope discrepancy. Report world-space IoU, field metrics and
  reward per changed record. Require zero Gym timeouts and matching
  Gym and comparison digests across local replay and both architectures.
  [Control](../reports/benchcad-vision2code-workplane-translate-pending-rectangles.md)
- Match the control's canonical C1 and C2 digests on both architectures.
  C1 has 300 fidelity agreements and 300 `ok` rescores with exact IoU 1.
  Run `tools/cq_corpus.py --replay-oracle-rows` on the pinned C2 reports
  with four workers and the existing 240 s BenchCAD and 30 s CAD-Recode
  deadlines. Match the reach stems, fidelity rows and arris reports.
  Require reach of 15,656/17,900 and 968/968, respectively, and zero C2
  timeouts, unclassified rows and in-subset `cq_bug` rows.

## Docs to update on completion

- ADR-0044 and its index, Architecture §§Dialects and The census,
  `GLOSSARY.md`, `PROVENANCE.md`, fixture README and `CHANGELOG.md` record
  the constructor and its validation in the lift commit.
- The replay report, `tools/benchcad/README.md`, Architecture §The
  re-scored table, C3 roadmap and `AGENTS.md` record verified results
  and the next blocker.

## Open questions

- **Settled** by the [prism and validation controls](../../tests/fixtures/regression/cq-explicit-plane/README.md).
  Divide each nonzero direction by its largest absolute component before
  evaluating the angle and calling `Workplane.of`. Admit
  `abs(cos(angle)) <= 2**-49` (eight times binary64 spacing at 1).
  Use `ValueError`
  (`runtime`) for nonfinite components, numbers outside the finite float
  range, zero directions and skew above the cutoff. Tuple lengths and
  member types outside the supported form raise `UnsupportedApi`.
  Preserve any refusal from arris verbatim. Record this in ADR-0044
  with the lift.
