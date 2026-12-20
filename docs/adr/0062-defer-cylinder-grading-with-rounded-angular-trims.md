# ADR-0062: Defer cylinder grading with rounded angular trims

- Status: accepted
- Date: 2026-12-20
- Amends: [ADR-0061](0061-grade-proven-reconstruction-boundary-agreement.md)

## Decision

Defer the vertical cylinder family on arris 0.14.0. The comparison worker
returns undecided both for cylinders and for the previously deferred two-bore
plates. It still checks each body in a fresh model and retains native
refusals. Grading version 2 removes the conversion from binary64
quarter-turn multiples to exact cardinal angles. Keep all five frozen
attempts. Four successful comparisons are undecided and one candidate has a
syntax failure. The lower bound is 0/5. With both families deferred, grader
acceptance remains open.

## Angular trim evidence

The [two-semicircle reproducer](../../tests/fixtures/regression/arris-cylinder-angular-trim/)
passes Full on fresh readback with no unchecked rows. The wall charts
run from zero to binary64 π and from binary64 −π to zero. Both use the
same 3D generator from (−2, 0, 0) to (−2, 0, 3) mm. Its two pcurve
images have opposite nonzero world Y when the chart uses their
written radians. At radius 2 mm they are ±`0x1.1a62633145c07p-52` mm.
On the [full-turn cylinder](../../tests/fixtures/reconstruction/cylinder/),
the two pcurve uses of the same generator have angles zero and binary64
τ. The raw chart at τ gives Y = `-0x1.1a62633145c07p-51` mm, while the
shared generator has Y = 0 mm. The
[evidence tests](../../tests/describe/test_grader_evidence.py) read the
native angle values and the exact endpoints of the shared edge and
check the signs of the raw chart images.

The arris v0.14.0 Rust implementation of `Surface::period` describes the
period as the length after which `eval` repeats and returns binary64 τ.
`Surface::eval` and `Curve::eval` pass the supplied radian values to
`arris_math::real::sin_cos` without cardinal snapping or symbolic angle
decoding. The numbers above use the tag's pinned `libm` 0.2.16 `sincos`.
[Arris ADR-0100](../../../arris/docs/adr/0100-period-translates-reach-the-written-trim.md)
describes floating-point chart translation for trim membership.
[Arris ADR-0136](../../../arris/docs/adr/0136-share-the-axial-join-of-two-cylinder-trims.md)
describes agreement between the spatial generator and the written axial
pcurve to rounding. These sources identify periodic charts and the
intended seam, but give no exact interpretation of native trim images that
would justify replacing a written radian value with a symbolic angle.
Full checking and the shared edge establish incidence within model
precision. Exact agreement of its two trim images needs further evidence.
A proof restricted to a primitive full-turn wall would still leave
subdivisions unproved.

## Axial subdivision evidence

The [axial-subdivision reproducer](../../tests/fixtures/regression/arris-cylinder-axial-subdivision/)
fuses two coaxial cylinders of radius 2 mm over z in [0, 1] and [1, 3] mm.
Full passes on fresh readback with no unchecked rows. One shell keeps
both outward wall patches. They cover separate height intervals and use
the shared world rim at z = 1 mm in opposing directions. An exact proof here needs to establish the common ordered trim image and tile the
cylindrical boundary in height as well as angle. Requiring each wall to
span both caps omits this subdivision.

The [cylinder grade tests](../../tests/describe/test_cylinder_grade.py)
check the undecided result on the original cylinder and both subdivided
reproducers in each argument order. The desired subdivision matches
remain strict expected failures. For cylinder admission, establish exact
trim images at seams and shared edges and prove that the patches tile the wall in both
coordinates, then check every admission control under ADR-0061. The arris
capability is recorded in
[Exact periodic trim images for cylindrical walls](../../../arris/docs/ideas/exact-periodic-cylinder-trim-images.md).
