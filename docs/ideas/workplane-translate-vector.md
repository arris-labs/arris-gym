# Idea: workplane-translate-vector

- Status: Accepted (A), awaiting plan
- Raised: 2026-12-07
- Prompt (verbatim from the human): "$idea workplane-translate-vector"

## Problem

The C3 standalone cut and cleanup replay has 294 paired scores and 274
useful pairs across 720 Vision2Code records. One of the 16 unpaired
upstream-scored records, Matched Bonsai's `phone_stand_007980_s20260505`,
passes three `cq.Vector` values to `Workplane.translate`. The current
subset stops at the first one with `unsupported_api` and the message
`Workplane.translate(call)`.
[C3 roadmap](../ROADMAP.md#c3--re-scored-benchmarks) ·
[Replay report](../reports/benchcad-vision2code-solid-cut.md#changed-records-and-first-blockers) ·
[Frozen replay fixture](../../tests/fixtures/benchcad-vision2code/solid-cut/replay.json)

A local sandbox probe repeated the check recorded in `045e25f`. It
verified the frozen program hash and reproduced the refusal. With just
the three displacement arguments rewritten as
tuples, arris 0.13.0 scored the program against the frozen target under
reward version 1. Upstream voxel IoU is 0.0002, Gym voxel IoU at 64 is
0.00023317 and world-space exact IoU is 0.00000165. This meets the
definition of a useful pair even at this small overlap.
The locked CadQuery 2.3.0 oracle produced the same canonical STEP digest
and measures for the original and the tuple probe. A separate XZ
rectangle translated by `(7, -5, 3)` and then extruded by 3 also had
matching STEP digests for both forms, with volume 24 and centroid
approximately `(0, -1.5, 0)`.
[Pair definitions, ADR-0034](../adr/0034-aggregate-matched-vision2code-grades-over-frozen-inputs.md)

## Constraints it runs into

- The caller-facing signature accepts positional three-number tuples
  and lists under [ADR-0037](../adr/0037-cq-translate-moves-the-current-solid-in-world-coordinates.md).
  Its current stack contexts are a solid, a compound and one plain
  pending rectangle. The frozen branch, world coordinates, drawing
  plane, pending placement and selection metadata follow the existing
  contract. [ADR-0007](../adr/0007-a-cq-workplane-is-a-frozen-stack-over-arris-build.md)
  defines the stack. [ADR-0042](../adr/0042-cq-solid-scale-copies-about-the-world-origin.md)
  admits vectors and their subclasses for `Solid.translate` and leaves
  the Workplane argument form to ADR-0037.
- The runtime declaration and static reach share argument kinds under
  [ADR-0012](../adr/0012-reach-is-decided-statically-from-the-subsets-declarations.md).
  Static `call` describes syntax. At runtime the generic kind also
  covers other objects, including one whose class is merely named
  `Vector`. Follow `Solid.translate`'s actual type check and subclass
  handling. An unrelated value that enters through `call` still gets
  `unsupported_api`. The frozen C2 references have zero translation
  calls, per ADR-0037.
- [SEED.md §§4 and 9](../../SEED.md) limit compatibility to forms
  motivated by the corpora. The [layer rule](../ARCHITECTURE.md#modules)
  keeps normalization in `cq` and geometry in the pinned
  [arris wheel](../ARRIS_API.md#solid). Tuple, list and Vector components
  can use the same move, including the existing nonfinite-displacement
  path. [ADR-0021](../adr/0021-an-arris-bump-moves-the-recorded-arris-version-not-the-rewards.md)
  keeps reward version 1 for the newly scoreable execution result.
- The [glossary](../../GLOSSARY.md) already defines **Vector** as a
  frozen `cq` value with three numeric components. Here its components
  supply the world-space displacement for the existing stack operation.

## Options

### A — Accept a positional Vector on the supported stacks

Read the stored components from an actual `cq.Vector` or subclass and
give them to the existing translation path. The same argument forms then
work on a solid, a compound and one plain pending rectangle. On the
rectangle, plain extrusion still consumes the wire where it was drawn.
Budget about four plan steps, including controls and replay verification.

### B — Accept a positional Vector only on a solid or compound

Cover the three calls in the measured prediction and preserve the
current argument restriction on pending rectangles. This adds a
stack-dependent validation rule and a separate refusal to verify.
Budget about four plan steps. The projected benchmark gain is the
same as A.

### C — Keep the current subset

Spend zero plan steps and leave the Bonsai record unpaired. Revisit
when another frozen prediction needs the form or when the gain warrants
another replay.

## Recommendation

Choose A. The oracle controls support treating the Vector as another
representation of the same displacement on the supported stacks.
The local edited-program probe projects 295 paired scores and 275 useful
pairs. The benchmark gain is one low-overlap pair and the projection
depends on replaying the original frozen programs after implementation.
An oracle difference on a supported stack would warrant narrowing the
admission.

## Decision for the human

❓ **Q1 — Positional Vector scope**. Admit a positional `cq.Vector` on
all stacks that currently support translation (A), on solids and
compounds only (B), or defer (C)?

➡️ Yes selects A. One argument conversion serves the existing
world-space translation rules.

Amend ADR-0037 if A or B is accepted. There are no dependent questions.

## Decision

- **Q1** — "yes" (A). Accept a positional `cq.Vector` on a solid,
  compound or single plain pending rectangle using the existing
  world-space translation behavior. Amend ADR-0037 when the API form
  is added.
