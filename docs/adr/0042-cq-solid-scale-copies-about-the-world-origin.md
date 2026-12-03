# ADR-0042 — `cq` solid scale copies about the world origin

- Status: accepted
- Date: 2026-12-03
- Extends ADR-0012, ADR-0037, ADR-0039 and ADR-0041.

## Context

Ten upstream-scored Vision2Code records first reach `Solid.scale` and
four first reach `Solid.translate` and scale later. All 14 place their
parts in a unit cube. The same-pin baseline uses arris 0.13.0.
[Pin report](../reports/arris-0.13.0.md) ·
[Val replay](../reports/benchcad-vision2code-workplane-val.md)

CadQuery 2.3.0's `Shape.scale` and `Shape.translate` in
`cadquery/occ_impl/shapes.py` return copies using Open CASCADE
transforms. The scale pivot is the world origin. `Vector.__neg__` in
`cadquery/occ_impl/geom.py` negates the components. The default plane
in `Workplane.__init__` in `cadquery/cq.py` is world XY, and
`obj` seeds the new stack.

## Decision

`Solid.scale(self, factor: float, /) -> Solid` takes one positional
`int` or `float` in the existing `num` runtime kind. Booleans and other runtime
kinds, keywords and extra arguments raise `UnsupportedApi`.
For a positive finite factor `s`, scale maps each world point `p`
to `s × p`. A successful call returns a new solid or compound, even
at factor one. The source remains usable. Use
`solid.apply(solid.model.scale_body(solid.body, factor))` to retain
the native provenance map and follow face tags.
[Pinned wheel API](../ARRIS_API.md#model) ·
[Arris ADR-0119](../../../arris/docs/adr/0119-uniform-body-scale.md)

Delegate validation of numeric values to the wheel. Zero, negative and
nonfinite floats raise the wheel's `OpDegenerateError`. A finite positive
factor can also exceed the model's precision or tolerance cap. Keep the
kernel's kind, message and entities verbatim for each refusal. A Python
integer whose conversion to the wheel's float overflows ends `runtime`
with `OverflowError`. Convert once using the wheel's rules and pass
that float to both the kernel and the seam transform. The conversion
reads the stored value of a float subclass and uses Python's float
conversion for an integer subclass.

`Solid.translate(self, vec: tuple[float, float, float] | Vector, /)
-> Solid` takes a three-number tuple or a `cq.Vector`, including vector
subclasses, and uses `arris.build.Solid.moved` in world coordinates.
`Vector.__neg__`
returns a new frozen value with its three components negated.
`Workplane.translate` retained its tuple API form in this decision.
The 2026-12-04 amendment to ADR-0037 also admits three-number lists.
[ADR-0037](0037-cq-translate-moves-the-current-solid-in-world-coordinates.md)

Transform each known cylindrical seam record with the body. Under scale,
multiply the point and radius by the factor and keep the unit axis and
side. Under translation, displace the point by the same world vector.
An unknown seam remains unknown. Using the transformed shape as a
tool carries those records into `Workplane.cut`. Selected standalone
results keep their source's bounds policy under ADR-0039 and ADR-0041.
`Solid.BoundingBox` continues to use tight world bounds on its own body.
[ADR-0020](0020-a-cq-edge-selection-ranks-edges-by-their-centre-of-mass-and-a-blend-passes-over-seams-in-one-call.md) ·
[ADR-0039](0039-cq-solid-cylinders-are-placed-in-world-coordinates.md) ·
[ADR-0041](0041-cq-val-reads-the-current-solid-and-bounds-are-in-world-coordinates.md)

The keyword-only `Workplane(obj=solid)` starts at the world origin
on the XY plane with the supplied solid or compound and its seam
records on the stack. It accepts `Solid` subclasses and starts with
a fresh drawing context. The named-plane form retains its optional
`origin`. The two are separate
subset declarations. `cq.CensusForm.required_keywords` is a
keyword-only tuple with default `()`. The object form requires `obj`.
A bare call, a non-solid `obj` or `obj` combined with plane or origin
raises `UnsupportedApi`. Runtime checks validate the objects behind
dynamic arguments. The census retains the `Solid` receiver through
both transforms and uses the existing dynamic-kind rule for names,
expressions and calls.
[ADR-0007](0007-a-cq-workplane-is-a-frozen-stack-over-arris-build.md) ·
[ADR-0012](0012-reach-is-decided-statically-from-the-subsets-declarations.md)

## Measured controls

On x86-64, arris 0.13.0 and the locked CadQuery 2.3.0 oracle agree
under ADR-0005 on the constructed box, identity copy, annulus, sealed
cavity, disjoint cubes, cut and wrapped placement. The placed box
returns volume 384, area 352, centroid `(10, -6, 4)` and tight bounds
`(8, -10, -2)` to `(12, -2, 10)`. Its source keeps volume 48 and
centroid `(5, -3, 2)`. The annulus has area `6π` and volume `9π/8`.
The cavity keeps two shells and one solid. The cubes keep two solids
and volume 16. The scaled tool leaves volume `256 − 4π` and genus
one. The off-axis cylinder scaled from radius 0.5 to 1 has its
negative-X seam at X = −0.5. Both workers select the seam and refuse
the chamfer with their existing seam-only message. In the native
control, keeping the old records or clearing them makes the selector
refuse before chamfer. A further displacement of `(0.25, -0.5, 0)`
moves that seam to X = −0.25. Both workers still select it, whereas
keeping the pre-translation point makes the native selector refuse.
[Constructed controls and oracle reports](../../tests/fixtures/solid-scale/) ·
[ADR-0005](0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)

The placed box copies at factors 1 and 2 have one modified source handle
per resulting body, shell, face, edge and vertex in the bulk map.
Source bytes and face tags remain unchanged. The wheel's point lookup
`Provenance.modified_from` misses some edge and vertex records when
called with enumerated body handles. The same lookups fail after rigid
translation. The strict arris regression tracks this independently
of the `cq` lift, which carries the bulk provenance and uses face tags.
[Regression](../../tests/fixtures/regression/arris-scale-provenance-lookup/) ·
[Consumer finding](../../../arris/docs/ideas/provenance-lookup-on-enumerated-edges-and-vertices.md)

| Factor on the placed box | arris 0.13.0 | Locked oracle |
| --- | --- | --- |
| `1` | `ok`, independent copy | `ok`, independent copy |
| `0` | `OpDegenerateError`, factor must be positive | `runtime`, construction error |
| `-2` | `OpDegenerateError`, factor must be positive | `ok`, orientation-reversing transform |
| `+inf`, `-inf` | `OpDegenerateError`, factor is not finite | `runtime`, domain error |
| `nan` | `OpDegenerateError`, factor is not finite | `timeout` at 30 s |
| `1e308`, `1e-300` | `OpDegenerateError`, image unrepresentable | `runtime`, domain error and `invalid`, respectively |
| `1e6` | `OpToleranceError` on `+e0` | `ok` |
| `10**400` | `runtime`, float conversion overflow | `runtime`, argument conversion failure |

[Factor programs and recorded reports](../../tests/fixtures/solid-scale/factors.json)

All 14 frozen predictions reach `ok` on the instrumented native and
oracle paths before scale, after scale and after final placement.
Every stage agrees on solid count, volume, area, centroid and bounds
under ADR-0005. Five records already differ in face count before
scale. The largest difference is 54, and the face counts on either
side remain constant through scaling and placement. Four-view renders
of the annulus, wrapped phone stand and one knob show matching
profiles, bores and placement. The numerical comparisons decide
acceptance. The engineering probe runs without scoring.
[Frozen stage reports](../../tests/fixtures/solid-scale/vision2code.jsonl)

## Consequences

The live replay must measure the paired scores and useful pairs after
the forms land. The recorded upstream grades and reward version 1 apply
to the new candidates. C1 and C2 continue to run against the same
inputs and oracle reports.

## Alternatives considered

- Defer scaling until more programs use it. The measured 14 records all
  need the transform, and the pinned wheel supplies it.
- Reimport a STEP body in scaled units. The native operation returns
  a checked B-Rep with direct provenance and source reuse.
