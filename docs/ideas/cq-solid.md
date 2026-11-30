# Idea: `cq.Solid`

- Status: Accepted (A)
- Raised: 2026-11-30
- Prompt (verbatim from the human): "cq-solid"

## Problem

After box centering, `cq.Solid` is the first program blocker on 28 of the
310 upstream-scored records in the 720-record Vision2Code replay. Those
records cover 26 official IDs. Expansion Terra accounts for 15, matched
Terra for seven, matched Luna for five, and matched Sol for one.
[Box-centering report](../reports/benchcad-vision2code-box-centered.md) ·
[Reviewed replay artifacts](../../tests/fixtures/benchcad-vision2code/box-centered/ci.md)

Joining the reviewed replay diagnostics and comparisons at `71cce02`
to the frozen predictions by arm and official ID, with matching program
hashes, gives the following call inventory. Calls were read from the
parsed source. The table counts records, including repeated IDs across arms.

| How the program uses `cq.Solid` | Records | Positive upstream voxel IoU |
|---|---:|---:|
| Cylinders as tools for `Workplane.cut` | 21 | 20 |
| Cylinders and cones as tools for `Workplane.cut` | 2 | 2 |
| Standalone cylinder construction and booleans | 3 | 0 |
| Standalone cylinder and cone construction and booleans | 1 | 1 |
| Standalone lofts from `Plane` and `Workplane.val` wires | 1 | 1 |

The 21 cylinder-tool records need only the three- and four-positional
`makeCylinder` forms plus a solid operand for `Workplane.cut`. Their
other `cq` call forms are already declared. That gives this lift up to
21 additional paired scores and 20 additional useful pairs from those
records. A later kernel refusal, target failure or score can lower those
counts. The C2 BenchCAD census has 182 `cq.Solid.makeTorus` calls in
`eyebolt`. Neither C2 census has `makeCylinder`, `makeCone` or
`makeLoft`. [C2 censuses](../../tests/fixtures/c2/) ·
[C3](../ROADMAP.md#c3--re-scored-benchmarks)

## Constraints it runs into

- **World placement.** CadQuery 2.3.0's full cylinder takes its base
  center `pnt` in world coordinates and extends along `dir`, which
  defaults to +Z. `Workplane.cylinder` centers stock along the drawing
  normal. The pinned wheel already supplies
  `arris.build.Solid.cylinder(origin, axis, radius, height)`. A radius-1,
  height-6 cylinder from `(1, 1, 3)` along −Z agreed with the oracle
  on volume `6π`, area `14π`, centroid `(1, 1, 0)` and bounds.
  A through-cut in a centered 4 × 6 × 4 box with the cylinder at
  `(0.5, 1, 3)` agreed on volume `96 − 4π`, area `128 + 6π`,
  centroid, bounds and one solid. Moving that bore to `(1, 1, 3)`
  makes it tangent to the side. The oracle built it and arris returned
  `OpDegenerateError` from the cut. The oracle STEP for that control
  also received an arris refusal on import.
  [CadQuery cylinder constructor](https://github.com/CadQuery/cadquery/blob/2.3.0/cadquery/occ_impl/shapes.py) ·
  [Pinned wheel API](../ARRIS_API.md#solid)
- **Values and forms.** The oracle accepts a standalone solid as the
  selected result and as a `Workplane.cut` tool. Supporting those uses
  amends the Workplane-only result rule in ADR-0007 and ADR-0015 while
  preserving the precedence of the last `show_object`, `result` and
  `r`. The worker would unwrap a `cq.Solid` to one arris solid and
  use the existing body-worker checks. Legacy Workplane cuts should
  preserve their bodies and digests. ADR-0012 requires runtime checks
  and shared subset declarations for the observed constructor forms.
  The census already spells the factory `cq.Solid.makeCylinder`. A
  bundle with instance methods would also need to place `Solid` receivers
  where it can infer them. A cut followed by edge selection must observe
  ADR-0020's seam rule when the construction establishes the seam.
  Full CadQuery compatibility is a seed non-goal. The adapter belongs
  in `cq` and uses the pinned arris API. CadQuery remains in the oracle
  worker. [SEED §4](../../SEED.md) ·
  [ADRs 0007, 0012, 0015, 0016 and 0020](../adr/) ·
  [CadQuery cut semantics](https://github.com/CadQuery/cadquery/blob/2.3.0/cadquery/cq.py)
- **Replay.** The baseline has 221 paired scores and 205 useful pairs.
  The replay needs the same 720 records, frozen inputs and upstream grades,
  paired and useful counts, and the next status for blocked records.
  Compare replay digests on x86-64 and aarch64 and preserve C2 reach
  and classified fidelity against the committed oracle reports. The
  reward version stays at 1 because the scoring calculation stays the
  same. [ADRs 0021, 0030, 0032 and 0034](../adr/)

**The words.** The accepted contract extends **Stack** in the
[glossary](../../GLOSSARY.md#corpora-and-fidelity).

> A `cq` result may also be a standalone `cq.Solid`. A
> `Workplane.cut` can use a standalone solid as a tool, and its result
> still puts the cut solid on the Workplane's stack.

## Options

### A — Admit full cylinders and their use as cut tools or results

Expose a small `cq.Solid` backed by an arris solid. Admit
`makeCylinder(radius, height, pnt[, dir])` with the observed positional
`cq.Vector` forms and the full sweep. Accept it as a `Workplane.cut`
operand and as the selected result. The 21 cylinder-tool records give
this option the largest group with a shared construction. Keyword,
tuple and partial-angle forms and standalone solid methods stay outside
the lift. About four plan steps, including controls and replay evidence.

### B — Bundle cylinders, cones and standalone booleans

Add full frusta, instance `fuse` and `cut` including multiple tools,
the `clean` behavior and the vector arithmetic written by the frozen
programs. This addresses calls in six further records, three with
positive upstream voxel IoU. Frusta need a construction over arris,
and the bundle needs evidence for coplanar joins, raw-solid result
types and census receiver placement. The loft record needs a separate
wire and plane decision. About seven to nine plan steps.

### C — Defer the lift

Zero plan steps. All 28 first blockers remain in the frozen comparison.
Deferral preserves time for another C3 priority, with no loss of C2 reach.

## Recommendation

Choose A for C3. The cylinder control agrees with the oracle and the
largest affected group uses the same constructor and operand path. The
replay will show how often that path reaches a score. Revisit B if the
remaining cone and standalone-boolean records justify the added surface
after that replay.

## Decision for the human

Round 1

❓ **Q1 — Cylinder scope.** Accept A for C3? B bundles cones and
standalone booleans. C defers the lift.

➡️ **A.** The observed cylinder forms and a solid cut operand cover the
calls in 21 frozen records, including 20 with positive upstream overlap.

A new ADR would record constructor placement, the admitted forms and
the amendment to result resolution. *Later.* No dependent questions in
this round.

## Decision

- 2026-11-30, Q1. The human answered “yes”, accepting A for C3.
  The lift admits the observed full-cylinder forms with a base point and
  optional direction, accepts the resulting solid as a `Workplane.cut`
  tool or standalone result, and preserves result selection precedence.
