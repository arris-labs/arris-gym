# ADR-0045 — `cq.Solid` cones revolve a world-space profile

- Status: accepted
- Date: 2026-12-05
- Extends [ADR-0012](0012-reach-is-decided-statically-from-the-subsets-declarations.md),
  [ADR-0018](0018-a-cq-bore-cuts-cadquerys-pieces-at-every-point-in-one-call.md)
  and [ADR-0039](0039-cq-solid-cylinders-are-placed-in-world-coordinates.md).

## Context

Three upstream-scored Vision2Code venturi predictions need a full cone with
explicit world placement. The Matched Sol program computes a cone base
with vector addition and multiplication. CadQuery 2.3.0 builds the cone
with `BRepPrimAPI_MakeCone` in the frame of the supplied point and
direction. The pinned arris wheel builds the geometry by revolution.
[Probe programs and locked oracle reports](../../tests/fixtures/solid-fuse/) ·
[Pinned wheel API](../ARRIS_API.md#sketch)

## Decision

`Solid.makeCone(radius1, radius2, height, pnt, dir, /)` takes three
numbers and two vectors. A full revolution of an axial profile starts at
`pnt`, with `radius1` there and `radius2` at distance `height` along the
unit world direction. A single zero radius gives a tip. The checked
standalone result reports tight bounds. When placed on a Workplane stack
the selection follows the existing bounded rule for conical seams and the
body worker reports the usual Workplane bounds.

The point and dimensions must be finite. The direction must have a finite
positive norm computed from the sum of its squared components. The
construction requires a height, a radius difference and any nonzero
radius of at least `1e-7`. Violations end `runtime`. Values at or above
that boundary can still exceed the wheel's precision. Those refusals
retain the kernel's kind and message.
[Numeric controls](../../tests/fixtures/solid-fuse/#constructed-controls) ·
[Seam selection](0020-a-cq-edge-selection-ranks-edges-by-their-centre-of-mass-and-a-blend-passes-over-seams-in-one-call.md)

`vector * scalar` multiplies all three components by a number and
`vector + other` sums corresponding components of two vectors. Both
produce new frozen vectors. The numeric kind admits integers and floats
and excludes booleans. Unsupported argument kinds and calls with omitted,
extra or named cone arguments raise `UnsupportedApi`. The census
recognizes the cone factory and carries its `Solid` receiver through
chains and assignments.

## Measured controls

The frustum with radii 2 and 1 and height 3 agrees with the locked oracle
under ADR-0005 with volume 7π for both signs of X and Y and an oblique
direction. The same geometry checks exercise tight bounds, the contour
and the computed vector placement. The two tip placements have volume
4π. The measured axial and oblique meridians agree with the locked
oracle. Three oracle-valid profiles at the construction boundary remain
strict native revolve regressions.
[Constructed controls and regressions](../../tests/fixtures/solid-fuse/#constructed-controls)

## Amendment (2026-12-05) — standalone Booleans

`Solid.fuse(self, /, *others: Solid) -> Solid` takes one or four positional
tools. The one-tool form uses `Model.fuse`. The four-tool form uses
`Model.fuse_many` with the receiver first and the tools in argument order.
`Solid.cut(self, first: Solid, second: Solid, /) -> Solid` uses
`Model.cut_many` with the tools in argument order. The pinned
`arris.build.Solid` methods provide both dispatches and carry provenance.
The subset accepts solid or compound operands, including subclasses.
Other arities, argument kinds and keywords raise `UnsupportedApi`.
[Pinned wheel API](../ARRIS_API.md#solid)

The result is a frozen solid or compound with reusable operands. A result
selected directly reports tight world bounds. Wrapping it with
`Workplane(obj=solid)` keeps the Workplane bounds policy. Known cylindrical
seam records follow the receiver and tools in argument order. Unknown
cylindrical seam placement leaves selection to the bounded rule, as with
conical seams. Kernel refusals retain their kind, message and entities.
[Compound representation](0016-a-cq-compound-is-one-solid-whose-body-holds-a-shell-per-piece.md) ·
[Seam selection](0020-a-cq-edge-selection-ranks-edges-by-their-centre-of-mass-and-a-blend-passes-over-seams-in-one-call.md)

The four axial frustum and cylinder controls each fuse to one solid of
volume 9π. Both disjoint forms produce two solids, at volumes 9π for one
tool and 15π for four. A two-tool cut through a compound of two cubes
yields two solids with combined volume 16 − π. The cone and cylinder
tool in the Matched Sol program cuts with a Workplane. The Expansion
Terra program uses the four-tool fuse and a two-tool standalone cut.
Each frozen stage agrees under ADR-0005. The placed cylindrical seam in
the constructed fused tool reaches the seam-only chamfer refusal on both
workers.
[Measured geometry](../../tests/fixtures/solid-fuse/) ·
[Compound cut](../../tests/fixtures/cq/ok-solid-compound-cut/)

Of the earlier blocked knob predictions, two reach the unsupported
one-tool standalone cut form. The third reaches an arris refusal when
fusing a cylinder across two tangent cylinders. The strict regression
keeps the oracle's one-solid outcome and the closed-form volume as the
desired result.
[Cylinder bridge](../../tests/fixtures/regression/cq-fuse-cylinder-bridge/)

## Amendment (2026-12-05) — operator syntax and parallel seam selection

The census counts addition and multiplication on an established
`Vector` receiver under the operators' declared forms. It follows
named values and operator chains, including negation and bounds centres.
Literal operand kinds must match the declarations. A name, call or
expression keeps its dynamic kind. The census also follows a direct
assignment of the cone or Vector factory to a callable name.

The native cone meridian agrees on the measured axial and `(1, 2, 3)`
controls. Other directions can have a different meridian in the locked
oracle. Parallel selectors follow the conical seam bound in ADR-0020.
[Seam selection](0020-a-cq-edge-selection-ranks-edges-by-their-centre-of-mass-and-a-blend-passes-over-seams-in-one-call.md#amendment-2026-12-05--parallel-selectors-on-conical-seams)

## Amendment (2026-12-07) — one-tool subtraction

`Solid.cut(self, first: Solid, /) -> Solid` subtracts a single solid or
compound using the pinned `arris.build.Solid.cut` dispatch to `Model.cut`.
The existing two-tool form continues to use `Model.cut_many`. Both forms
keep the standalone Boolean result policy above, including the receiver
and tool seam order, tight world-space bounds and reusable operands. The
census admits both positional forms and carries the `Solid` receiver
through each.
[Pinned wheel API](../ARRIS_API.md#solid)

The radius-one bore through a four-unit cube leaves volume 64 − 4π and
genus one. The centered slab splits the six-unit box into a two-piece
compound with total volume 16. A disjoint tool leaves the box's measures
unchanged. Complete removal reports the kernel's `OpDegenerateError`.
The locked oracle yields an empty compound in that case, with a strict
regression covering the oracle worker's attempt to measure it. The
terminal-cut Luna knob reaches paired scoring under reward version 1.
[Cut controls and frozen programs](../../tests/fixtures/solid-cut/)
