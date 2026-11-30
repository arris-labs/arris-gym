# Plan for `Workplane.box` centering

- Started 2026-11-30.
- Milestone C3 re-scored benchmarks. [Roadmap](../ROADMAP.md#c3--re-scored-benchmarks)
- **Idea:** `docs/ideas/workplane-box-centered.md` (absorbed). The human
  accepted option A in `0a5fb75`, recorded in
  [ADR-0038](../adr/0038-cq-box-centering-uses-the-local-workplane-axes.md).
- CI ref `plan/workplane-box-centered`. Run the Vision2Code and C2 replay
  matrices together on x86-64 and aarch64. Use the same ref for timing reruns.

## Goal

The `cq` subset accepts `Workplane.box` with a keyword-only boolean or
three-boolean tuple for `centered`. The flags place the box along local x,
y and the normal in the existing stack contexts, with default fusion into
ancestor stock. The frozen Vision2Code replay measures how many of the 32
upstream-scored arm records blocked by tuple centering reach paired scoring.

## Non-goals

Positional centering, `combine`, `clean`, new stack contexts, and changes to
other primitives are outside this lift. Use the frozen predictions, STEP
targets, and upstream grades with arris 0.12.0 and reward version 1.

## Design deltas

- Extend the public API to `Workplane.box(self, length: float, width: float,
  height: float, *, centered: bool | tuple[bool, bool, bool] = True) -> Workplane`.
  Its `census_form` accepts optional `centered` of kind `bool` or `tuple`.
  ADR-0012 matches the outer kind statically. The method checks tuple length
  and boolean members and raises `UnsupportedApi` naming `Workplane.box` and
  the malformed argument. The decorator handles lists, numeric scalars,
  positional flags, and other keywords. Keep existing dimension validation
  and typed arris refusals. A runnable docstring example shows mixed flags.
  [Dialect contract](../ARCHITECTURE.md#dialects)
- Broadcast a scalar to all three axes. From the plane origin, including after
  `center`, or a lone `moveTo` point, each true flag gives `[-d/2, d/2]` and
  each false flag gives `[0, d]`. Reuse `arris.build.Workplane.rect` with a
  half-side shift for each false in-plane flag, offset the profile by `-h/2`
  for a true normal flag or zero for false, and extrude by `h`. Keep the
  original construction for all-true flags, including omission, and pass the
  solid through `_combined` for ancestor fusion. Preserve stack refusals and
  update **Stack** with the implemented contract. The module boundary stays
  `cq` over `arris.build`, with CadQuery in the oracle worker.
  [Pinned API](../ARRIS_API.md#workplane) · [Stack](../../GLOSSARY.md#corpora-and-fidelity)
- ADR-0038 records the pinned oracle controls and supersedes ADR-0007's
  boolean refusal example by reference. C2 deferred `centered=False` and
  its two censuses contain only the plain three-number form. C3 evidence is
  32 first blockers across 22 official `phone_stand` IDs, with 88 literal
  tuple calls and five explicit `centered=True` calls in those programs.
  [ADR-0007](../adr/0007-a-cq-workplane-is-a-frozen-stack-over-arris-build.md) ·
  [C2 censuses](../../tests/fixtures/c2/) · [Translation replay](../reports/benchcad-vision2code-translate.md)
- Move the boolean refusal examples in the lift commit. Use `combine=False`
  in the exact-message case and `BAD_CALLS` in `tests/test_cq.py`, the
  `tests/fixtures/cq/unsupported-box-keyword` program and expectation, the
  `tests/fixtures/reach/out-form` program, and the `_forms.py` module docstring.
  Link the C2 roadmap deferral to the new ADR and keep its historical scope.
  The `centered=False` programs under `tests/fixtures/fidelity/` are oracle
  inputs. Frozen Vision2Code programs and translation evidence stay pinned.

## Steps

**[1]** routine, with mechanical checks and an established design.
**[2]** careful, with numeric, geometric or semantic checks within the design.
**[3]** unproven, with semantics or an algorithm to establish. Grades select
tiers in `.agents/tiers.md`.

- [x] Step 1 **[3]** Establish the remaining local-frame controls using
  `uv run --locked python tools/oracle_run.py` with CadQuery 2.3.0 and
  sandboxed `arris.build` equivalents. Check the shifted `XZ` reduction,
  an oblique `transformed` plane followed by `center`, and overlapping
  ancestor stock. Use `inspect` on the mixed-flag reduction. Save the
  closed forms, pinned oracle evidence, and before-lift omitted-form body
  digests for the named-plane and fused controls in ADR-0038. Index the ADR.
- [x] Step 2 **[2]** Land the keyword, local placement, docstring and fixture
  moves. Extend `tests/test_cq_box.py` with the oracle controls and a
  sandboxed Hypothesis property over positive unequal dimensions, flags,
  named planes, origins, offsets and reference points. Check scalar/tuple
  equivalence, malformed forms, static reach and existing stack refusals.
  Update the dialect docs, glossary, provenance and Unreleased changelog.
- [x] Step 3 **[2] [conductor-run]** Run the bundle preparation and replay in
  Acceptance. Use the saved translation CI outputs, or reproduce them at
  `0a5fb75` and verify the translation digests. Join each arm by official ID
  and program hash. Record scores, pair changes, Gym timeouts and remaining
  first blockers in `docs/reports/benchcad-vision2code-box-centered.md`.
  Commit compact per-arm digests and changed rows under
  `tests/fixtures/benchcad-vision2code/box-centered/`. Use
  `tests/test_benchcad_box_centered_replay.py` to verify frozen input identity,
  counts and statuses offline and against replay artifacts when supplied.
  Identify any scores close to the deadline for step 4.
- [x] Step 4 **[2] [CI] [conductor-run]** Adapt both replay matrices from
  `c80f48cc` on the plan ref for this lift, including C2 artifact upload for
  the comparison across package versions.
  For any near-deadline Vision2Code row, select it with `replay --record-id`
  and time the relevant slice on each architecture at four workers before the full
  matrices. Verify both architectures against step 3 and the C2 fixtures.
  Save machine records, comparison and Gym JSON, and fidelity artifacts.
  Record matching digests and CI links in the report and fixture directory.
  [CI evidence](../../tests/fixtures/benchcad-vision2code/box-centered/ci.md)

## Acceptance

- `uv run --locked pytest tests/test_cq_box.py tests/test_cq.py
  tests/test_reach.py` and `tools/gate.sh` pass. On `XZ` with origin
  `(10, 20, 30)`, `moveTo(1, 2)`, dimensions `(4, 6, 8)` and flags
  `(True, False, False)`, require `ok`, bounds `(9, 12, 32)` to
  `(13, 20, 38)`, centroid `(11, 16, 35)`, volume 192, area 208, six faces
  and one solid. The oblique control agrees on the bounds of the eight
  transformed corners and their centroid. A centered `4 × 6 × 4` XY stock
  followed by `workplane(offset=1).box(4, 6, 4, centered=(True, True,
  False))` fuses to one solid, bounds `(-2, -3, -2)` to `(2, 3, 5)`, centroid
  `(0, 0, 1.5)`, volume 168 and area 188. The two scalar/tuple pairs have
  equal body digests, and all-true matches the pre-lift omitted form.
- Run the documented `vision2code.py replay` sequence with four workers and
  a 60 s score deadline over the frozen pilot, matched, expansion and Qwen
  probe bundles. Verify all 720 records across 11 arms and reproduce the
  196 paired scores and 180 useful pairs in the translation control.
  Account for every outcome among the 32 first blockers and every other
  changed row. Report gains by arm with reward version 1, zero Gym timeouts,
  and matching Gym and comparison digests across architectures.
  [Frozen bundle and replay commands](../../tools/benchcad/README.md#translation-replay)
- Run `tools/cq_corpus.py --replay-oracle-rows` via the C2 workflow with
  committed oracle reports and verdicts, four workers, and 240 s BenchCAD
  and 30 s CAD-Recode program deadlines. Compare the validated tables with
  the historical fixtures after omitting the top-level digest and each row's
  `versions.arris_gym`. Verify the oracle rows and reports against the fixtures.
  Require reach 15,656/17,900 and 968/968, 12,791 and 893 agreements, zero
  unclassified rows, timeouts and in-subset `cq_bug` rows, and equal full
  fidelity digests across architectures at the same commit.
  [ADR-0030](../adr/0030-c2-fidelity-replays-committed-oracle-reports.md)

## Docs to update on completion

- `docs/ARCHITECTURE.md` §Dialects and §The re-scored table, `GLOSSARY.md`
  **Stack**, `PROVENANCE.md` §`Workplane.box`, `CHANGELOG.md` Unreleased,
  ADR-0038 and its index, and the `cq` fixture README.
- `docs/ROADMAP.md` C2 deferral and C3 outcome, `AGENTS.md` current state,
  both Vision2Code replay reports, and the replay instructions in
  `tools/benchcad/README.md`.

## Settled

- Of the 32 first blockers, 25 became useful pairs, five reached an
  unsupported call and two reached the same planar fuse refusal. Gym had
  zero timeouts and the local measurements flagged no near-deadline rows.
  [Replay results](../reports/benchcad-vision2code-box-centered.md)
