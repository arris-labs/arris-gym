# Plan for `Workplane.translate` on pending rectangles

- Started 2026-12-04.
- Milestone C3 re-scored benchmarks. [Roadmap](../ROADMAP.md#c3--re-scored-benchmarks)
- Idea `docs/ideas/workplane-translate-pending-rectangles.md` (absorbed).
  The human accepted option A in `0721d02`.
- CI ref `plan/workplane-translate-pending-rectangles`. Group the 11-arm
  Vision2Code replay, C1 gate, fidelity and rescore, and C2 fidelity
  matrices on x86-64 and aarch64. Use the same ref for diagnostics and reruns.

## Goal

A positional three-number list or tuple translates the visible wire on
a stack holding one plain pending rectangle. Plain `extrude(distance)`
on the child uses the rectangle at its original drawing placement.
The frozen Vision2Code replay measures how many original predictions
reach paired scoring with that behavior.

## Non-goals

Other profile types, stacks with additional pending profiles, wire
consumers beyond plain extrusion, and new displacement API forms.
Replay uses the original predictions, STEP targets and upstream grades
and reward version 1. The solid and compound paths continue to use
ADR-0037's placement and metadata rules.

## Design deltas

- Expand the receiver context of
  `Workplane.translate(self, vec: tuple[float, float, float] | list[int] | list[float], /) -> Workplane`.
  Preserve its callable type, subset declarations, and malformed argument
  diagnostics. Plain `extrude(distance)` means one positional number.
  Guard explicit `both` and `taper` keywords on the translated rectangle
  before Python binds their defaults. Other receivers keep their existing
  extrusion forms. [ADR-0012](../adr/0012-reach-is-decided-statically-from-the-subsets-declarations.md)
- Keep the moved visible wire and its original pending wire distinct in
  the frozen child. The visible wire moves by the world displacement,
  including along the plane normal. The drawing plane, reference plane,
  caller link and pending placement follow ADR-0007 and ADR-0026.
  The source branch keeps its wire. Extrude through the existing sweep
  and stock combination paths, consume the pending wire on the result,
  and preserve the existing zero-distance diagnostic. Keep placement in
  `cq` using the pinned `arris.build` sketch and plane.
  [Pinned sketch API](../ARRIS_API.md#sketch)
- Check receivers and operands. A translated wire used for additional
  drawing, plane changes, another transform, cuts, loft or revolving
  must produce `unsupported_api` naming the unsupported context. Cover
  ancestor-stock fallbacks and prevent the moved profile from appearing
  as pending geometry through `_visible_wires` or `_carried`. A wire-only
  result still follows the existing no-solid result rule.
- The live negative in `tests/test_benchcad_translate_replay.py` maps
  historical list blockers to today's outcomes. Update it in the lift
  commit for the seven scored rectangles and the affected export-error
  rectangle, with their actual program statuses and diagnostics. Keep
  the circle and rotation checks. Historical replay fixtures, the
  list-replay test and reports retain their recorded outcomes.
  `tests/test_cq_translate.py` covers other unsupported stacks and
  forms. Narrow its solid-only test description. `Solid.translate(list)`
  negatives in `tests/test_reach.py` and `tests/test_cq_solid_scale.py`
  exercise a separate method.
- Amend ADR-0037 in the lift commit with the receiver contract and
  oracle controls. Use the glossary's **Stack** and **pending wire**
  distinction. Document the dialect change and the source of the
  CadQuery behavior. Execution changes feed the existing scoring
  calculation under ADR-0021.

## Steps

**[1]** routine with an established design and mechanical checks.
**[2]** careful with numeric, geometric or semantic checks.
**[3]** unproven with semantics or an algorithm to establish.
Grades select tiers in `.agents/tiers.md`.

- [x] Step 1 **[3]** Verify the two placements through the pinned
  oracle with `uv run --locked python tools/oracle_run.py`. Use the XZ
  control and untranslated prism. Check zero, NaN, both infinities and
  a finite displacement whose derived placement overflows. Set the
  rectangle-specific boundary from these probes. Commit the oracle
  evidence and a strict xfail in
  `tests/fixtures/regression/cq-translate-pending-rectangle/` for the
  expected prism, using the inspect skill.
- [x] Step 2 **[2]** Land the rectangle path, consumer guards and
  runnable docstrings. Lift the regression xfail and add the numeric
  controls and Hypothesis property in Acceptance. Update the live
  replay expectation and land the ADR, dialect docs, provenance and
  Unreleased changelog with the behavior.
- [ ] Step 3 **[2] [conductor-run]** Run the offline sequence in Acceptance.
  Join to the list replay by arm, official record ID and program hash.
  Commit digests, changed rows and remaining first blockers in
  `tests/fixtures/benchcad-vision2code/workplane-translate-pending-rectangles/replay.json`.
  Add an offline test using `tests/benchcad_replay_cases.py` and
  write `docs/reports/benchcad-vision2code-workplane-translate-pending-rectangles.md`.
  Measure deadline margins for affected rows against the full frozen bundle.
- [ ] Step 4 **[2] [CI] [conductor-run]** Reproduce the matrices in
  Acceptance using the list replay's workflows as references. If step 3
  finds a row near a deadline, run a targeted timing probe on both
  architectures at the intended concurrency before the full matrix.
  Record machine settings, digests and artifact links in the report.

## Acceptance

- `uv run --locked pytest tests/test_cq_translate.py tests/test_regression.py tests/test_reach.py tests/test_benchcad_translate_replay.py`
  and `tools/gate.sh` pass. On XZ, a `2 × 4` rectangle translated by
  `(7, -5, 3)` has visible centre `(7, -5, 3)`, pending centre `(0, 0, 0)`,
  and the source wire and drawing plane retain their placements.
  Extrusion by 3 gives volume 24, area 52, centroid `(0, -1.5, 0)`,
  bounds `(-1, -3, -2)` to `(1, 0, 2)`, six planar faces and one solid
  with no checker violations, under ADR-0005. The oracle STEP digest
  equals the untranslated control. The Hypothesis property covers
  named planes, shifted origins, signed extrusion distances and
  tangential and normal displacements. Compare closed-form measures
  and list/tuple body digests, and check branch-local consumption.
  Include guarded contexts and step 1's numeric boundary.
- Run the [11-arm offline sequence](../../tools/benchcad/README.md#translation-replay)
  with four workers, 5 s program and target deadlines and a 60 s scoring
  deadline. Keep 720 records, 310 upstream scores and every frozen input
  hash. Compare the 712 rows outside the seven scored rectangles and
  the export-error rectangle field for field against the list control.
  Require the seven to clear the original blocker. Check the projected
  totals of 283 paired and 265 useful pairs. Attribute any shortfall to
  named rows and measured downstream outcomes, and fix any in-scope
  discrepancy. Record both export-error outcomes, exact IoUs and field
  metrics. Require zero Gym timeouts and equal Gym and comparison
  digests across both architectures. [List replay control](../reports/benchcad-vision2code-workplane-translate-list.md)
- Reproduce C1's 300 fidelity agreements and 300 `ok` scores. Run
  `tools/cq_corpus.py --replay-oracle-rows` on both C2 corpora at four
  workers with the existing 240 s BenchCAD and 30 s CAD-Recode deadlines.
  Match the control's digests and reach stems, with reach 15,656 of
  17,900 and 968 of 968 and agreement counts 12,824 and 916. Require
  zero timeouts, unclassified rows and in-subset `cq_bug` rows.

## Docs to update on completion

- ADR-0037, `docs/ARCHITECTURE.md` §Dialects, `PROVENANCE.md`, the
  translation fixture README and `CHANGELOG.md` record the receiver change.
- The replay report, `tools/benchcad/README.md`, architecture §The re-scored
  table, C3 roadmap and `AGENTS.md` record the verified replay and next blocker.

## Settled in step 1

- Admit zero displacement. A nonfinite displacement or a translated
  sketch origin that overflows raises the native refusal from
  `Sketch.profile()` at translation, `OpDegenerateError` with
  `degenerate result: profile plane is not finite` (`arris_refusal`).
  The oracle places nonfinite coordinates on the visible wire in those
  cases. Its extrusion can still use the finite pending wire. The solid
  receiver keeps ADR-0037's boundary.
  [Oracle and pinned-wheel controls](../../tests/fixtures/regression/cq-translate-pending-rectangle/)
