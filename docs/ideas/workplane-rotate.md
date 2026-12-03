# Idea: workplane-rotate

- Status: Accepted → plans/workplane-rotate
- Raised: 2026-12-03
- Prompt (verbatim from the human): "$idea  workplane.rotate"

## Problem

The C3 scale replay has 264 paired scores and 246 useful pairs across 720
frozen Vision2Code arm records. Ten records first stop at
`Workplane.rotate`. All ten have positive upstream voxel IoU, from 0.0146 to
0.9865. Matching the captured programs to the replay by arm, official
record ID and program hash shows one shared API form,
`Workplane.rotate(tuple, tuple, num)`, on a stack holding a solid.
[Scale replay](../reports/benchcad-vision2code-solid-scale.md#changed-records) ·
[Affected records and hashes](../../tests/fixtures/benchcad-vision2code/solid-scale/replay.json)

| Arm records | Rotation as written | What follows |
|---:|---|---|
| 7 venturi tubes (6 Astra, 1 Sol) | 90° about world +Z after a full revolve | Tuple translation |
| 1 phone stand (Luna) | Two boxes at +45° and −45° about world +Y | Tuple translation and union |
| 1 phone stand (Luna) | Four copies at 45°, 135°, 225° and 315° about world +Z | Unions and cleanup |
| 1 phone stand (Sol) | A box at −20° about world +X | Tuple translation, cuts and solid placement |

All ten axes start at the world origin. Ten new paired scores is the
upper bound from this group. In particular, the rotated phone stand
operands still have to pass the boolean operations.

BenchCAD C2 uses the same API form once in each of 156 `twisted_drill`
programs. A trial subset declaration over the committed per-program
census keeps the same 15,656 of 17,900 BenchCAD and 968 of 968 CAD-Recode
stems in-subset. Each drill also uses unsupported forms, including
`Workplane.twistExtrude`. CAD-Recode records zero calls to
`Workplane.rotate`. [C2 census records](../../tests/fixtures/c2)

## Constraints it runs into

- CadQuery 2.3.0 rotates the shapes on the current stack about a directed
  line through two world points. It takes signed degrees. The returned
  workplane keeps its drawing plane and pending context, with the caller
  as its parent. The proposed subset follows the current-solid scope of
  `Workplane.translate` and the compound representation in ADR-0016.
  [CadQuery workplane](https://raw.githubusercontent.com/CadQuery/cadquery/2.3.0/cadquery/cq.py) ·
  [CadQuery shape](https://github.com/CadQuery/cadquery/blob/2.3.0/cadquery/occ_impl/shapes.py) ·
  [ADR-0037](../adr/0037-cq-translate-moves-the-current-solid-in-world-coordinates.md)
- The pinned arris 0.13.0 wheel exposes `Solid.moved`, which applies a
  rotation in radians about a direction through the origin, then a
  translation. For endpoints `a` and `b`, a rotation `R` about `b − a`
  with translation `a − R(a)` gives the required line in one body
  transform. On x86-64, three constructed box probes agreed with the
  locked oracle under ADR-0005. A +90° turn about world Z, a −90° turn
  about the Z-parallel line through (1, 2, 0), and a +120° turn about
  (1, 1, 1) through the origin all kept volume 48 and area 88. From
  (3, 5, 7), the centroids reached (−5, 3, 7), (4, 0, 7) and (7, 3, 5).
  These probes used native motion with known translations.
  [Pinned wheel API](../ARRIS_API.md#solid) ·
  [ADR-0005](../adr/0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)
- Seams feed later selectors. A cylindrical seam's point follows the
  full motion. Its axis and side only turn. The verified full-revolve
  meridian currently stores a world axis index. The design must account
  for its rotated direction, including what happens when the
  axis-aligned selector rule no longer applies. A cleaned body's unified
  edge selection must follow the rotated copy. Offset arithmetic and
  selector metadata need cross-architecture digest evidence.
  [ADR-0020](../adr/0020-a-cq-edge-selection-ranks-edges-by-their-centre-of-mass-and-a-blend-passes-over-seams-in-one-call.md) ·
  [ADR-0040](../adr/0040-cq-workplane-clean-unifies-selection-on-the-current-solid.md) ·
  [Determinism](../ARCHITECTURE.md#determinism)
- SEED.md §4 limits CadQuery support to corpus demand. The subset
  declaration and runtime argument checks share the API form under
  ADR-0012. Gym owns the stack and argument semantics, kernel refusals
  keep their own diagnostics, and reward version 1 scores the resulting
  bodies. The frozen inputs and upstream grades also stay fixed.
  [SEED.md](../../SEED.md#4-competitive-landscape-as-of-november-2026-full-survey-in-docsbenchmark-surveymd) ·
  [Layer rule](../ARCHITECTURE.md#modules) ·
  [ADR-0012](../adr/0012-reach-is-decided-statically-from-the-subsets-declarations.md) ·
  [ADR-0034](../adr/0034-aggregate-matched-vision2code-grades-over-frozen-inputs.md)

## Options

### A — Rotate the current solid or compound with native motion

Admit two positional triples of numbers and a positional signed angle
in degrees. Support an offset or oblique axis within that form. Return a
child with the rotated body using the stack and parent rules of
ADR-0037. Leave keyword and other endpoint forms, standalone rotation,
and rotation of selected faces, edges and pending profiles outside this
scope. Roughly 5–7 plan steps, including selector fidelity and replays.
Offset arithmetic adds a determinism obligation, and the same form
covers all ten captured programs.

### B — Admit the broader CadQuery stack behavior

Also rotate selected faces, edges and sketch wires, pass through nonshape
entries, and accept CadQuery's vector and keyword forms. This extends
compatibility beyond the ten records. It needs rules for transformed
selections, stock lookup, and visible wires alongside pending placement.
Validation would span a solid-rotation milestone of roughly 5–7 plan steps
and a separate stack and argument milestone of roughly 5–7 steps.

### C — Defer rotation

Keep all ten records unpaired and spend C3 effort on another measured
blocker. Zero rotation plan steps. The pinned wheel already supports
the required rigid motion, so deferral buys time to evaluate other
blockers without a dependency upgrade.

## Recommendation

Choose A. It covers the ten observed call chains and the two-point axis
semantics on a solid. Closed forms and the locked oracle should check
signed angles, a nonzero pivot, source reuse, compound topology, and
selection and boolean behavior after rotation. The 720-record replay
should report the outcome of each affected record, compare the other
710 Gym rows against the same-pin control, and reproduce the digests on
x86-64 and aarch64 alongside C1 and C2. Reconsider the lift if the
native motion or selector records cannot meet those checks.
[C2 oracle replay](../adr/0030-c2-fidelity-replays-committed-oracle-reports.md)

The glossary's **API form**, **stack**, **compound**, **seam**, **paired
score** and **useful pair** already describe the proposal. Rotation about
a directed line is standard geometry vocabulary.

## Decision for the human

Round 1

❓ **Q1 — Rotation scope**

Should C3 admit `Workplane.rotate(tuple, tuple, num)` for the solid
or compound on the current stack? Choose A (current solid), B (broader
stack behavior) or C (defer).

➡️ A. The pinned wheel supplies the rigid motion and this form covers
the observed demand.

An ADR should record the accepted stack, axis and selector semantics.

## Decision

- **Q1 — “yes” (A).** Admit `Workplane.rotate(tuple, tuple, num)` in C3
  for the solid or compound on the current stack, using native motion on
  the pinned arris wheel.
