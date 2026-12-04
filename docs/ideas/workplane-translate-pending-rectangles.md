# Idea: workplane-translate-pending-rectangles

- Status: Accepted (A), awaiting plan
- Raised: 2026-12-04
- Prompt (verbatim from the human): "$idea Workplane.translate on pending rectangle wires"

## Problem

The C3 list-translation replay has 276 paired scores and 258 useful pairs
across 720 frozen arm records. Seven upstream-scored Matched Bonsai phone
stands end at `Workplane.translate on a stack without a solid`. Their
program hashes match the originals from the earlier probes. All 38 wire
translations in those seven originals are single rectangles followed by
plain `extrude(distance)`, using three-number lists across XY, XZ and YZ.
Two export-error records also hit the stack refusal. One translates
rectangles and the other translates a circle. Neither has an upstream
score to pair. [C3 roadmap](../ROADMAP.md#c3--re-scored-benchmarks) ·
[List replay and frozen rows](../reports/benchcad-vision2code-workplane-translate-list.md)

In the recorded CadQuery 2.3.0 XZ control, `rect(2, 4).translate([7, -5, 3])`
puts the visible wire's centre at `(7, -5, 3)`. The pending wire stays at
the drawing origin. Extruding 3 produces volume 24, centroid
`(0, -1.5, 0)` and the untranslated control's STEP digest. The seven
original and omission pairs also match in their oracle STEP digests.
The edited omission programs reached seven useful pairs in Gym, with
world-space exact IoUs from 0 to 0.00001201. Support for the original
programs could therefore bring the totals to 283 paired scores and
265 useful pairs. That projection comes from edited-program probes.
Useful pairs measure positive normalized voxel overlap from both graders.
The probe record is in `docs/ideas/workplane-translate-list.md` at commit
`045e25f`. [ADR-0034 grading definitions](../adr/0034-aggregate-matched-vision2code-grades-over-frozen-inputs.md)

## Constraints it runs into

- [ADR-0037](../adr/0037-cq-translate-moves-the-current-solid-in-world-coordinates.md)
  admits the current solid or compound with a positional three-number
  list or tuple. The new scope is a receiver context. The argument
  declarations still describe the existing API forms under
  [ADR-0012](../adr/0012-reach-is-decided-statically-from-the-subsets-declarations.md).
  The frozen C2 references have zero translation calls.
- [ADR-0007](../adr/0007-a-cq-workplane-is-a-frozen-stack-over-arris-build.md)
  freezes the stack and links each child to its caller.
  [ADR-0024](../adr/0024-a-cq-through-cut-sweeps-placed-profiles-past-the-stock.md)
  already carries pending profiles independently of the visible point
  after `center`. [ADR-0026](../adr/0026-a-cq-loft-pairs-world-placed-sections-before-smoothing.md)
  preserves their placement and consumption per branch. CadQuery's shared
  mutable context would conflict with those branch guarantees.
- `_visible_wires` currently feeds pending consumers with sketches from
  the stack, and `loft` reads it directly. Moving an ordinary `_Rect` in
  the stack would sweep the moved profile and could also carry it through
  `workplane` or `transformed`. The pinned wheel can represent a closed
  sketch in a translated frame. The distinction between stack and pending
  placement belongs in `cq` under the layer rule and the census-driven
  scope in [SEED.md §§4 and 9](../../SEED.md).
  [Workplane source](../../src/arris_gym/cq/_workplane.py) ·
  [Pinned sketch API](../ARRIS_API.md#sketch) ·
  [Architecture](../ARCHITECTURE.md#modules)
- Execution can change which candidates reach scoring under the existing
  reward version 1. The frozen replay keeps every record, including
  upstream export errors. [ADR-0021](../adr/0021-an-arris-bump-moves-the-recorded-arris-version-not-the-rewards.md)
- The [glossary's Stack entry](../../GLOSSARY.md#corpora-and-fidelity)
  describes the objects a call made. Proposed addition to that entry:
  “A pending wire is a drawn profile queued for consumption. For
  `translate` on a single rectangle, the visible wire on the child stack
  moves in world coordinates and the pending wire keeps its drawing
  placement.”

## Options

### A — Translate one visible rectangle and extrude its original pending wire

Admit a single plain pending rectangle with no other pending profiles.
Use the existing list and tuple forms. Give the frozen child a moved
visible rectangle and the original pending profile. Preserve its drawing
plane and parent link. Admit plain `extrude(distance)` on this state and
use the original profile once on the result. Scope other uses of the
translated wire to `unsupported_api` until their behavior is established.
In particular, drawing a second profile or changing planes must avoid
mistaking the moved visible wire for a pending profile. Confirm the
numeric boundary for nonfinite displacements and keep solid stack
validation under ADR-0037.

Budget five to six plan steps. The main cost is guarding other consumers
and verifying the two placements independently. A closed-form control
can check the visible centre and the pending prism's centroid and bounds.
An unchanged-input replay can check the projected gain, any new blockers
and matching cross-architecture digests.

### B — Generalize visible and pending profiles together

Support translations for other closed profiles and decide how plane
changes, cuts, lofts and additional drawing act on the two placements.
Keep branch-local context. This could support more compositions, but
the current upstream-scored blockers supply evidence for rectangles
and plain extrusion alone. The circle record has an export error.
Budget more than ten plan steps, split between the rectangle lift and a
later milestone for additional profiles and consumers with measured demand.

### C — Keep the current subset

Spend zero plan steps and keep the seven first blockers visible.
The projected pairs have very small exact overlap. Deferring the lift
would favor work that contributes more world-space scoring evidence.

## Recommendation

Choose A. The existing probes show a narrow path to seven comparisons
on original model outputs, with a closed-form way to detect incorrect
placement. Treat the seven-pair gain as a replay hypothesis and report
the exact IoUs alongside the field metrics. Record the new receiver
contract in an amendment to ADR-0037, with the branch rules of
ADR-0007 and ADR-0026.

## Decision for the human

❓ **Q1 — Rectangle translation scope**. Admit a single pending rectangle
for plain extrusion with separate visible and pending placements (A),
broaden profile and consumer support (B), or keep the current subset (C)?

➡️ Yes selects A. It covers the observed upstream-scored chains and
preserves the oracle's extrusion placement.

## Decision

- **Q1** — "yes" (A). Admit the existing three-number list and tuple
  forms on a single plain pending rectangle for plain `extrude(distance)`.
  The child carries the moved visible wire and the original pending wire.
  Extrusion consumes the original pending wire on the result. Record the
  receiver contract in an amendment to ADR-0037 when the behavior lands.
