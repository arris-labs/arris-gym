# Idea: `Workplane.box` centering

- Status: Accepted (A)
- Raised: 2026-11-30
- Prompt (verbatim from the human): "workplane-box-centered"

## Problem

Vision2Code predictions use `centered=` to build boxes from a corner, an
edge, or a face in the drawing plane's local frame. Gym currently accepts
only an omitted `centered`, which centers the box along all three axes.
After the translation lift, `Workplane.box(num, num, num; centered=tuple)`
is the first blocker on 32 of the 720 arm records. All 32 have positive
upstream voxel IoU and cover 22 official `phone_stand` IDs. The matched
cohort accounts for 14 rows (Terra 6, Luna 4, Astra 2, Sol 2). The
expansion accounts for 18 (Terra 15, Astra 3).

These counts join the saved x86-64 translation replay's `rescore.json`
diagnostics to `comparison.json` by official ID within each arm. The
captured program hashes match. The 32 programs contain 88 box calls with
literal three-boolean tuples, covering six flag combinations. Two programs
also use explicit `centered=True`, with five such calls between them.
Some programs also call `val`, `scale`, or `rotate`. The 32 rows measure
first blockers and give an upper bound on the paired-score gain from
this lift. Both C2 censuses record only the three-number `Workplane.box`
form without keywords, so the evidence for this lift comes from C3.
[Translation replay](../reports/benchcad-vision2code-translate.md)
· [Replay artifacts](../../tests/fixtures/benchcad-vision2code/translate/ci.md)
· [C2 censuses](../../tests/fixtures/c2/)
· [C3](../ROADMAP.md#c3--re-scored-benchmarks)

## Constraints it runs into

- **Placement.** CadQuery 2.3.0 applies the flags to the drawing frame's
  local x, y and normal. A true flag gives an interval of `[-d/2, d/2]`
  from the reference point along that axis. A false flag gives `[0, d]`.
  The pinned oracle built a `4 × 6 × 8` box on `XZ` with
  `origin=(10, 20, 30)`, `moveTo(1, 2)` and `centered=(True, False, False)`.
  Its bounds were `(9, 12, 32)` to `(13, 20, 38)`, because the `XZ`
  normal points toward world −Y. Its volume was 192 within floating-point
  rounding, area 208, centroid `(11, 16, 35)`, with six faces and one solid.
  A sandboxed `arris.build` rectangle at local `(1, 5)` extruded by 8
  matched those measures within the fidelity tolerances. The existing
  rectangle center and plane offset suffice. Keep the omitted form on its
  existing construction path to preserve its body digest.
  [Pinned wheel API](../ARRIS_API.md#workplane) ·
  [Box provenance](../../PROVENANCE.md) · [Plane and stack behavior](../ARCHITECTURE.md#dialects)
- **Subset boundary.** Full CadQuery compatibility is a `SEED.md`
  non-goal. Keep the existing stack contexts and default fusion with
  stock further up the chain. They include the shifted origin left by
  `center`, which one captured program uses for a box. ADR-0007 requires
  an unsupported form to name the call. ADR-0012's shared subset
  declaration sees the outer tuple kind, so tuple length and boolean
  members need a runtime check. Option A revises the old `centered=False`
  deferral and the boolean refusal example in ADR-0007. The adapter
  belongs in `cq` and CadQuery remains in the oracle worker.
  [SEED §4 and §9](../../SEED.md) ·
  [ADR-0007](../adr/0007-a-cq-workplane-is-a-frozen-stack-over-arris-build.md) ·
  [ADR-0012](../adr/0012-reach-is-decided-statically-from-the-subsets-declarations.md) ·
  [C2 deferral](../ROADMAP.md#c2--the-fidelity-gate)
- **Evidence.** Compare all 720 frozen arm records with the translation
  baseline of 196 paired scores and 180 useful pairs, naming the next
  status for blocked records. Reward version 1 still applies because the
  change supplies candidate geometry to the existing scoring calculation.
  Local placement affects original-coordinate IoU, while the field metric
  normalizes the meshes. Reproduce the replay digests on x86-64 and aarch64.
  The C2 oracle replays should preserve reach and classified outcomes,
  including zero timeouts, unclassified rows and in-subset `cq_bug` rows.
  [ADR-0021](../adr/0021-an-arris-bump-moves-the-recorded-arris-version-not-the-rewards.md) ·
  [ADR-0030](../adr/0030-c2-fidelity-replays-committed-oracle-reports.md) ·
  [ADR-0032](../adr/0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md) ·
  [ADR-0034](../adr/0034-aggregate-matched-vision2code-grades-over-frozen-inputs.md)

**The words.** The accepted contract extends **Stack** in the glossary.
[Glossary](../../GLOSSARY.md#corpora-and-fidelity)

> `box` uses the drawing plane's origin or a lone `moveTo` point as its
> reference point. It centers the box on that point along each enabled
> local axis and starts at that point along each other local axis. It puts
> the solid on the stack, fused with any stock further up the chain.

## Options

### A — Admit boolean and three-boolean tuple keywords

Accept `centered=True` and `centered=False` as the uniform cases of the
same per-axis placement. This covers every explicit box centering value
in the 32 affected programs and gives scalar and tuple equivalents the
same behavior. It changes the status of the deferred scalar form and
requires updating its refusal fixtures. Keep positional centering,
`combine`, `clean` and new stack contexts outside this lift. Cost is
about four plan steps including the C2 and Vision2Code replay evidence.

### B — Admit only the three-boolean tuple keyword

Match the observed first blocker and keep both scalar forms deferred.
Two affected programs also contain scalar `True`, which can still block
them. A caller can express either scalar geometry with a uniform tuple,
so the difference is in accepted source programs. Cost is three to four
plan steps, with largely the same geometry and replay checks as A.

### C — Defer the lift

Zero plan steps. C3 retains the 32 first blockers. C2 gains no reference
corpus reach from either proposed form, so deferral makes sense if the
publication can use the current set of paired scores.

## Recommendation

Choose A for C3. Both keyword forms share the placement rule, and scalar
`True` occurs in the same frozen programs as the tuple form. Use closed
forms and the oracle to establish agreement for mixed flags, a shifted
or rotated plane and fusion with stock. The frozen replay determines how
many rows reach paired scoring and whether the lift is worth retaining.

## Decision for the human

Round 1

❓ **Q1 — Centering scope.** Accept A for C3? B admits only the tuple
keyword. C defers the lift.

➡️ **A.** One placement rule covers the observed tuples and scalar
`True`, with `False` as the uniform corner case.

A new ADR would record the C3 evidence, the local-frame contract and
the revision to ADR-0007's refusal example.

*Later.* No dependent questions in this round.

## Decision

- 2026-11-30, Q1. The human answered “A”, accepting both keyword forms
  for C3. A boolean applies to all three axes, and a tuple supplies a
  boolean for each of local x, y and the normal. The decision retains
  the existing stack contexts and default fusion.
