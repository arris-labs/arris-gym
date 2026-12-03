# Plan for `Workplane.translate(list)`

- Started 2026-12-04.
- Milestone C3 re-scored benchmarks. [Roadmap](../ROADMAP.md#c3--re-scored-benchmarks)
- Idea `docs/ideas/workplane-translate-list.md` (absorbed).
  The human accepted option A in `045e25f`.
- CI ref `plan/workplane-translate-list`. Run the Vision2Code, C1
  gate and rescore, and C2 fidelity matrices together on x86-64 and
  aarch64. Use the same ref for any timing diagnostics and reruns.

## Goal

`Workplane.translate([dx, dy, dz])` moves the solid or compound on the
current stack by three numbers in world coordinates, using the existing
tuple behavior. The frozen Vision2Code replay measures the resulting
program statuses and scores under reward version 1.

## Non-goals

Translation of wires, selections or points, two-component displacements,
`cq.Vector`, keyword arguments, and additions to `Solid.translate` are
outside this lift. Replay uses the frozen predictions, STEP targets and
upstream grades.

## Design deltas

- Widen the callable type in the library and worker dialect to
  `Workplane.translate(self, vec: tuple[float, float, float] | list[int] | list[float], /) -> Workplane`.
  The list types admit typed integer and float lists. The runtime
  requires three numeric components and excludes booleans. Admit
  `Workplane.translate(list)` through the same subset declaration used
  by the worker and census. ADR-0012 leaves component count, element
  types and stack context to the runtime.
  [Subset declarations](../adr/0012-reach-is-decided-statically-from-the-subsets-declarations.md)
- Reuse `numbers_of` and the existing call to `arris.build.Solid.moved`.
  A child keeps the drawing plane, pending placement and parent link.
  Seams, the full-revolve meridian and unified edge selection follow
  the moved body. The source branch supplies its original solid and
  the compound moves as one body. Keep this in `cq` over the pinned
  wheel, with checker and measures through the body worker.
  [ADR-0037](../adr/0037-cq-translate-moves-the-current-solid-in-world-coordinates.md) ·
  [Pinned wheel API](../ARRIS_API.md#solid)
- Keep the tuple diagnostic for malformed tuples and use the same style
  for lists, such as `Workplane.translate(list with 2 numbers)`.
  A well-formed list without a current solid reports
  `Workplane.translate on a stack without a solid`. NaN and infinity
  reach the kernel and keep its typed refusal verbatim.
- Replace the live negative list example in `tests/test_cq_translate.py`
  in the lift commit. The `Solid.translate(list)` negatives in
  `tests/test_reach.py` and `tests/test_cq_solid_scale.py` cover a
  separate operation. The keyword-forms census fixture counts the list
  kind statically. Earlier Vision2Code reports and replay fixtures
  preserve their historical blocker rows.
- Append the accepted scope and measured controls to ADR-0037 and add
  a cross-reference where ADR-0042 records the earlier tuple-only
  decision. Record the observed two-number list behavior in CadQuery
  and the accepted three-number boundary. Use the existing glossary
  terms **API form** and **stack**. The execution change feeds the same
  scoring calculation under [ADR-0021](../adr/0021-an-arris-bump-moves-the-recorded-arris-version-not-the-rewards.md).

## Steps

**[1]** routine with an established design and mechanical checks.
**[2]** careful with numeric, geometric or semantic checks.
**[3]** unproven with semantics or an algorithm to establish.
Grades select tiers in `.agents/tiers.md`.

- [x] Step 1 **[2]** Verify the three-number list and the oracle's
  zero-Z behavior for a two-number list on the constructed YZ box
  using `uv run --locked python tools/oracle_run.py`.
  Land the declaration, shared runtime path and runnable docstring with
  that control and its recorded oracle row in `tests/fixtures/translate/`.
  Extend the existing Hypothesis property to check list and tuple body
  digest parity and closed-form measures. Cover a compound, malformed
  lists, nonfinite components and a pending rectangle. Use the inspect
  skill on the moved box. Append ADR-0037 and update the dialect docs,
  provenance and Unreleased changelog in this commit.
- [x] Step 2 **[2] [conductor-run]** Run the 11-arm offline sequence in
  Acceptance. Join to the rotation control by arm, official record ID
  and program hash. Commit per-arm digests, all changed rows and
  remaining first blockers in `tests/fixtures/benchcad-vision2code/workplane-translate-list/replay.json`.
  Add an offline verification test using `tests/benchcad_replay_cases.py` and
  record the replay and timing evidence in
  `docs/reports/benchcad-vision2code-workplane-translate-list.md`.
- [ ] Step 3 **[2] [CI] [conductor-run]** Verify the Vision2Code, C1 and
  C2 matrices on the plan ref using the rotation workflows as references.
  For any near-deadline row found in step 2, run the targeted timing
  probe against its full frozen bundle on both CI architectures at intended
  concurrency before the full matrix. Record machine settings, digests
  and artifact links in the replay report.
  [Rotation CI evidence](../reports/benchcad-vision2code-workplane-rotate.md#cross-architecture-verification)

## Acceptance

- `uv run --locked pytest tests/test_cq_translate.py tests/test_reach.py`
  and `tools/gate.sh` pass. For the YZ box moved by `[7, -5, 3]`,
  require volume 48, area 88, centroid `(8, -3, 6)` and bounds
  `(7, -5, 3)` to `(9, -1, 9)` under ADR-0005 with six faces and one
  solid. Equal list and tuple displacements give equal body digests.
  Check list form admission, runtime checks and the kernel's
  `OpDegenerateError` with `degenerate result: translation is not finite`.
- Run the [11-arm offline sequence](../../tools/benchcad/README.md#translation-replay)
  at four workers with the established 5 s program and target deadlines
  and 60 s scoring deadline. Of the 720 records, the rotation control
  has 12 first list blockers, all in matched Bonsai, and 310 upstream
  scores overall. The two solid cases `phone_stand_007788_s20260505`
  and `venturi_tube_006562_s20260505` reach useful paired scoring.
  Seven upstream-scored wire cases reach the unsupported stack
  context. Record the outcomes of the three upstream export errors
  and compare the other 708 Gym rows field for field. Require totals of
  276 paired scores, 258 useful pairs and zero Gym timeouts, with
  equal Gym and comparison digests across both architectures.
- Reproduce C1's 300 fidelity agreements and 300 `ok` scores. Run
  `tools/cq_corpus.py --replay-oracle-rows` on both C2 corpora at four
  workers with the established 240 s BenchCAD and 30 s CAD-Recode
  deadlines. Match the rotation control's reach stems and fidelity
  digests, with reach 15,656 of 17,900 and 968 of 968, agreement counts
  12,824 and 916, and zero timeouts, unclassified rows or in-subset
  `cq_bug` rows.
  [C1 and C2 control digests](../reports/benchcad-vision2code-workplane-rotate.md#cross-architecture-verification)

## Docs to update on completion

- ADR-0037 and its cross-reference in ADR-0042,
  `docs/ARCHITECTURE.md` §Dialects, `PROVENANCE.md`, the translation
  fixture README and the Unreleased changelog record the API widening.
- The replay report, `tools/benchcad/README.md`, `docs/ARCHITECTURE.md`
  §The re-scored table, the C3 roadmap and `AGENTS.md` record the
  verified replay and remaining blockers.

## Open questions

- *Settled in step 2.* Two upstream export errors reach the translation
  stack refusal and one reaches `Workplane.rotate(call, num)`. Local
  four-worker probes leave at least 4.807 s of program margin and
  58.676 s of score margin. Step 3 can run the full CI matrices directly.
  [Replay report](../reports/benchcad-vision2code-workplane-translate-list.md)
