# Idea: reconstruction-exact-trim-evidence

- Status: Accepted (A). [Cylinder admission](../adr/0063-grade-proved-cylinder-boundaries.md) is complete for proved boundaries.
- Raised: 2026-12-24
- Prompt (verbatim from the human): "reconstruction-exact-trim-evidence"

## Remaining scope — two-bore plates

The [readback probe](../reports/arris-0.15.0.md#c4-reconstruction-readback)
found 36, 36 and 42 directed uses for plate-4001, plate-4002 and
plate-split-bore on arris 0.15.0. [Arris ADR-0153](../../../arris/docs/adr/0153-certify-cardinal-plate-trims.md)
makes the spatial circle authoritative even when the cap chart center
differs by one representable value. Keep the raw discrepancy as a regression.

For a plate require matching rectangular caps, four outward sides closing
the same box and the same two disjoint, strictly interior circular holes
on both caps. Each hole must meet its own inward wall all the way through.
Reuse the sector and height proof with inward orientation. Compare box
extents and sorted spatial centers and radii. Splitting a bore or changing
cut order preserves them. Moving offsets from ±4.001 to ±4.002 mm changes
them. Only unequal *proved* forms establish a difference by this route.

Allow 6–8 plan steps including independent proof review and native replay.
Arris ADR-0153 leaves blind bores and cavities
outside its plate guarantee. Those negative controls need an independent
exact witness of a difference or the family stays deferred under ADR-0061.
A failed recognition alone proves nothing.

Require reordered cuts and split bores to match, shifted centers to
differ and zero wrong or undecided grades on admitted controls in both
orders. Exercise constructed dimensions and placements through `run`
with Hypothesis. Preserve description v1, the reward and all five attempts.
A new ADR and grading version accompany admission. If both families
qualify, expect 3/5 with one proven difference and one syntax failure.
Require collision-free description rebuilds and matching full table
digests on x86-64 and aarch64.

## Decision

- **Q1 (2026-12-25)** “yes”. Choose A. Prove boundary agreement for
  vertical cylinders first, then reuse the wall coverage proof for
  two-bore plates. Admit each family independently under ADR-0061.
