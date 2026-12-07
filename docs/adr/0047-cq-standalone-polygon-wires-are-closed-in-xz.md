# ADR-0047 — `cq` standalone polygon wires are closed in XZ

- Status: accepted
- Date: 2026-12-07
- Extends [ADR-0007](0007-a-cq-workplane-is-a-frozen-stack-over-arris-build.md),
  [ADR-0012](0012-reach-is-decided-statically-from-the-subsets-declarations.md),
  [ADR-0015](0015-a-cq-result-is-the-last-shown-value-then-result-then-r.md)
  and [ADR-0045](0045-cq-solid-cones-revolve-a-world-space-profile.md).

## Context

Two upstream-scored Matched phone stands pass polygon vertices in world
coordinates to `Wire.makePolygon` and extrude along world +Y. One then
cuts three boxes placed by their corners. The other rotates the first
panel. The locked CadQuery 2.3.0 and OCP 7.9.3.0 workers build both
originals. Gym stops at `cq.Wire`. Edited Workplane programs expose the
next blockers and complete both bodies.
[Stage reports and edited programs](../../tests/fixtures/cq-wire/)

## Decision

`Wire.makePolygon(listOfVertices: list[Vector], /) -> Wire` snapshots
the ordered world coordinates into a frozen standalone wire. The
first vertex must repeat at the end. There must be at least three
distinct corners, all with the same Y coordinate, no other repetitions,
and a simple outline with nonzero area. A straight-through collinear
corner is allowed. A crossing, a self-touch or overlapping edges make
the outline invalid. Test these geometric predicates on the supplied
coordinates without a fuzzy closure or intersection threshold. Reject
nonfinite coordinates and invalid polygon data with `runtime` at
`makePolygon`, including when the program never extrudes the wire.
[Construction and extrusion probes](../../tests/fixtures/cq-wire/#polygon-and-displacement-controls)

The vertex list and its elements must have actual list and Vector types,
including subclasses. Construction reads the entries stored in the list.
Wrong kinds, counts or keywords, direct construction, mutation and
unsupported methods raise `UnsupportedApi`. A standalone wire adds
nothing to a Workplane's pending wires. Returning the wire as the program
result uses the existing non-solid `runtime` outcome. Each extrusion can
reuse the same snapshot independently.
[Stack](0007-a-cq-workplane-is-a-frozen-stack-over-arris-build.md) ·
[Result resolution](0015-a-cq-result-is-the-last-shown-value-then-result-then-r.md)

`Solid.extrudeLinear(outerWire: Wire, innerWires: list[Wire], vecNormal: Vector, /) -> Solid`
takes an empty inner list and displacement `(0, dy, 0)`. Project the
wire to `(x, z)` in a drawing plane at its world Y. The frame has world
+X and +Z for local X and Y, and world −Y for its normal. Extrude the
placed `Loop.polygon` sketch by signed distance `−dy`. Winding preserves
the occupied region. Unsupported forms include an oblique or in-plane
direction, a nonempty inner list and taper. A zero or nonfinite
displacement ends `runtime` at extrusion. A finite, nonzero signed normal
displacement reaches the kernel. A short displacement can still give
a native refusal, with its kind, message and entities.
[Pinned wheel API](../ARRIS_API.md#sketch) ·
[Normal controls](../../tests/fixtures/cq-wire/#polygon-and-displacement-controls)

`Solid.makeBox(length: float, width: float, height: float, pnt: Vector, /) -> Solid`
takes the lower world corner and extends by the dimensions along +X, +Y
and +Z. Each dimension must be finite and strictly greater than
`1e-7`, the locked oracle's box boundary. That number is an admission
limit for this factory. The corner and its componentwise sum with
the dimensions must be finite. Numeric violations end `runtime` at
`makeBox`. Unsupported kinds, counts or keywords, including a supplied
axis or missing corner, raise `UnsupportedApi`. Pass the lower and upper
corners to the pinned wheel. The kernel's checking and refusal rules
still apply at admitted dimensions.
[Box controls](../../tests/fixtures/cq-wire/#placed-box-controls)

The two solid factories return ordinary standalone solids. They follow
the existing checked result, Boolean, cleanup and tight bounds policies.
The three factories share their declarations with static reach. The
census carries `Wire` and `Solid` receivers through aliases, assignments
and chains, with the existing rule for starred arguments. Other wire
forms, including helixes, stay outside the subset.
[Static reach](0012-reach-is-decided-statically-from-the-subsets-declarations.md) ·
[Standalone solids](0045-cq-solid-cones-revolve-a-world-space-profile.md) ·
[Cleanup](0046-cq-solid-clean-unifies-edge-selection-when-wrapped.md)

## Measured boundaries

- The oracle accepts an open chain at construction and marks the
  attempted prism invalid. A one-corner list raises at construction.
  Two corners or an entirely collinear outline can yield a solid with
  zero volume. A consecutive repeated corner can disappear and a
  repeated nonconsecutive corner can change the occupied region.
  Self-crossings survive wire construction and give an invalid prism
  for both zero and nonzero signed area. Varying Y survives wire
  construction and fails face construction in the probed case. The
  nonfinite vertex probes return from wire construction. Extrusion
  raises for NaN and builds a different triangle for infinity.
- A 3-by-4 rectangle at Y=5 yields volume 24, area 52 and Y centroid 4
  when displaced by −2 in either winding. Displacement by +2 moves that
  centroid to Y=6. The concave and collinear-corner controls retain
  their closed-form measures. The locked oracle rejects zero and
  `1e-7` normal lengths in the prism constructor, rejects an infinite
  displacement and reaches the five-second deadline for NaN in this
  probe. The pinned arris prism at `1e-7` returns a native refusal
  for having no thickness.
- The 2-by-3-by-4 box at (−3, 5, 7) gives volume 24, area 52 and
  centroid (−2, 6.5, 9). Zero, negative and positive dimensions at or
  below `1e-7` raise in the locked oracle. The next binary64 value
  above the boundary builds an oracle-valid box. The pinned wheel
  constructs a body at that size and reports zero signed area on four
  faces. The desired checked box stays a strict regression. The oracle
  marks NaN and infinite dimensions invalid, and an infinite corner
  leaves the worker without a valid report frame.
  [Thin native box](../../tests/fixtures/regression/arris-box-oracle-minimum/)

[Recorded reports and closed forms](../../tests/fixtures/cq-wire/) ·
[Agreement tolerance](0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)
