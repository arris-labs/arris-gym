# Idea: cq-wire

- Status: Accepted (A), awaiting plan
- Raised: 2026-12-07
- Prompt (verbatim from the human): "$idea cq.Wire"

## Problem

Of 720 frozen C3 Vision2Code records, 310 have an upstream score, 295 have
paired scores and 275 have positive voxel IoU from both graders (useful pairs).
Two Matched phone stands stop at `unsupported_api` with the message
`cq.Wire`. Both pass an ordered list of world-space `Vector` vertices to
`Wire.makePolygon`, repeating the first vertex to close the outline. Both
then call `Solid.extrudeLinear(wire, [], vector)` in +Y on an XZ polygon.
Admitting the wire constructor alone would add zero pairs.
[Control replay](../reports/benchcad-vision2code-workplane-translate-vector.md#changed-record-and-remaining-blockers) ·
[Frozen predictions and attribution](../../tests/fixtures/benchcad-vision2code/matched/README.md)

A local arris 0.13.0 sandbox probe checked each program and target against
the hashes in its upstream grade. Replacing just the polygon and extrusion
with an XZ Workplane polyline, closed and extruded by the negative Y
displacement (the plane normal is −Y), exposed two different next blockers.
The last column scores a second substitution against the original target,
under reward version 1.

| Frozen record | Next blocker | Substitution that completed the program | Upstream / Gym voxel IoU at 64 |
|---|---|---|---:|
| Astra `phone_stand_000985_s20260505` | `Solid.makeBox` | Three uncentered XY boxes start at the supplied world corners. The original three cuts and final cleanup run. | 0.0373 / 0.037256 |
| Luna `phone_stand_007788_s20260505` | `Solid.rotate` | Wrap the two panel solids on workplanes, rotate by −42° and +42° about world Z, and take each solid before the original fuse. | 0 / 0 |

The locked CadQuery 2.3.0 oracle built both original predictions. Astra
has one solid with 25 faces and volume 0.06839770486842106. Luna's fuse
gives one solid with 14 faces and volume 0.024363246022858488. Both
completed Gym probes agree with their originals' measures under ADR-0005.
Astra's world-space exact IoU is zero and its reward is 0.191538. Its
positive normalized voxel IoUs qualify it as a useful pair under ADR-0034.
The scores above belong to edited diagnostic programs. A replay of the
originals would establish the gain.
[Astra grades](../../tests/fixtures/benchcad-vision2code/matched/gpt-6.2-astra/upstream.jsonl) ·
[Luna grades](../../tests/fixtures/benchcad-vision2code/matched/gpt-6-luna/upstream.jsonl) ·
[Pair definitions](../adr/0034-aggregate-matched-vision2code-grades-over-frozen-inputs.md)

## Constraints it runs into

- SEED.md §§4 and 9 limit compatibility to corpus-backed forms. The C2
  BenchCAD census records 405 calls to `cq.Wire.makeHelix`. Neither C2
  corpus records `makePolygon` or `extrudeLinear`. A `Wire` name therefore
  needs method-specific admission under ADR-0012. C2 helixes and the
  separately queued `Solid.makeLoft` have their own geometry contracts.
  [C2 censuses](../../tests/fixtures/c2/) · [Backlog](../BACKLOG.md)
- **The words.** Proposed glossary entry for **standalone wire**: “A
  frozen `cq.Wire` value carrying an ordered chain of edges in world
  coordinates. A solid factory can consume it directly.” The glossary's
  **pending wire** is a profile queued on a Workplane. Creating a
  standalone wire adds nothing to that queue. Selecting a wire as the
  program result still requires a solid under ADR-0007 and ADR-0015.
  [Glossary](../../GLOSSARY.md) · [Result resolution](../../src/arris_gym/cq/_result.py)
- The pinned wheel supplies `Loop.polygon`, placed sketches, extrusion,
  boxes and rigid motion. The `cq` layer owns the world-to-plane
  conversion, closure and method contracts. The selected displacement
  sets both the signed direction and the extrusion length, independently
  of vertex winding. Out-of-subset forms get `unsupported_api`. Kernel
  refusals retain their kind and message. The oracle stays in its worker.
  A new ADR would record the wire and factory boundaries. ADR-0038
  supplies box placement, ADR-0043 the rotation convention, and ADR-0045
  and ADR-0046 the downstream Booleans and cleanup. The scorer still
  uses reward version 1 (ADR-0021).
  [Architecture](../ARCHITECTURE.md) · [Wheel](../ARRIS_API.md) ·
  [Existing solid methods](../../src/arris_gym/cq/_solid.py)

## Options

| Option | Scope and trade-off | Estimated plan steps |
|---|---|---:|
| A — Complete Astra | Admit a simple planar polygon in a plane parallel to XZ, explicitly closed by a repeated endpoint in a positional list of Vectors. Extrude it along a nonzero normal displacement with an empty inner-wire list. Add the four-positional-argument `Solid.makeBox(length, width, height, corner)` with default world axes. The probes project 296 paired scores and 276 useful pairs. Luna advances to `Solid.rotate`. | 5–6 |
| B — Complete both | Add standalone `Solid.rotate(start_tuple, end_tuple, degrees)` to A. This also requires checking source preservation and transformed selection metadata for existing solid values. The probes project 297 paired scores and 276 useful pairs. Luna adds a comparison on which both voxel scores are zero. | 6–8 |
| C — Defer | Keep both counted failures and the published 295 paired scores and 275 useful pairs. Spend the next C3 effort on another blocker. | 0 |

The estimates include oracle controls for the admitted forms and their
boundaries, plus frozen Vision2Code, C1 and C2 verification on both
architectures. Open wires, inner wires, oblique extrusion and taper each
need additional evidence. The two records supply none.

## Recommendation

Choose A. It captures the only additional useful pair available from these
two records and exercises a concave outline through all three downstream
cuts. B earns one more comparison row. Another upstream-positive prediction
needing standalone rotation would strengthen the case for B.

## Decision for the human

❓ **Q1 — Scope.** Take the polygon, extrusion and placed box for Astra (A),
include standalone rotation for Luna too (B), or defer (C)?

➡️ Yes selects A, including the proposed standalone wire glossary entry.
There are no later questions.

## Decision

- **Q1** — “yes” (A). Accept `Wire.makePolygon` for explicitly closed
  polygons parallel to XZ, `Solid.extrudeLinear` with a nonzero normal
  displacement and an empty inner-wire list, and the corner-placed
  four-argument `Solid.makeBox`. Defer standalone rotation. Adopt the
  proposed **standalone wire** glossary entry.
