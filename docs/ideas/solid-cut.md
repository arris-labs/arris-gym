# Idea: solid-cut

- Status: Parked
- Raised: 2026-12-05
- Prompt (verbatim from the human): "$idea solid-cut"

## Problem

After the C3 solid cone and Boolean replay, 292 of 720 frozen Vision2Code
records have paired scores and 274 have useful pairs. Of the 18 upstream-scored
records without a pair, two Matched Luna knob predictions first stop at
`Solid.cut(Solid)`. Both have frozen upstream voxel IoU of zero.
[Replay and blockers](../reports/benchcad-vision2code-solid-fuse.md#changed-records-and-first-blockers) ·
[Frozen programs and grades](../../tests/fixtures/benchcad-vision2code/matched/gpt-6-luna/)

| Record | After the cut in the frozen program | Gym normalized voxel IoU in the earlier probe |
|---|---|---:|
| `lobed_knob_002911_s20260505` | Returns the cut solid | 0.563077 |
| `lobed_knob_008970_s20260505` | Calls `Solid.clean()` and returns the result | 0.381235 |

The probe recorded in `ded19a2` (`git show ded19a2:docs/ideas/solid-fuse.md`)
routed standalone operations through Workplane calls on arris 0.13.0. Both
adapted programs scored with original-coordinate IoU of zero. Each returned one
solid and agreed with the corresponding CadQuery STEP export within
5 × 10⁻¹⁴ in volume. The upstream diagnostic replay traced the frozen zeros
to a caught `MemoryError` during candidate voxelization under the pinned limit.
The diagnostic Gym scores came from transformed programs. The ceiling for
the two unmodified records is two additional paired scores and zero
additional useful pairs.
[Upstream scoring limits](../adr/0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md#isolation-and-pins) ·
[Related voxelization regression](../../tests/fixtures/regression/benchcad-voxelization-lobed-cap/)

## Constraints it runs into

- SEED.md §4 and §9 limit compatibility to corpus-used forms. In C3 the
  evidence is one positional solid tool with default Boolean settings.
  ADR-0045 admits the two-tool form today. ADR-0012 requires the new form to
  share a declaration between runtime and static reach.
  [Seed](../../SEED.md) · [C3](../ROADMAP.md#c3--re-scored-benchmarks) ·
  [ADR-0045](../adr/0045-cq-solid-cones-revolve-a-world-space-profile.md#amendment-2026-12-05--standalone-booleans) ·
  [ADR-0012](../adr/0012-reach-is-decided-statically-from-the-subsets-declarations.md)
- The pinned wheel dispatches a single tool through `Model.cut` and two
  through `Model.cut_many`. The standalone result follows ADR-0045 for
  reusable operands, seam records, tight bounds and verbatim refusals.
  ADR-0016 governs a compound after a split. The layer rule puts CadQuery
  and OCP in the oracle worker. A newly executable body is an input to
  reward version 1 under ADR-0021.
  [Wheel API](../ARRIS_API.md#solid) ·
  [ADR-0016](../adr/0016-a-cq-compound-is-one-solid-whose-body-holds-a-shell-per-piece.md) ·
  [Layer rule](../ARCHITECTURE.md#modules) ·
  [ADR-0021](../adr/0021-an-arris-bump-moves-the-recorded-arris-version-not-the-rewards.md)
- ADR-0040 gives `Workplane.clean()` unified edge selection while retaining
  body bytes and topology. Its selection state belongs to the Workplane.
  A standalone value can later enter `Workplane(obj=solid)` under ADR-0042,
  so terminal volume agreement alone leaves the behavior of later selectors
  and blends open. A standalone cleanup that promises topology changes would
  exceed the pinned wheel API.
  [ADR-0040](../adr/0040-cq-workplane-clean-unifies-selection-on-the-current-solid.md) ·
  [ADR-0042](../adr/0042-cq-solid-scale-copies-about-the-world-origin.md)

## Options

### A — Park both forms

Keep the two `unsupported_api` outcomes in C3 and cite the existing probe
when discussing the grader discrepancy. This costs zero implementation
steps. Users of the standalone API still need the Workplane path for a
one-tool cut. The two records remain outside the paired-score aggregates.

### B — Admit the one-tool cut

Extend the standalone Boolean decision to cover binary subtraction. The
terminal-cut record could add one paired score. The other can advance to
`Solid.clean()` or expose an earlier kernel refusal. This improves the
standalone API at a cost of about four to five plan steps for oracle
controls, the form lift and cross-architecture replay of C1, C2 and the
720 frozen records. An amendment to ADR-0045 would record the form and
the binary dispatch alongside the existing two-tool call.

### C — Evaluate cut and standalone cleanup together

Carry B through the second record if the cut succeeds. Compare the oracle
body before and after the terminal cleanup, then test later selection
when the result enters a Workplane. A successful lift could add two paired
scores from the unmodified predictions beside the frozen upstream zeros.
Budget about six to eight plan steps, with a cleanup ADR
settling the supported behavior. Any oracle dependence on rebuilt topology
could require a kernel capability before admitting cleanup.

## Recommendation

Choose A. The existing probes already distinguish Gym's normalized overlap
from the upstream voxelization failures. Supporting a second result would
also require a standalone cleanup decision. Reopen when a frozen prediction
with positive upstream voxel IoU reaches the form or when the C3 report needs
an exact replay of these two grader discrepancies.

The glossary's **paired score** includes scored zeros. A **useful pair**
requires positive normalized voxel IoU from both graders under ADR-0034.
**API form** already covers the distinction between the one-tool and two-tool
calls, and **compound** covers a split result.
[Glossary](../../GLOSSARY.md) ·
[ADR-0034](../adr/0034-aggregate-matched-vision2code-grades-over-frozen-inputs.md)

## Decision for the human

❓ **Q1 — Standalone cut**
Park both forms (A), admit the one-tool cut (B), or evaluate cut and
standalone cleanup together (C)?

➡️ Yes selects A. The frozen grades allow zero new useful pairs, and
parking needs no ADR.

## Decision

- 2026-12-05, Q1 — “yes” selects A. Park the one-tool `Solid.cut` and
  standalone `Solid.clean()` forms. Reopen if a frozen prediction with
  positive upstream voxel IoU reaches the cut or if the C3 report needs
  an exact replay of the two grader discrepancies.
