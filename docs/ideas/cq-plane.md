# Idea: cq-plane

- Status: Accepted (A)
- Raised: 2026-12-04
- Prompt (verbatim from the human): "$idea cq.Plane"

## Problem

The C3 pending rectangle replay pairs 283 of 310 upstream-scored
Vision2Code records across 720 frozen arm records. Six of the 27 unpaired
records first stop at `cq.Plane`. They represent five phone-stand tasks
across three arms. All seven constructor calls in those records supply
`origin`, `xDir` and `normal` as explicit three-number tuples. Each
plane is passed as the sole positional argument to `cq.Workplane`.
Three records use translated YZ planes for stock or a tongue. The
other three use tilted planes to extrude rectangular cut tools in both
directions. [C3 roadmap](../ROADMAP.md#c3--re-scored-benchmarks) ·
[Control and prediction provenance](../reports/benchcad-vision2code-workplane-translate-pending-rectangles.md)

An x86-64 sandbox probe verified the six prediction hashes against the
control, then substituted named planes with the requested origins and
used `transformed` for the three tilted planes. It kept the other
geometry operations and scored against the frozen STEP targets on
arris 0.13.0 with reward version 1. All six probes reached scoring.

| Arm | Record stem | Upstream voxel IoU | Probe Gym `voxel_iou_64` |
|---|---|---:|---:|
| Expansion Terra | `phone_stand_002633_s20260505` | 0.1697 | 0.169698 |
| Expansion Terra | `phone_stand_004002_s20260505` | 0.2553 | 0.255349 |
| Expansion Astra | `phone_stand_003032_s20260505` | 0.0065 | 0.006464 |
| Expansion Astra | `phone_stand_004002_s20260505` | 0.6708 | 0.670799 |
| Matched Sol | `phone_stand_009177_s20260505` | 0.0184 | 0.018410 |
| Matched Sol | `phone_stand_010322_s20260505` | 0.6010 | 0.600985 |

This suggests 289 paired scores and 271 useful pairs if the original
programs reproduce those outcomes in the full replay. The tilted
substitutions went through angle conversion, so their body and score
digests do not predict the final implementation's digests. Three
probes had zero world-space IoU despite positive normalized voxel IoU.

## Constraints it runs into

- SEED.md §4 and §9 limit compatibility to forms the corpora use. The
  committed C2 BenchCAD and CAD-Recode censuses contain no `cq.Plane`;
  the evidence for admitting it comes from C3. The frozen predictions
  retain their BenchCAD CC-BY-4.0 attribution.
- ADR-0007 already stores an `arris.build.Workplane` as the drawing plane
  of a frozen stack. The new form supplies that placement at construction.
  ADR-0017 still governs placement from selected faces, ADR-0038 governs
  local box axes and ADR-0042 governs the separate `obj=solid` constructor.
- ADR-0012 requires declarations shared by runtime and static reach.
  `cq.Plane` fits the required-keyword precedent in ADR-0042. A
  `Plane`-specific runtime kind distinguishes the positional constructor
  from other values, while static `name`, `expr` and `call` remain
  dynamic. A declared form that disagrees with a successful oracle
  execution inside the subset is a `cq_bug`.
- The layer rule puts CadQuery and OCP in the oracle worker. The pinned
  wheel already supplies `arris.build.Workplane.of`. The construction
  changes which programs produce score inputs under reward version 1.
  [Architecture](../ARCHITECTURE.md#dialects) ·
  [Wheel API](../ARRIS_API.md#workplane)

## Options

### A — Admit the observed explicit-plane form

Add a frozen `cq.Plane(origin=…, xDir=…, normal=…)` value and
`cq.Workplane(plane)`. The proposed input domain is finite
three-number tuples with nonzero perpendicular directions, allowing
ordinary floating-point roundoff. Local +Z follows `normal`, local
+X follows `xDir`, and +Y follows Z × X. Normalize by direction with
the pinned wheel. A new Workplane starts at that world origin with
fresh drawing context and uses the ordinary sketch and extrusion paths.

On a constructed tilted prism, the locked CadQuery 2.3.0 oracle and a
native `Workplane.of` control agree under ADR-0005. The plane has
origin `(2, 3, 5)`, x direction `(0, 2, 0)` and normal `(3, 0, 4)`.
A 4 × 6 rectangle at local `(2, −1)` extruded 5 along the normal has
volume 120, area 148 and centroid `(4.3, 5, 6.4)`. This tests signed
placement and direction scaling independently of normalized voxel IoU.
The ADR would settle value validation against the locked oracle,
including degenerate directions and skew near the perpendicularity
boundary. CadQuery's plane retains a normalized supplied x direction,
while the wheel projects x into the plane and computes its other
axes from that basis. Skew therefore needs evidence before it is
promised. Normalization also needs a stated range or scaling for
extreme finite inputs because the wheel squares direction components.

About four plan steps including the controls and replay. Replay all
720 frozen records, identify any changes outside the six and confirm
C1, C2 and the new Vision2Code digests on x86-64 and aarch64.

### B — Admit CadQuery's wider constructor forms

Also take positional arguments, vector values and optional directions.
This would support callers that use defaults or already hold
`cq.Vector` values. It adds argument-form and failure cases, and
omitted `xDir` needs the oracle's axis-choice rule because the wheel
uses a least-aligned world axis. About six to eight plan steps with
additional oracle controls. The six records give the same measured
opportunity as A. A follow-up corpus can establish the benefit.

### C — Do nothing

Keep the current C3 replay at 283 paired scores and 265 useful pairs
and move to another blocker. Zero plan steps. These six records
continue to count as `unsupported_api`.

## Recommendation

Choose A. The six probes reached geometry scoring through existing
operations, and the constructed prism confirms the wheel can supply
the placement. Reconsider B when another frozen cohort needs one of
its forms. Write an ADR for the admitted form, basis and validation.

The glossary uses *Frame* for a worker message. Proposed entry:
**Drawing plane** — A `cq.Workplane`'s world-space origin and
right-handed local axes. Sketch coordinates use local X and Y, and
positive extrusion follows local Z. A `cq.Plane` can supply this
placement at construction.

## Decision for the human

❓ **Q1 — Explicit drawing planes**. Admit A for C3 and adopt the
glossary entry? B widens the constructor. C keeps the current subset.

➡️ Yes selects A, the form shared by all six blocked records.

## Decision

2026-12-04, Q1: “yes”. Admit the explicit tuple constructor and
`cq.Workplane(plane)` for C3, and adopt **drawing plane** in the glossary.
