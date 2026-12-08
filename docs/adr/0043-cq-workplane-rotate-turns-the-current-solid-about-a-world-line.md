# ADR-0043: `cq.Workplane.rotate` turns the current solid about a world line

- Status: accepted
- Date: 2026-12-03

## Context

Ten upstream-scored Vision2Code records first stop at
`Workplane.rotate(tuple, tuple, num)` in the frozen scale replay. CadQuery
2.3.0 rotates each shape on the current stack about a directed world line
and derives a child with the caller's drawing plane and pending context.
The human accepted the current-solid form in `7552c99`.
[Scale replay](../reports/benchcad-vision2code-solid-scale.md) ·
[Pinned CadQuery source](https://github.com/CadQuery/cadquery/blob/2.3.0/cadquery/cq.py)

## Decision

`Workplane.rotate(axisStartPoint, axisEndPoint, angleDegrees, /)` takes two positional
three-number tuples and a positional signed angle in degrees. Its
single API form applies ADR-0012. A stack without its own solid, even
with stock in a parent, raises `UnsupportedApi` naming the context.
The child keeps the drawing plane and pending placement and holds the
rotated solid. The caller is the parent and retains its original solid.
A compound rotates as one body. The body worker checks and
measures the copy through the usual result path.
[Stack](0007-a-cq-workplane-is-a-frozen-stack-over-arris-build.md) ·
[API forms](0012-reach-is-decided-statically-from-the-subsets-declarations.md) ·
[Compound](0016-a-cq-compound-is-one-solid-whose-body-holds-a-shell-per-piece.md) ·
[Translation](0037-cq-translate-moves-the-current-solid-in-world-coordinates.md)

Use `Solid.moved` with the signed angle converted to radians. A turn
`R` about `end − start` through the origin, followed by translation
`start − R(start)`, fixes every point on the requested axis. When the
difference between finite endpoints would overflow, halve both
endpoints for the subtraction. Scale a finite direction whose squared
length would overflow before passing it to the kernel. These positive
scalings preserve the line direction. The kernel checks translation,
then direction, then angle. For an invalid direction or nonfinite angle
pass the direction and angle with zero translation, so the kernel owns
their precedence and refusal words. A valid zero angle succeeds.
Coincident endpoints refuse even at zero angle.
[Pinned arris API](../ARRIS_API.md#solid)

Turn each known cylindrical seam axis and side, and carry the axis
point through the full motion. A turned cylinder can use the existing
perpendicular placement rule when both its kernel axis and the matching
rotated record are perpendicular to the selector's direction within
the model's angular tolerance. The quarter-turn control moved a cylinder
to +X with Z component `2.220446049250313e-16`, within the model's
`1e-12` angular tolerance. Exact-zero testing of the Z component would
lose both proven selections. Preserve current placement behavior for
records that have never been rotated.

Rebind the verified full-revolve meridian when its turned axis aligns
with a world axis within the model's angular tolerance. Its origin
follows the full motion and its side retains its turned components,
including when the azimuth is oblique within the radial plane. The
existing world-axis projection rule uses those components. When the
turned axis is oblique, clear the record and let the existing selector
interval decide. Carry explicit unified edge selection to the copy when
the source marker names the rotated solid.
[Edge ranking](0020-a-cq-edge-selection-ranks-edges-by-their-centre-of-mass-and-a-blend-passes-over-seams-in-one-call.md) ·
[Unified boundaries](0040-cq-workplane-clean-unifies-selection-on-the-current-solid.md)

## Checked controls

The constructed programs ran on x86-64 in the Gym worker with arris
0.13.0 and in the locked oracle with CadQuery 2.3.0, cadquery-ocp
7.9.3.0 and Python 3.12.3. The four signed and oriented box turns, a
zero turn and the source-and-copy union agree under ADR-0005 with the
closed forms recorded with the controls. Both overflow controls reach
the closed form through the scaled native direction. The locked oracle
reports a construction error when the norm overflows and reaches its
30 s deadline when the endpoint difference overflows. The native
regression records the identity motion produced by the wheel when the
raw direction norm overflows.
[Controls](../../tests/fixtures/workplane-rotate/) ·
[Native overflow regression](../../tests/fixtures/regression/arris-rotate-axis-norm-overflow/) ·
[Agreement rule](0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)

Coincident endpoints give `OpDegenerateError` with
`degenerate result: rotation axis must be positive, not 0` for 90°,
0° and an infinite angle. A nonfinite axis gives
`degenerate result: rotation axis is not finite` at 90° or 0°.
A valid axis with a NaN or infinite angle gives
`degenerate result: angle is not finite`. Each refusal has an empty
entity list. The oracle reports a construction error on coincident
points and reached its 30 s deadline in the four nonfinite cases with
distinct endpoints.

The quarter-turned cylinder gives two rims for `>Z` and only the
seam for `<Z`. The two-rim chamfer agrees under ADR-0005. The
seam-only chamfer raises the existing runtime failure on both
kernels. The quarter-turned full revolve gives two rims for `<Y`
and its chamfer agrees under ADR-0005. A 45° turn about the revolve's
own Y axis also selects both rims for `<X`, with volume, area and
centroid matching the closed form. The arris bounds diverge from the
closed form and the oracle in this azimuth control. The planar caps
give radial limits near ±1.75√2 after chamfer, even though the body
fits within ±2. A turn before or after chamfer gives the same limits.
The smaller native cylinder control isolates the cap bounds without
selection or chamfer and is a strict regression. The four-view dumps
show the same pair of chamfers on the arris and imported oracle
bodies.
[Native cap bounds regression](../../tests/fixtures/regression/arris-rotated-cylinder-cap-bounds/)

The 45° turn about Z gives the full revolve an oblique axis. The
Gym interval cannot establish which edge `<X` selects and returns
`unsupported_api`. The oracle chamfers one rim. In the cleaned
cylinder segment, `|Y` selects two boundary edges and its chamfer
agrees under ADR-0005. Removing cleanup admits an internal edge and
the kernel refuses its tangent dihedral. `>Y` needs a joined rim
and gives the existing split-boundary refusal.

## Consequences

- Gym can rotate the solid or compound on the current stack. Its output
  is scored by reward version 1. The frozen replay measures the effects.
- A selector that depends on the oblique meridian or joined rim retains
  the existing refusal. The native cap bounds discrepancy remains a
  guarded regression at the ADR-0005 tolerance.

## Alternatives considered

- Rotate all shape kinds on the stack. This needs placement and selection
  semantics beyond the solid uses in the frozen replay.
- Estimate a meridian projection about any axis. The current projection
  rule requires a world-axis index. An oblique axis needs a different
  proof of the edge centre.

## Amendment of 2026-12-04

Scale a finite nonzero direction by its largest absolute component when
the squared length is below the smallest positive normal float. This
covers both a subnormal squared length and one rounded to zero. A truly
zero direction and nonfinite inputs still go through native validation.
[Subnormal square](../../tests/fixtures/regression/cq-rotate-subnormal-squared-axis/) ·
[Square rounded to zero](../../tests/fixtures/regression/cq-rotate-underflowing-squared-axis/)

For an oblique axis, the first cross product in the translation uses
`(end − start) × start = end × start`. Form the endpoint determinant in
exact rational arithmetic and divide by the direction norm and the axis
point scale before rounding. This keeps roundoff from turning a large
component along the axis into a radial displacement, while retaining a
real radial displacement of the same size. World-axis turns use the
direct cross product.
[Distant points on a line through the origin](../../tests/fixtures/regression/cq-rotate-distant-axis-through-origin/) ·
[Distant points on an offset line](../../tests/fixtures/regression/cq-rotate-distant-offset-axis/)

Direct native turns with the unscaled small directions remain strict
regressions on arris 0.13.0.
[Native subnormal square](../../tests/fixtures/regression/arris-rotate-axis-norm-subnormal/) ·
[Native square rounded to zero](../../tests/fixtures/regression/arris-rotate-axis-norm-underflow/)

## Amendment of 2026-12-08

`Solid.rotate(axisStartPoint, axisEndPoint, angleDegrees, /) -> Solid`
copies a standalone solid or compound about the same directed world
line. A valid zero turn returns a fresh copy. The source keeps its
original placement and remains available to other operations. The two
endpoints are actual three-item tuples and the angle and coordinates
are actual integers or floats, including subclasses. Read the stored
items of a tuple subclass. Booleans and objects that imitate the
admitted types, other counts and keywords raise `UnsupportedApi`
naming `Solid.rotate`. Numeric conversion overflow gives `runtime`.
The one positional form is shared by the runtime and census. Factory
aliases, assignments and chains keep the receiver, including after
`Workplane.val()`. Receivers from local function calls stay unresolved.
[Static reach](0012-reach-is-decided-statically-from-the-subsets-declarations.md)

Both rotation receivers use the same world-line motion and cylindrical
seam placement, including the numeric range handling and native
refusal order above. The standalone copy keeps the source's bounds
policy and any unified edge selection for `Workplane(obj=solid)`.
The Workplane operation also retains its drawing context and handles
its verified full-revolve meridian.
[Standalone cleanup](0046-cq-solid-clean-unifies-edge-selection-when-wrapped.md)

The standalone box and compound turns and the two cleaned curved
controls agree with the locked oracle under ADR-0005. The standalone
numeric boundaries have the same closed-form placements or native
refusals as the Workplane controls. The oracle's distant-axis
placements and the native circular-cap bounds discrepancy remain
recorded with their controls.
[Standalone controls](../../tests/fixtures/solid-rotate/) ·
[Agreement rule](0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)
