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
