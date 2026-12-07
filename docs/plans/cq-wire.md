# Plan for standalone polygon wires and placed boxes

- Started: 2026-12-07
- Milestone: C3, [re-scored benchmarks](../ROADMAP.md#c3--re-scored-benchmarks).
- Idea: `docs/ideas/cq-wire.md` (absorbed). Option A accepted in `1fc6198`.
- CI ref: `plan/cq-wire`. Use the same ref for diagnostics and reruns.
  Group the gate, C1 fidelity and rescore, both C2 corpora and all 11
  Vision2Code arms on x86-64 and aarch64.

## Goal

Run Matched Astra's original `phone_stand_000985_s20260505` through its
polygonal prism, three placed box cuts and cleanup to a paired score.
Matched Luna's `phone_stand_007788_s20260505` should build its first
panel and reach `unsupported_api` at `Solid.rotate`. Measure both changes
against the [positional Vector control](../reports/benchcad-vision2code-workplane-translate-vector.md).

## Non-goals

Standalone rotation, general wire construction, helixes, open or curved
paths, planes tilted from XZ, inner wires, oblique extrusion, taper,
standalone lofts, new Workplane stack contexts and arbitrary box axes.
Use arris 0.13.0, reward version 1 and the frozen model and upstream grades.

## Design deltas

- Export frozen `Wire` from `arris_gym.cq` and the worker's `cadquery` module.
  Its class factory `Wire.makePolygon(listOfVertices: list[Vector], /) -> Wire`
  accepts a simple polygon with at least three distinct corners, one world Y
  coordinate and an explicit repeat of the first vertex. Snapshot the ordered
  coordinates so changing the input list cannot alter the wire. Direct
  construction, mutation, unsupported methods and other forms have named
  `unsupported_api` outcomes. A wire returned as the program result gets the
  existing non-solid `runtime` outcome (ADR-0007, ADR-0015). A **standalone
  wire** has its agreed glossary meaning and creates no pending wire.
- Add class factories `Solid.extrudeLinear(outerWire: Wire, innerWires: list[Wire], vecNormal: Vector, /) -> Solid`
  and `Solid.makeBox(length: float, width: float, height: float, pnt: Vector, /) -> Solid`.
  Require an empty inner list and displacement (0, dy, 0) with finite nonzero dy.
  In an XZ frame at the wire's Y, project to (x, z) and use signed distance
  −dy along the −Y normal. Reversing winding preserves the occupied region.
  Use the wheel's placed sketch, `Loop.polygon` and extrusion. A box starts
  at its world corner and extends by its dimensions on the default axes.
  Check dimension limits against the oracle before using the wheel's
  min/max box. Both factories return ordinary standalone solids usable in
  the existing cuts, cleanup, bounds queries and result path (ADR-0038–0042,
  ADR-0045–0046). Preserve native refusal details when the kernel is called.
- In Architecture §§The census and Dialects, add the three shared
  `census_form` declarations and factory result receivers `Wire` and
  `Solid` (ADR-0003, ADR-0012). Check actual wire and vector types.
  Test imported aliases, assigned results and chained calls. Preserve the
  historical C1 subset and the census's existing starred-argument rule
  for Luna's `Vector(*p)`. Geometry stays in `cq` over arris. CadQuery/OCP
  run only in the locked oracle worker. Record the new contract in ADR-0047.
- **Unsupported examples.** In step 2 update the `cq.Wire` message in
  `tests/fixtures/fidelity/README.md` for `class-cq-bug-oracle-invalid/program.py`
  and assert the new `Wire.makeHelix` message. Its planted outcome stays
  `unsupported_api` / oracle `invalid` / `cq_bug`. The two Matched
  predictions are frozen inputs. The earlier Vision2Code replay JSON files,
  reports and `test_benchcad_workplane_translate_vector_replay.py` describe
  their controls. The compact Qwen calls to `cq.Worker.makeBox` use a
  different receiver. Update the live subset-count doctest as forms land.

## Steps

**[1]** routine, with mechanical checks. **[2]** careful, with numeric,
geometric or semantic checks. **[3]** unproven, with semantics or an
algorithm to establish. Grades select the tiers in `.agents/tiers.md`.

- [x] Step 1 **[3]** Establish the boundaries with the locked
  `tools/oracle_run.py` and Gym program workers. Probe closure and winding,
  duplicate/collinear vertices, self-crossing and nonfinite inputs,
  zero and signed box dimensions, and both normal directions. Reproduce
  the two original blockers with `vision2code.py prepare-matched --include-api-arms`
  and `replay --record-id`. Record hashes, licences, oracle measures,
  closed forms and the edited Workplane controls under `tests/fixtures/cq-wire/`.
  Write ADR-0047 with the measured invalid-input outcomes and validation stage.
- [x] Step 2 **[2]** Land `Wire`, its factory, both exports, declarations,
  census receiver and live helix migration. Add a runnable docstring and
  program-worker fixtures for closure, list mutation, wire reuse, a bare wire
  result and wrong forms. Generate translated/reversed vertex lists with
  Hypothesis, check snapshot and admission behavior, and test unsupported
  helix lookup with both direct and imported names.
- [ ] Step 3 **[2]** Land `extrudeLinear`, its declaration, Solid receiver,
  docstring and checked prism fixtures. Generate dimensions, nonzero signed dy,
  translated planes and both windings with Hypothesis. Verify world bounds,
  centroid, volume and reuse of the same wire, including a concave outline.
  Exercise holes, taper, wrong types and oblique directions. Replay the two
  originals through the prism to `Solid.makeBox` and `Solid.rotate` respectively.
- [ ] Step 4 **[2]** Land the four-argument box factory, declaration,
  Solid receiver, docstring and corner-placement fixtures. Generate corners
  and positive dimensions with Hypothesis and check closed-form measures.
  Exercise invalid dimensions from step 1, missing corners and explicit axes.
  Score the original Astra against its hash-verified target after its cuts and
  cleanup. Steps 2–4 each document the new public API and its Unreleased bullet.
- [ ] Step 5 **[2] [conductor-run]** Run the [11-arm offline sequence](../../tools/benchcad/README.md#translation-replay).
  Save frozen input hashes, both changed rows, all arm digests, remaining
  blockers and counts in `tests/fixtures/benchcad-vision2code/cq-wire/replay.json`
  with an offline test. Record quantities and timings in
  `docs/reports/benchcad-vision2code-cq-wire.md`. Use `tools/benchcad/timing.py`
  on the Matched Astra bundle with its record ID and prepare the CI jobs.
- [ ] Step 6 **[2] [CI] [conductor-run]** Verify the gate and replay matrices
  in Acceptance. If Astra approaches a deadline locally, time it with four
  workers on each target architecture before the full matrix. Record run
  links, margins and artifact digests in the report.

## Acceptance

- Run `uv run --locked --offline pytest tests/test_cq_wire.py tests/test_reach.py tests/test_census_program.py`
  and `tools/gate.sh`. A 3-by-4 XZ rectangle at Y=5 extruded by dy=−2 has
  volume 24, area 52, centroid Y=4 and bounds Y=[3,5] for either winding.
  A 2-by-3-by-4 box at (−3,5,7) has volume 24, area 52, centroid
  (−2,6.5,9) and opposite corner (−1,8,11). Compare with ADR-0005.
- Astra should yield one solid, 25 faces and volume 0.06839770486842106.
  The edited probe gave exact IoU 0, normalized voxel IoU 0.037256 and reward
  0.191538. Compare the original with the oracle and explain any score delta.
  Luna should stop at `Solid.rotate`. Reconcile the other 718 Gym rows field
  for field. Expect 296 pairs and 276 useful pairs from 310 upstream scores
  across 720 records, zero Gym timeouts and all 11 Gym and comparison digest
  pairs equal on both architectures (four workers, 5 s program/target, 60 s scoring).
- Reproduce C1's 300 agreements and 300 exact-IoU-1 rescores. Use
  `tools/cq_corpus.py --replay-oracle-rows` for C2 at the established 240 s
  BenchCAD and 30 s CAD-Recode deadlines. Match the [control digests](../reports/benchcad-vision2code-workplane-translate-vector.md#cross-architecture-verification),
  reach of 15,656/17,900 and 968/968, and 12,824 and 916 agreements. Require
  zero unclassified rows, timeouts and in-subset `cq_bug` rows. The 405
  BenchCAD `Wire.makeHelix` calls remain outside the subset.

## Docs to update on completion

Reconcile Architecture §§The census, Dialects and The re-scored table,
ADR-0047 and its index, `GLOSSARY.md` (Standalone wire, Receiver),
`PROVENANCE.md`, the fidelity fixture README and the Unreleased changelog.
Record replay commands, verified totals and the next blocker in the BenchCAD
tools README, C3 roadmap and `AGENTS.md` current state.

## Open questions

*Settled in step 1.* Invalid polygon data ends `runtime` at
`Wire.makePolygon`. A zero or nonfinite displacement ends `runtime` at
extrusion. Box dimensions must be strictly greater than `1e-7`. The
pinned wheel's checker rejects the first oracle-valid box above that
limit, recorded as a strict native regression without changing the
admitted dimensions. [ADR-0047](../adr/0047-cq-standalone-polygon-wires-are-closed-in-xz.md)
