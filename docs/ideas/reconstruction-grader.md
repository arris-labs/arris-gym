# Idea: reconstruction-grader

- Status: Accepted (A, D, F)
- Raised: 2026-12-20
- Prompt (verbatim from the human): "reconstruction-grader"

## Problem

Should a cylinder rebuilt with its seam on the opposite side pass? What
if two half-cylinders leave a split face along the same wall? Both can
enclose exactly the requested material. Conversely, moving the bores
from ±4.001 to ±4.002 mm in the [plate fixtures](../../tests/fixtures/reconstruction/README.md)
preserves analytic volume, area, centroid, bounds and face adjacency
while changing the boundary. [C4](../ROADMAP.md#c4--editability-and-b-rep-reconstruction)
needs a rule that tells these cases apart.

## Constraints it runs into

[ADR-0060](../adr/0060-preserve-binary64-reconstruction-parameters.md)
fixes the reconstruction description. The grader gets the private target.
The [body worker](../../src/arris_gym/sandbox/_body.py) collapses repeated
adjacencies and omits seam self-links from the prompt. Surface records
lack trims and NURBS control nets. Body bytes depend on history (ADR-0001).
Neither representation serves as the answer key.

The [exact route](../../GLOSSARY.md#scoring) can round, and the reward can
fall back to sampling (ADR-0008, ADR-0009). An IoU of 1 cannot certify
the boundary. ADR-0005's agreement tolerance belongs to fidelity and
ADR-0022's face grouping to selection. Keep the grade private and version
its rule independently. No change to the caller's score or reward version
(ADR-0021).

## Options

### A — Compare the oriented boundary in world coordinates

Accept the same trimmed surface regions with material on the same side,
including every piece and cavity. Ignore handle order, construction,
equivalent frames, seam placement and subdivisions that preserve those
regions. Both cylinder rebuilds qualify. A moved bore fails even one
representable coordinate apart. Compare defining coordinates exactly,
treating signed zeros alike. A last-bit change in actual geometry from
a different construction can therefore cost the whole point.

For the existing Z-axis cylinders and rectangular plates with disjoint
through bores, the cap heights, outer footprint and unordered circular
boundaries determine the solid **only after** proving both bodies have
that form. Account for all faces and edges, closed cap contours, wall
coverage between caps, orientation and absence of extra shells. A blind
bore has a floor where a through bore must open. A split wall needs
proof that the patches cover it completely, without gaps or overlap.

[arris 0.14.0](../ARRIS_API.md) exposes curves, endpoints and incidence
but no general oriented trim traversal or boundary equality predicate.
Endpoints alone cannot distinguish complementary arcs. Where evidence
runs out, report an undecided comparison. Require positive controls for
alternate constructions before admitting a family. If proof needs more
readback, narrow coverage or request that capability from arris under
SEED.md §10.6. Estimate 7–9 plan steps for a bounded grader and replay,
excluding kernel work. General curved trims remain outside that estimate.

### B — Require the same face and edge decomposition

Match trimmed faces, edges, vertices and their incidence one-to-one
after relabelling and allowing equivalent frames and seam placement.
The split wall fails. This measures construction choices that the prompt
only partly exposes. Tied caps require matching their actual neighbors.
It saves region merging but still needs trim evidence and a policy for
seams. Estimate 7–9 steps for the same families.

### C — Do nothing

Zero steps. Keep the description rebuild tests as input checks. C4
cannot report exact reconstruction or meet its release criteria.

## Recommendation

Choose **A**. A modeling operation that divides an unchanged face should
earn the same credit. Choose B only if reproducing the partition itself
is a benchmark goal and the input identifies the required partition.

Use a separate limited worker on fully checked bodies under the
[existing process boundary](../ARCHITECTURE.md) (ADR-0001, ADR-0050).
Keep held-out programs private and keep comparison logic independent of
the oracle and benchmark harness (SEED.md §§6, 9 and the layer rule).

Report proven matches divided by **all frozen attempts**. Distinguish
proven differences, undecided comparisons and failed jobs. Each earns
zero. Preserve execution status and verbatim diagnostics. An invalid
target blocks publication. Retain its row. Publish undecided counts so
the reader can see how much the grader limits the result.

Before freezing, require ADR-0060's rebuild and collision checks. Require
zero wrong or undecided grades on constructed controls, including changed
seams, split walls, swapped plates and blind bores. With three proven
rebuilds, one swapped plate and one syntax failure the expected rate is
3/5. Compare complete graded table digests on x86-64 and aarch64. The
0.9 release ceiling applies to baselines, independent of these controls.

## Decision for the human

### Round 1

❓ **Q1 — What counts as exact?** Accept identical oriented boundaries
across face splits (A), require matching decomposition (B), or defer (C)?

➡️ **A** rewards reconstruction of the part across different build histories.

❓ **Q2 — Undecided comparisons** Publish a lower bound with
undecided cases earning zero (D), or require
every successful build to be decidable before publishing a rate (E)?

➡️ **D** keeps every attempt in the denominator and reports uncertainty
separately. E lets one unsupported candidate block the entire table.

### Round 2

❓ **Q3 — Initial scope** Start with vertical cylinders and axis-aligned
rectangular plates with two disjoint vertical through bores on the pinned
wheel (F), or wait for general oriented trim readback from arris (G)?

➡️ **F** gives us [constructed rebuilds](../../tests/describe/test_rebuild.py)
with known dimensions. Those tests assume fixed face counts, so they
cannot establish agreement across subdivisions. Require the controls
above for each family before admission. If a split wall cannot be proved
complete, hold that family back and use the case to document the missing
kernel evidence. G delays both families and still requires a proof that
the trimmed regions cover the same boundary.

Record the grading contract in a new ADR. *Later* — none.

## Decision

**Q1 — A** (2026-12-20, “yes”). Use boundary agreement as defined in
[GLOSSARY.md](../../GLOSSARY.md#programs-and-outcomes). Equivalent seams,
parameterisations and face subdivisions preserve credit.

**Q2 — D** (2026-12-20, “yes”). Publish proven matches over all frozen
attempts as a lower bound. Undecided comparisons earn zero and have
their own count.

**Q3 — F** (2026-12-20, “yes”). Start on the pinned arris wheel with
vertical cylinders and axis-aligned rectangular plates with two disjoint
vertical through bores. Admit each family only when all its constructed
controls are decided correctly, including equivalent split faces. If
readback lacks the evidence needed for a proof, defer that family and
document the missing capability for arris.
