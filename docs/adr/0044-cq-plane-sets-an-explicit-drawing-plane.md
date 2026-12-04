# ADR-0044 — `cq.Plane` sets an explicit drawing plane

- Status: accepted
- Date: 2026-12-04
- Extends [ADR-0007](0007-a-cq-workplane-is-a-frozen-stack-over-arris-build.md),
  [ADR-0012](0012-reach-is-decided-statically-from-the-subsets-declarations.md)
  and [ADR-0042](0042-cq-solid-scale-copies-about-the-world-origin.md).

## Context

Six upstream-scored Vision2Code phone-stand predictions first stop at
`cq.Plane`. They use seven drawing placements, including translated YZ
and tilted planes, and extrude in one or both directions. The locked
CadQuery 2.3.0 oracle takes an explicit plane in `Workplane.__init__` and
starts each workplane with a fresh drawing context. The pinned arris
wheel already builds the same frame through `Workplane.of`.
[Controls](../../tests/fixtures/regression/cq-explicit-plane/) ·
[Pinned wheel API](../ARRIS_API.md#workplane)

## Decision

The caller API and the CadQuery dialect export
`cq.Plane(*, origin, xDir, normal)`. Each argument is a required keyword
and takes a tuple of three finite real numbers. `xDir` and `normal` must
be nonzero and perpendicular within the roundoff boundary. Divide each
direction by its largest absolute component before computing the cosine
and before passing it to `arris.build.Workplane.of` with `x_axis=xDir`.
The scaled direction has squared length between one and three. Admit
`abs(cos(angle)) <= 2**-49`, eight times the binary64 spacing at one,
to allow the rounding of the component divisions, products, sum and
normalization.

The frozen plane holds the world origin and right-handed local axes.
Local +Z follows the normal, +X follows the supplied x direction within
the admitted roundoff, and +Y follows Z × X. Passing the plane as the
sole argument to `cq.Workplane` starts with an empty stack, no parent and
a fresh drawing context. The same plane can start several independent
workplanes.

The constructors share the declarations used for static reach. The
`Plane` constructor declares three required tuple-valued keywords.
`Workplane` declares the positional `Plane` form separately from the
string form with optional `origin` and the keyword-only `obj=Solid` form.
The `Plane` runtime kind covers a `Plane` value and its subclasses.
Static `name`, `expr` and `call` may represent any declared runtime kind.
For example, static reach admits a name with an `origin` keyword through
the string form, and runtime rejects the call if the name holds a plane.

Unsupported argument kinds, tuple lengths, nonnumeric members, count
and keywords raise `UnsupportedApi`. So do `Plane.named` and other
public plane methods. Nonfinite numeric values, integers outside the
finite float range, zero directions and cosine magnitudes above the
boundary raise `ValueError` and end `runtime`. Any failure from the
kernel keeps its kind and words.

## Measured controls

The tilted prism and its two-sided counterpart agree with the recorded
CadQuery 2.3.0 oracle under ADR-0005. The one-sided case gives volume
120, area 148 and centroid `(4.3, 5, 6.4)`. The two-sided case gives
volume 240, area 248 and centroid `(2.8, 5, 4.4)`. Each has six planar
faces on one checker-valid solid. The validation controls agree with
the closed form when the directions are scaled from the smallest
positive float up to the largest finite float. The subset includes the
roundoff boundary and refuses skew on either side outside it.
The translated YZ control, negative and negative two-sided tilted
controls, and all seven frozen placements also agree under ADR-0005.
[Fixtures and oracle reports](../../tests/fixtures/regression/cq-explicit-plane/) ·
[ADR-0005](0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)

A tool drawn on a second workplane on the same plane cuts the two-sided
prism. Both workers give volume 200 and area 320, with one solid, ten
planar faces and unchanged bounds.
[Cut fixture and oracle report](../../tests/fixtures/cq/ok-explicit-plane-cut/)

## Consequences

The existing sketch, extrusion and cut paths operate on the explicit
drawing placement. Newly executable candidates receive geometry-based
scores under reward version 1. The frozen upstream programs remain
the inputs to the replay.
