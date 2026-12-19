# Idea: reconstruction-precision

- Status: Accepted (A)
- Raised: 2026-12-19
- Prompt (verbatim from the human): "Decide whether C4 reconstruction tasks expose exact or quantised surface parameters"

## Problem

Can a model recover the boundary from the evidence we give it? Consider a
centred 20 × 20 × 2 mm plate with two vertical through holes of radius
1 mm at (±4.001, 0) mm. Move them to (±4.002, 0) mm. Rounding positions to
0.01 mm gives the same axes. Adjacency, counts, genus, bounds, volume, area
and centroid agree by construction. The boundaries differ. Any last-bit
difference in computed measures would be a poor clue to the missing spacing.

The reverse also happens. For a solid cylinder of known height, exact volume
reveals the radius through V = πr²h, up to numerical precision. Rounding
radii alone makes difficulty depend on what the other fields give away.

## Constraints it runs into

[SEED.md](../../SEED.md) §6 sketches exact inputs and §10.8 leaves the
choice to an ADR. [C4](../ROADMAP.md#c4--editability-and-b-rep-reconstruction)
fixes exact B-Rep agreement, keeps held-out programs private and counts every
task, including failed builds. A baseline above 0.9 blocks release.

[SurfaceInfo](../ARRIS_API.md#surfaceinfo) exposes optional fields by kind.
Even full precision cannot describe trims by itself, and the pinned API
lists no NURBS control net there. The [body worker](../../src/arris_gym/sandbox/_body.py)
already collects kinds and whole-body measures. Neither these nor the
[existing reward](../ARCHITECTURE.md#the-reward) establish boundary equality
(ADR-0008, ADR-0009). Body bytes depend on model history (ADR-0001).
Keep the checked target private for independent grading. No change to
`run`, `score`, the reward version or the layer rule follows from input precision.

**Words.** Agreed [glossary](../../GLOSSARY.md) entry for **reconstruction
description** — the model-visible surface kinds and parameters, face
adjacency and measures derived from a checked target. *Exact* here means
each exposed finite number round-trips to the same arris binary64 value.
The glossary's *exact route* concerns IoU.

## Options

Costs cover the description and its verification, excluding the common
grader and baseline runs.

### A — Exact parameters

Use shortest round-tripping decimal numbers for parameters and measures,
with fixed units, frame and deterministic face references. Omit body bytes,
kernel IDs and construction history. The hole positions remain distinct.
Long decimals cost tokens and simple parts may be easy to copy. Estimate
3–4 plan steps including the ADR and cross-architecture fixtures.

### B — Quantise the description

Publish fixed grids by quantity and a tie rule. Shorter numbers suit
rounded drawings. Even consistent rounding of measures leaves an exact
grader asking for hidden digits. Accepting any boundary within a bin
would change C4's goal. Estimate 5–6 steps including collision analysis.

### C — Restrict targets to a grid

Expose integer ticks with declared units. Admit only families whose
exposed surface parameters decode losslessly. Compact and fair for
axis-aligned stock, but gridded design dimensions alone do not guarantee
gridded normals or derived offsets. Estimate 5–7 steps including checks
of representability and lost family coverage.

### D — Do nothing

Zero steps now. Leave the ADR open and postpone freezing comparable
reconstruction inputs. Editability can proceed independently.

## Recommendation

Choose **A**. Before freezing a family, demonstrate reconstruction from
the description alone on constructed cases, including the plate pair.
Require zero identical descriptions for known distinct boundaries in the
corpus and matching description and result digests on x86-64 and aarch64.
These checks cannot prove uniqueness beyond the corpus. If trims remain
ambiguous, enrich the description or narrow the family before freezing it.
Keep every frozen failure in the denominator.

If a baseline exceeds 0.9, test more demanding feature combinations.
Revisit C if prompt length limits coverage and a lossless grid preserves
the intended families.

## Decision for the human

### Round 1

❓ **Q1 — Input precision**
Should C4 expose exact parameters and measures (A), quantise the
description (B), restrict targets to a lossless grid (C), or defer (D)?

➡️ **A** preserves placement information the exact grader can distinguish.

An ADR is required by SEED.md §10.8. *Later* — no further precision
questions for A. The grader's definition of boundary agreement is separate.

## Decision

**Q1 — A** (2026-12-19, “yes”). Expose exact surface parameters and
measures in the reconstruction description. Preserve each finite arris
binary64 value through serialisation and readback. The plan will record
this choice in the ADR required by SEED.md §10.8.
