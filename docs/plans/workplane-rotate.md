# Plan for `Workplane.rotate`

- Started 2026-12-03.
- Milestone C3 re-scored benchmarks. [Roadmap](../ROADMAP.md#c3--re-scored-benchmarks)
- Idea `docs/ideas/workplane-rotate.md` (absorbed). The human accepted
  option A in `7552c99`.
- CI ref `plan/workplane-rotate`. Run the Vision2Code, C1 test and rescore,
  and C2 fidelity matrices on x86-64 and aarch64. Use the same ref for
  any timing diagnostics and reruns.

## Goal

`cq.Workplane.rotate(start, end, angle, /)` turns the current solid or
compound about the directed world-space line through the two points.
The result is a child workplane with the rotated B-Rep and its applicable
selector records. The frozen Vision2Code replay measures the outcome of
the ten records first blocked by this form.

## Non-goals

Additional endpoint kinds, keyword arguments, standalone solid rotation,
and rotation of selected faces, edges, points or profiles are outside this
lift. The replay uses the frozen captures, targets and upstream grades
with arris 0.13.0 and reward version 1.

## Design deltas

- Add `Workplane.rotate(self, axisStartPoint: tuple[float, float, float],
  axisEndPoint: tuple[float, float, float], angleDegrees: float, /) -> Workplane`
  to the library and worker `cq` dialect. The one subset declaration
  admits two positional triples of numbers and a positional `num`. Apply
  ADR-0012 to dynamic arguments. Unsupported arguments or a stack without
  its own solid raise `UnsupportedApi` naming the form or context.
- Convert signed degrees to radians at the adapter. Use native
  `Solid.moved` with direction `end − start`. With a rotation `R` about
  that direction through the origin, the translation is
  `start − R(start)`. The source and its child can supply operands in
  the same operation. Keep the drawing plane and pending placement under
  ADR-0007 and ADR-0037. A compound moves as one body under ADR-0016.
  Probe coincident endpoints, zero angle and nonfinite numbers to
  establish the validation order and preserve any kernel refusal verbatim.
  [Pinned wheel API](../ARRIS_API.md#solid)
- Transform each known cylindrical seam point with the body and its
  axis and side with the rotation. Rebind the unified edge selection
  marker when it names the source solid. For a verified full-revolve
  meridian, retain exact ranking where the rotated axis and side support
  the existing rule. Use the conservative selector interval where that
  rule cannot establish the key. Step 1 establishes the boundary for
  axis-aligned and oblique results, including roundoff from a quarter
  turn. Keep the rules in `cq` over arris and the checked body path
  through the worker. [Selector rules](../adr/0020-a-cq-edge-selection-ranks-edges-by-their-centre-of-mass-and-a-blend-passes-over-seams-in-one-call.md) ·
  [Cleanup](../adr/0040-cq-workplane-clean-unifies-selection-on-the-current-solid.md)
- ADR-0043 records the world axis, stack and selector semantics. The
  glossary's **Stack** entry gains the operation. The source and fixture
  search found no live unsupported fixture for the proposed positional
  form. The census keyword-form fixture keeps its keyword syntax and
  still exercises static counting. The scale replay and earlier blocker
  reports are historical controls. The roadmap advances after replay.
  [Keyword fixture](../../tests/fixtures/census/keyword-forms/program.py) ·
  [Scale control](../reports/benchcad-vision2code-solid-scale.md)

## Steps

**[1]** routine with an established design and mechanical checks.
**[2]** careful with numeric, geometric or semantic checks.
**[3]** unproven with semantics or an algorithm to establish.
Grades select tiers in `.agents/tiers.md`.

- [x] Step 1 **[3]** Run constructed controls in the sandbox using native
  rotation and in the locked oracle via `uv run --locked python tools/oracle_run.py`.
  Check axis direction, offset and oblique axes, source reuse, and
  numeric boundaries. Use a rotated cylinder and a verified revolve
  to check edge ranking and a cleaned solid to check unified boundaries.
  Use the inspect skill on the reduced curved control. Commit the
  constructed controls and oracle records under
  `tests/fixtures/workplane-rotate/`, ADR-0043 and its index entry.
- [x] Step 2 **[3]** Land the subset declaration, native motion, child
  semantics, selector records and runnable docstring. Add
  `tests/test_cq_rotate.py` with the constructed and oracle checks, a
  compound and boolean, the argument and stack refusals, census checks,
  and a sandboxed Hypothesis property over placed boxes and signed
  quarter-turns about offset world axes. Check measures against closed
  forms and body digests across repeat executions. Update the dialect
  docs, glossary, provenance and Unreleased changelog in this commit.
- [x] Step 3 **[2] [conductor-run]** Run `vision2code.py replay` across the
  eleven frozen arms using the sequence in Acceptance. Join to the
  scale control by arm, official record ID and program hash. Commit
  per-arm digests and changed rows under
  `tests/fixtures/benchcad-vision2code/workplane-rotate/` and the report
  `docs/reports/benchcad-vision2code-workplane-rotate.md`. Add an offline
  verification test that checks all rows when given both replay roots.
  Measure next outcomes, pair counts and any cases close to the deadline.
- [x] Step 4 **[2] [CI] [conductor-run]** Verify the three replay matrices on
  the plan ref using the scale replay CI evidence and the combined val
  Vision2Code workflow as references. Before full runs, use
  `replay --record-id` against the full frozen bundle for any near-deadline
  case on both architectures at intended concurrency. Record machine
  settings, full digests and CI artifact links in the replay report.
  [Scale CI evidence](../reports/benchcad-vision2code-solid-scale.md#cross-architecture-verification)

## Acceptance

- `uv run --locked pytest tests/test_cq_rotate.py tests/test_cq_edges.py tests/test_cq_clean.py tests/test_reach.py`
  and `tools/gate.sh` pass. A `2 × 4 × 6` box centered at
  `(3, 5, 7)` has volume 48 and area 88. Turns of +90° about world +Z,
  −90° about the Z-parallel line through `(1, 2, 0)`, and +120° about
  direction `(1, 1, 1)` through the origin preserve those measures and
  give centroids `(-5, 3, 7)`, `(4, 0, 7)` and `(7, 3, 5)`. Require
  bounds and oracle agreement under ADR-0005, source reuse and the
  selector and status outcomes established in step 1.
- Run the documented [11-arm offline sequence](../../tools/benchcad/README.md#translation-replay)
  at four workers with a 60 s score deadline. The scale control has 720
  records, 264 paired scores and 246 useful pairs. Account for all ten
  former rotation blockers and compare the other 710 Gym rows for
  equality. Require zero Gym timeouts and equal Gym and comparison
  digests across architectures. Report the measured paired and useful
  counts with reward version 1. [Scale replay](../reports/benchcad-vision2code-solid-scale.md)
- Reproduce C1's 300 fidelity agreements and 300 `ok` scores. Run
  `tools/cq_corpus.py --replay-oracle-rows` on both C2 corpora at four
  workers with the established 240 s BenchCAD and 30 s CAD-Recode program
  deadlines. Require the same reach stems, 15,656 of 17,900 and 968 of 968,
  equal fidelity digests across architectures, zero timeouts, unclassified
  rows and in-subset `cq_bug` rows. Compare agreements with the scale
  control's 12,824 and 916 and account for any changed
  `twisted_drill` rows. [ADR-0030](../adr/0030-c2-fidelity-replays-committed-oracle-reports.md) ·
  [Same-pin fidelity](../reports/arris-0.13.0.md)

## Docs to update on completion

- ADR-0043 and its index, `docs/ARCHITECTURE.md` §Dialects and §The
  re-scored table, `GLOSSARY.md` **Stack**, `PROVENANCE.md`, and the
  Unreleased changelog.
- The rotation replay report and `tools/benchcad/README.md`, C3 in
  `docs/ROADMAP.md`, and the current state in `AGENTS.md`.

## Open questions

- **Settled in step 1.** A verified meridian keeps the exact projection
  when its rotated axis aligns with a world axis within the model's
  angular tolerance. The side can be oblique in the radial plane.
  An oblique axis uses the interval. Use the same angular tolerance
  for perpendicular placement on rotated cylindrical seam records.
  Preserve the native direction-before-angle checks with neutral
  translation for invalid directions or nonfinite angles. Rescale
  finite direction arithmetic that would overflow. ADR-0043 records
  the controlled differences and the verbatim refusals.
- ⚠ OPEN: The native cap bounds for a cylinder rotated about its own
  axis by 45° are too wide. The strict
  [native regression](../../tests/fixtures/regression/arris-rotated-cylinder-cap-bounds/)
  keeps the closed-form bounds until arris corrects them.
- **Settled in step 3.** All ten former rotation blockers become paired
  and useful. The local four-worker probes give minimum margins of 4.819 s
  for program execution, 4.900 s for target loading and 58.485 s for
  scoring, rounded to milliseconds. The full matrices can run directly.
  [Rotation replay](../reports/benchcad-vision2code-workplane-rotate.md)
