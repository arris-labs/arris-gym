# Plan for `Workplane.clean`

- Started 2026-12-01.
- Milestone C3 re-scored benchmarks. [Roadmap](../ROADMAP.md#c3--re-scored-benchmarks)
- Idea: `docs/ideas/workplane-clean.md` (absorbed). The human accepted
  option A in `4d6fe9e`. Step 1 records the contract in ADR-0040.
- CI ref `plan/workplane-clean`. Run the Vision2Code, C2 fidelity and
  C1 test/rescore matrices on x86-64 and aarch64. Use the same ref for
  any timing run before the full matrices.

## Goal

The `cq` subset accepts `Workplane.clean()` on the current solid or
compound. It returns a child on the caller's plane and applies the
existing unified face and edge selection rules to the held solid while
retaining its arris body. The frozen Vision2Code replay measures what
happens to the 11 upstream-scored records first blocked by this call.

## Non-goals

Physical face or edge merging, STEP healing, other stack or receiver
types, `clean=False` on other operations, `val()`, `BoundingBox()` and
standalone transforms are outside the lift. The replay uses the frozen
predictions, STEP targets and upstream grades, arris 0.12.0 and reward v1.

## Design deltas

- Add `Workplane.clean(self) -> Workplane` to the public `arris_gym.cq`
  and worker `cadquery` Workplane. Use one zero-argument `census_form`
  under ADR-0012. Derive a child of the receiver with the same solid,
  drawing plane, pending context and seam records under ADR-0007 and
  ADR-0016. Read only the current stack. Empty, point, wire, sketch,
  face and edge stacks raise `UnsupportedApi` naming `Workplane.clean`,
  including when their parent holds stock. The decorator rejects arguments.
- Extend the existing per-solid rounded-draft marker into a marker for
  unified edge selection, shared by rounded drafts and explicit cleanup.
  `faces()` already applies ADR-0022. Route direct `edges()` and blends
  on the cleaned solid through `_edge_candidates` and
  `edges_of_unified_solid`. Keep the fragment refusals for selectors or
  blends that require a joined boundary edge. The marker follows the
  same solid through derivation and is rebound by `translate` when it
  moves that solid. A newly constructed body does not inherit the
  explicit cleanup. The caller's branch keeps its prior selector behavior.
- Keep the ordinary worker checker, body serialization, typed outcomes
  and reward v1 under ADR-0021. Raw face counts can differ from the
  oracle's even when the shape agrees under ADR-0005. The module
  boundary stays `cq` over `arris.build`, with CadQuery/OCP used in
  the oracle worker. ADR-0040 extends ADR-0022 with the explicit call
  and its selector scope. Use the existing glossary terms **Stack**
  and **Unified face**.
- Search of `tests/`, `src/` and `docs/` found the first blocker in
  C3's roadmap and the cylinder and box-centering reports. Update the
  roadmap and keep those historical reports as controls. The unsupported
  `Sketch.clean()` fixture and the `clean=False` fixtures for other
  operations exercise forms outside this lift. Both C2 censuses lack
  `Workplane.clean`.
  [Cylinder replay](../reports/benchcad-vision2code-cq-solid.md) ·
  [Pinned arris API](../ARRIS_API.md) ·
  [C2 censuses](../../tests/fixtures/c2/)

## Steps

**[1]** routine, with mechanical checks and an established design.
**[2]** careful, with numeric, geometric or semantic checks within the design.
**[3]** unproven, with semantics or an algorithm to establish. Grades select
tiers in `.agents/tiers.md`.

- [x] Step 1 **[3]** Establish the selector controls with
  `uv run --locked python tools/oracle_run.py` and the locked oracle.
  Check an already-cleaned cut and a split face with a boundary selection.
  Start from `tests/fixtures/cq/unsupported-edges-unified-face-boundary`
  for the fragment refusal, and include a selection away from that fragment.
  Use an oracle-only `clean=False` construction if needed to expose the split.
  Use `inspect` on the split reduction. Record edge counts or the measures
  of the resulting blend, the fragment case, and the 11 before/after
  prefix results in ADR-0040. Reference the pinned predictions and save
  constructed controls and oracle records under
  `tests/fixtures/workplane-clean/`. Index the ADR.
- [x] Step 2 **[2]** Land the declaration, child semantics, unified edge
  selection and docstring with `tests/test_cq_clean.py`. Check the
  oracle controls, compound, branch, translation, repeated cleanup,
  malformed forms, refusal on other stacks and census reach. Add a
  sandboxed Hypothesis property over positive box dimensions and
  placement checking `ok`, equal body digests and equal measures with
  and without repeated cleanup. Update the dialect docs, glossary,
  provenance and Unreleased changelog in the lift commit.
- [x] Step 3 **[2] [conductor-run]** Run the 11-arm replay in Acceptance.
  Join to the reviewed cylinder controls by arm, official ID and program
  hash. Record pair counts, outcome changes, deadlines and remaining
  blockers in `docs/reports/benchcad-vision2code-workplane-clean.md`.
  Save per-arm digests and changed rows under
  `tests/fixtures/benchcad-vision2code/workplane-clean/`. Add an offline
  verification test for the frozen inputs and changed programs that
  also checks the full diff and digests when given both replay roots.
- [x] Step 4 **[2] [CI] [conductor-run]** Run the Vision2Code, C1 and C2
  matrices on the plan ref using the cylinder CI configuration as a
  reference. Before the full matrices, time any near-deadline score
  from step 3 with `replay --record-id` against its full frozen bundle
  on each architecture at four workers and the 60 s score deadline. Verify
  both architectures against the local replay and the C1 and C2
  fixtures. Record machine settings, digests and CI artifact links.

## Acceptance

- `uv run --locked pytest tests/test_cq_clean.py tests/test_reach.py`
  and `tools/gate.sh` pass. The already-cleaned control uses a centered
  `4 × 4 × 4` box cut by a centered `1 × 1 × 6` box. Before and after
  cleanup require `ok`, volume 60, area 110, centroid at the origin,
  bounds from `(-2, -2, -2)` to `(2, 2, 2)` within the ADR-0005
  tolerance, one solid, genus 1 and equal Gym body digests. Two
  disjoint unit cubes give volume 2, area 12 and two solids, with equal
  body digests. The split-face control agrees with the selector
  observation measured in step 1. The fragment case keeps its
  `unsupported_api` outcome at the selector or blend that needs a join.
- Run the documented `vision2code.py replay` sequence over the frozen
  pilot, matched, expansion and Qwen probe bundles at four workers and
  a 60 s score deadline. Verify the control's 720 records, 242 paired
  scores and 225 useful pairs using the reviewed cylinder artifacts or
  a fresh replay at `16d3102`. For the 11 first blockers, expect six
  Gym programs to end `ok` and five to reach `Workplane.val`.
  Verify equal Gym rows for the other 709 and zero Gym timeouts.
  Report actual paired and useful counts under reward v1 and match
  Gym and comparison digests across architectures.
  [Replay commands](../../tools/benchcad/README.md#translation-replay) ·
  [Cylinder controls](../../tests/fixtures/benchcad-vision2code/cq-solid/ci.md#full-matrices)
- Reproduce C1's 300-program rescore digest and zero timeouts. Run
  `tools/cq_corpus.py --replay-oracle-rows` through the C2 workflow
  and validate with `tools/check_fidelity_replay.py`. Require C2 reach
  of 15,656/17,900 and 968/968, agreements of 12,791 and 893, zero
  unclassified rows, timeouts and in-subset `cq_bug` rows, and equal
  full fidelity digests across architectures at the same commit.
  [ADR-0030](../adr/0030-c2-fidelity-replays-committed-oracle-reports.md)

## Docs to update on completion

- `docs/ARCHITECTURE.md` §Dialects and §The re-scored table,
  `GLOSSARY.md` **Stack**, `PROVENANCE.md`, `CHANGELOG.md` Unreleased,
  ADR-0040 and its index, and the `cq` fixture README.
- `docs/ROADMAP.md` C3, `AGENTS.md` current state, the Workplane clean
  replay report and the replay instructions in `tools/benchcad/README.md`.

## Open questions

- **Settled in step 1.** A cylinder cap cut at `Y = 1` keeps a split
  cylindrical face in arris. `edges("|X").chamfer(0.25)` checks the
  two straight boundary edges against the oracle, and `edges(">X")`
  exercises the fragment refusal.
  [ADR-0040](../adr/0040-cq-workplane-clean-unifies-selection-on-the-current-solid.md)
- **Settled in step 3.** All six terminal programs reach paired scoring
  and five give useful pairs. The slowest of the 249 Gym score calls was
  matched Terra's `lobed_knob_006797_s20260505` at 11.19 s. The slowest
  changed score took 6.81 s. Both are well within the 60 s deadline, so
  step 4 needs no pre-matrix timing probe.
  [Cleanup replay report](../reports/benchcad-vision2code-workplane-clean.md#deadlines)

- **Settled during step 4 preparation.** The polygon property found a
  native fuse refusal on a slab. The property checks the same native
  operation when the subset reports an arris refusal and checks the volume
  of the standalone extrusion in that case. The strict regression
  requires the fused result. The shell property checks geometry and
  branch behavior with the ordinary program deadline. Its Hypothesis
  deadline is disabled because the detached checkout's Python 3.12.13
  took about 0.96 s per uncached worker call on this host.
  [Polygon regression](../../tests/fixtures/regression/cq-polygon-on-slab-fuse/)

- **Verified in step 4.** Both architectures reproduce the local cleanup
  replay, the C1 rescore and the C2 fidelity tables.
  [CI runs and artifacts](../reports/benchcad-vision2code-workplane-clean.md#cross-architecture-verification)
