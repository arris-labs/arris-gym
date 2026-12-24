# Idea: reconstruction-exact-trim-evidence

- Status: Accepted (A)
- Raised: 2026-12-24
- Prompt (verbatim from the human): "reconstruction-exact-trim-evidence"

## Problem

The [arris 0.15.0 probe](../reports/arris-0.15.0.md#c4-reconstruction-readback)
recovers directed world trim images for four cylinders and three two-bore
plates. The [comparison worker](../../src/arris_gym/sandbox/_comparison.py)
still returns undecided after successful readback. On both architectures
grading version 2 credits 0/5 attempts, with four undecided and one syntax
failure. Reproduce with `uv run --locked pytest -q tests/describe`.

The [glossary](../../GLOSSARY.md#programs-and-outcomes) already distinguishes
a *world trim image* (one directed use with its extent) from *boundary
agreement* (all oriented regions). Two half walls could cover the same
half twice and leave the other half bare. Their total sweep would still
be one turn. No new term is needed.

## Constraints it runs into

[Arris ADR-0152](../../../arris/docs/adr/0152-decode-cardinal-cylinder-trims.md)
and [ADR-0153](../../../arris/docs/adr/0153-certify-cardinal-plate-trims.md)
give `Model.world_trim_images` authority over decoded face geometry.
The rounded radians and displaced chart center remain regression cases.
Inferring angles from π or inverting the cap projection would reopen
[ADR-0062](../adr/0062-defer-cylinder-grading-with-rounded-angular-trims.md)
and [ADR-0061](../adr/0061-grade-proven-reconstruction-boundary-agreement.md).

Keep proof in `describe/` inside the [private comparison job](../ARCHITECTURE.md#reconstruction-grading)
after fresh Full checks on both sides (ADR-0001, ADR-0050). Keep native
write refusals verbatim by side. Unchecked items, incomplete evidence
(such as tied-caps, reason `boundary`, Face 0) or an unsupported proof
leave the pair undecided. Preserve the reason and entity by side.
Readback and worker failures remain separate from grades.

[SEED.md §9](../../SEED.md), ADR-0060 and ADR-0021 keep all attempts,
description v1, the caller API and reward unchanged. A new ADR would
supersede each deferral on admission and bump the grading version with
each change to credit.

## Options

### A — Prove each family independently, cylinders first

Use the [probe's directed records](../../tests/describe/readback_probe.py).
Account for every shell, face occurrence, loop and use, including both
copies of a seam. Require reciprocal opposites on the same edge with
reversed images and the expected incident regions. Reconcile native
topology for free or unused entities outside the query's guarantee.
Any unexplained remainder blocks proof.

For each outward cylinder require two oppositely oriented complete disks
on the same axis and radius. Partition the height between them at every
wall endpoint. In each band mark the four sectors between cardinal rays
using each patch's start ray and signed half-turn count. Require exactly
one cover per sector, no extent outside the caps and opposing uses at
every internal join. This handles a seam shift and a shared rim at z = 1
without requiring either patch to span both caps. Compare sorted exact
(axis XY, radius, lower Z, upper Z) records for strictly separated solid
cylinders, including extra components. Identify signed zeros.

For a plate require matching rectangular caps, four outward sides closing
the same box and the same two disjoint, strictly interior circular holes
on both caps. Each hole must meet its own inward wall all the way through.
Reuse the sector and height proof with inward orientation. Compare box
extents and sorted spatial centers and radii. Splitting a bore or changing
cut order preserves them. Moving offsets from ±4.001 to ±4.002 mm changes
them. Only unequal *proved* forms establish a difference by this route.

Cost about 7–9 plan steps for cylinder admission and 6–8 for plate
admission, with separate replay costs included. The second milestone
can stall independently. Arris ADR-0153 leaves blind bores and cavities
outside its plate guarantee. Those negative controls need an independent
exact witness of a difference or the family stays deferred under ADR-0061.
A failed recognition alone proves nothing.

### B — Compare regions directly across bodies

Overlay both sets of directed regions on each oriented support and
compare coverage cell by cell, including planar holes. This could accept
different partitions of a cap without recognizing a box. It also needs
exact handling of intersecting circular boundaries and still needs
complete evidence for missing surfaces. Estimate 8–10 steps for periodic
supports and shell accounting, then 9–10 for planar overlays and admission.
The [C4 corpus](../../tests/fixtures/reconstruction/README.md) has no
such cap subdivision to justify that cost yet.

### C — Do nothing

Zero steps. Keep the diagnostic replay and both deferrals. Even the
reconstructed cylinder earns no credit and [C4](../ROADMAP.md#c4--editability-and-b-rep-reconstruction)
grader acceptance stays open.

## Recommendation

Choose A. The same four-sector test serves both wall orientations.
Prefer B if equivalent subdivided planar caps become required controls.

Keep ADR-0061's zero wrong and zero undecided admission threshold in both
argument orders, including reversed axes, adjacent radii, extra material,
reordered cuts and changed geometry. Exercise constructed variations
through `run` and reject gaps and overlaps. Require collision-free
description rebuilds and equal complete table digests on x86-64 and
aarch64. Cylinder admission alone predicts 1/5. Both families predict
3/5 with one proven difference and one syntax failure. These are expected
results for the existing five rows, separate from the release baseline.

## Decision for the human

### Round 1

❓ **Q1 — Proof scope.** Pursue independent family proofs, cylinders first
(A), a general region comparison (B), or continued deferral (C)?

➡️ **Yes selects A.** Cylinder credit can stand on its own while plate
controls still need evidence.

*Later* — No further design choice is pending. If a required control
lacks evidence, retain its reproducer and defer that family under ADR-0061.

## Decision

- **Q1 (2026-12-25)** “yes”. Choose A. Prove boundary agreement for
  vertical cylinders first, then reuse the wall coverage proof for
  two-bore plates. Admit each family independently under ADR-0061.
