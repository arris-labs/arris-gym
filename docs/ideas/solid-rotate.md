# Idea: solid-rotate

- Status: Parked
- Raised: 2026-12-08
- Prompt (verbatim from the human): "$idea Evaluate Solid.rotate for the Matched Luna phone stand"

## Problem

Matched Luna's `phone_stand_007788_s20260505` is one of 14 upstream-scored
records without a paired score in the 720-record C3 Vision2Code replay. Its
two extruded panels turn by −42° and +42° about world +Z before a final
`Solid.fuse`. The frozen program stops at the first `Solid.rotate` with
`unsupported_api` and reward −1. The upstream grade is `scored` with voxel
IoU 0. [Standalone wire replay](../reports/benchcad-vision2code-cq-wire.md#changed-records-and-remaining-blockers)

The local x86-64 probe verifies the frozen program and target hashes against
the archived grade. It wraps each panel in `Workplane(obj=panel)`, uses the
same rotation arguments, then takes `.val()`. The original standalone wire,
extrusion and fuse calls all run on arris 0.13.0. The probe yields one checked
solid with 14 planar faces and volume `0.024363246022858505`. The locked
CadQuery 2.3.0 / OCP 7.9.3.0 oracle runs the frozen original and reports one
solid, 14 faces and volume `0.024363246022858488`. Volume, area, centroid and
bounds agree under ADR-0005. The four-view renders show V-shaped panels in
both bodies. The frozen target has a flat base and an angled back.
[Frozen grade](../../tests/fixtures/benchcad-vision2code/matched/gpt-6-luna/upstream.jsonl#L17) ·
[Attribution](../../tests/fixtures/benchcad-vision2code/matched/README.md) ·
[Earlier edited control](../../tests/fixtures/cq-wire/README.md) ·
[Agreement tolerance](../adr/0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)

Against the frozen target, the diagnostic program gives exact IoU
`1.876292898954676e-7`, normalized `voxel_iou_64` of `0` and reward
`0.20218979850253974` under version 1. By the glossary, this would add one
**paired score** and zero **useful pairs**, since a useful pair requires
positive voxel IoU from both graders. The projected replay totals are 297
paired scores and 276 useful pairs. That projection depends on an unchanged
program replay with the proposed API. The existing glossary covers both terms.
[Glossary](../../GLOSSARY.md) · [ADR-0034](../adr/0034-aggregate-matched-vision2code-grades-over-frozen-inputs.md)

## Constraints it runs into

- SEED.md §§4 and 9 limit `cq` to corpus-backed API forms. The committed C2
  censuses record 156 `Workplane.rotate` calls in BenchCAD and no rotate
  calls in CAD-Recode. Luna supplies two calls to one standalone form,
  `Solid.rotate(tuple, tuple, num)`. On pinned CadQuery this inherited
  `Shape.rotate` returns a copy turned by signed degrees about the directed
  world line through two points. Its Vector and keyword forms have no
  evidence of a gain here. [Seed](../../SEED.md) · [C2 census fixtures](../../tests/fixtures/c2/) ·
  [Pinned CadQuery source](https://github.com/CadQuery/cadquery/blob/2.3.0/cadquery/occ_impl/shapes.py#L878)
- ADR-0043 already defines axis handling and native refusal precedence over
  the pinned wheel's `Solid.moved`. Sharing that motion would retain the
  existing protections for extreme axes and distant pivots. A standalone
  copy would carry rotated cylindrical seam records and the explicit
  `Solid.clean()` selection marker. `Workplane.rotate` also owns the drawing
  stack and its verified revolve meridian, which `Workplane.val()` currently
  leaves behind. The existing native rotated circular-cap bounds regression
  would still apply. The adapter stays in `cq`, and kernel refusal words
  pass through verbatim. [ADR-0043](../adr/0043-cq-workplane-rotate-turns-the-current-solid-about-a-world-line.md) ·
  [ADR-0046](../adr/0046-cq-solid-clean-unifies-edge-selection-when-wrapped.md) ·
  [Wheel API](../ARRIS_API.md#solid) · [Layer rule](../ARCHITECTURE.md#modules)
- ADR-0012 couples the runtime form to static reach. A declaration can cover
  known `Solid` receivers. Luna's local `make_panel` calls currently leave
  the rotation receiver unresolved in the census. The runtime replay can
  measure this gain without expanding function return inference. ADR-0021
  keeps the scoring calculation and reward version 1 in force. [ADR-0012](../adr/0012-reach-is-decided-statically-from-the-subsets-declarations.md) ·
  [ADR-0021](../adr/0021-an-arris-bump-moves-the-recorded-arris-version-not-the-rewards.md) ·
  [C3 roadmap](../ROADMAP.md#c3--re-scored-benchmarks)

## Options

| Option | Scope and trade-off | Estimated plan steps |
|---|---|---:|
| A — Park | Count Luna's failure at `Solid.rotate` at the current 296 paired scores and 276 useful pairs. C3 forgoes one comparison with zero normalized overlap from both graders. Revisit when a frozen upstream-positive prediction needs this form or when standalone rotation has a separate consumer. | 0 |
| B — Lift the observed form | Admit two positional three-number tuples and a signed angle in degrees on `Solid`. Share the world-line motion with `Workplane.rotate` and check source preservation, compound and selection behavior, native refusals and the frozen replay. This would recover the Luna paired score. | 4–5 |
| C — Admit the wider standalone shape signature | Also admit Vector endpoints and named arguments on `Solid.rotate`. This covers more of pinned CadQuery's callable surface and adds form and validation controls. Luna offers the same projected benefit as B. | 5–7 |

The estimates for B and C include oracle and closed-form controls, C1 and
C2 preservation, and cross-architecture Vision2Code replay. Either lift
would extend ADR-0043 to record the standalone contract and clarify its
relationship to ADR-0042's solid transforms and ADR-0047's factories.

## Recommendation

Choose A. The probe isolates rotation as the execution blocker and confirms
that the resulting prediction agrees with its CadQuery original. Both
graders give that prediction zero normalized overlap against the target.
An upstream-positive blocker or a concrete consumer need would justify B.

## Decision for the human

❓ **Q1 — C3 priority.** Park standalone rotation (A), lift the observed
tuple form now (B), or admit the wider standalone signature (C)?

➡️ Yes selects A. The observed benefit is one paired score and zero useful
pairs. No later questions or ADR are needed for A.

## Decision

**Q1 · 2026-12-08.** The human answered “yes,” selecting A. Revisit when a
frozen prediction with positive upstream voxel IoU needs `Solid.rotate` or
when a concrete consumer needs standalone rotation.
