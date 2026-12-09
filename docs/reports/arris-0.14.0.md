# arris 0.14.0 replay

## Pre-pin controls

The x86-64 control used Python 3.12.3, the repository's 0.13.0 environment,
and a separate Python 3.12.13 environment synced from the same lock before
replacing arris with the published 0.14.0 wheel. Both used NumPy 2.3.4.
Each row used Gym's 5 s deadline for execution and body validation.
All five 0.13.0 regression cases reproduced their strict xfails. On
0.14.0, each passed its existing closed-form assertions in five distinct
executions. The initial local probe took at most 1.12 s per candidate,
including the Luna prefix. The two-architecture timing work uses separate
controls. [arris 0.14.0 release notes](https://github.com/arris-labs/arris/blob/v0.14.0/CHANGELOG.md)

| Control | arris 0.13.0 | arris 0.14.0 |
|---|---|---|
| [Cylinder with a transverse bore](../../tests/fixtures/regression/cq-cross-hole-bounds/) | `ok`, Y bounds extend past the stock by 0.00122888 | `ok`, excess falls to 2.03e−7 |
| [Axis norm underflow](../../tests/fixtures/regression/arris-rotate-axis-norm-underflow/) | `arris_refusal`, `OpDegenerateError` | `ok`, correct quarter-turn |
| [Axis norm overflow](../../tests/fixtures/regression/arris-rotate-axis-norm-overflow/) | `ok`, box stays in its original orientation | `ok`, correct quarter-turn |
| [Subnormal squared axis norm](../../tests/fixtures/regression/arris-rotate-axis-norm-subnormal/) | `checker_fail`, edge, vertex and pcurve violations | `ok`, correct quarter-turn |
| [Scale provenance lookup](../../tests/fixtures/regression/arris-scale-provenance-lookup/) | `runtime`, the bulk map and point lookups disagree for nine edges and eight vertices | `ok`, all edge and vertex lookups agree with the bulk map |

The axis cases all rotate the same box. The expected volume is 48 and
area is 88 for both orientations. Checked bodies have six planar faces,
one shell and one solid. In the following table, recurring bounds are
shown to nine decimal places and axes are ordered XYZ.

| Control and wheel | Volume | Area | Centroid | Lower bounds | Upper bounds |
|---|---:|---:|---|---|---|
| Transverse bore, 0.13.0 | 22.01588786030525 | 61.049775010697424 | (1.69e−10, −1.71e−16, 1) | (−2.000000200, −2.001228879, −0.000000200) | (2.000000200, 2.001228879, 2.000000200) |
| Transverse bore, 0.14.0 | 22.015887866282537 | 61.04977497483367 | (−8.92e−13, −1.31e−16, 1) | (−2.000000200, −2.000000203, −0.000000200) | (2.000000200, 2.000000203, 2.000000200) |
| Overflow axis, 0.13.0 | 48.00000000000001 | 88.00000000000004 | (3, 5, 7) | (1.999999800, 2.999999800, 3.999999800) | (4.000000200, 7.000000200, 10.000000200) |
| All three axes, 0.14.0 | 48 | 88.00000000000004 | (−5, 3, 7) | (−7.000000200, 1.999999800, 3.999999800) | (−2.999999800, 4.000000200, 10.000000200) |
| Scale provenance, 0.14.0 | 7.999999999999999 | 24.000000000000007 | (1, 1, 1) | (−0.000000400, −0.000000400, −0.000000400) | (2.000000400, 2.000000400, 2.000000400) |

The transverse bore has two cylindrical and two planar faces, one shell,
one solid and genus 1 on both wheels. Its body digest stays
`c4a1f18ed191251d6ab52193a6b0906cb0533def5a46c1fdb7a48ff4075a426c`.
The physical Y extrema are ±2, reached on uncut stock above or below the
bore. The 0.14.0 volume and area are within 1.5e−11 and 2.6e−11,
respectively, of the fixture's independent integrals. The fixture's oracle
report also has small volume, area and centroid errors against those
integrals. On 0.13.0, the underflow, subnormal and provenance cases ended
before they produced checked measures.

The API generated from the installed wheels differs only by the optional
keyword-only `section_parameters` on
`Model.loft` and `Sketch.loft`. Gym's two-section ruled draft and
two-section smooth Workplane loft both omit the keyword.
[Draft call](../../src/arris_gym/cq/_draft.py) ·
[Workplane call](../../src/arris_gym/cq/_workplane.py)

## Three-section Luna prefix

These checks use the first three outer circles of the frozen Matched
Luna prediction for `venturi_tube_002867_s20260505` (BenchCAD CC-BY-4.0,
prediction under OpenAI API terms). The reduced arris program is:

```python
from arris.build import Sketch, Workplane

sections = (
    ((-0.43, -0.07, 0), (0.75, -0.18, 0), 0.105),
    ((-0.3994860799999999, -0.07570496, 0), (0.775344, -0.106272, 0), 0.105),
    ((-0.25137056, -0.06995072000000001, 0), (0.863256, 0.149472, 0), 0.075),
)

profiles = [
    Workplane.of(origin, normal, x_axis=(-normal[1], normal[0], 0)).circle(radius)
    for origin, normal, radius in sections
]
result = Sketch.loft(profiles, kind="smooth")
```

The locked CadQuery 2.3.0 and OCP 7.9.3.0 oracle workers use
`cq.Workplane(cq.Plane(origin=origin, normal=normal)).circle(radius).val()`
for each section and `cq.Solid.makeLoft(wires)` for the loft. This
reproduced the recorded STEP data digest
`2cf21e9854d05f5798b35b6b6fc7083a558691f72737f1224783513c76528613`.
The default arris bodies shared digest
`a34bb5641960dda0d8eee5127eb61487f202a94ce485372f46d90d0493f6ca69`
and identical measures. The explicit-parameter body digest is
`8311e3ed7fbb5359f61fd14ad79ee374e3d08241d488847d1b9b45c7dc5100d8`.
All runs were `ok` with three faces and one solid.
[Deferred CadQuery admission](../ideas/solid-makeloft-luna-venturi.md)

| Loft | Volume | Area | Centroid (XYZ) |
|---|---:|---:|---|
| Oracle | 0.005282361577924689 | 0.1632128206476805 | (−0.349999299968078, −0.0825658487199235, 3.29e−17) |
| Default, both wheels | 0.005306557681738822 | 0.16354284063617336 | (−0.349829701007760, −0.0828008914250598, −8.52e−19) |
| Explicit, 0.14.0 | 0.005282362830290307 | 0.16321282109026655 | (−0.349999512584927, −0.0825695114490767, −2.34e−18) |

| Loft | Lower bounds (XYZ) | Upper bounds (XYZ) |
|---|---|---|
| Oracle | (−0.454504259677, −0.182127419777, −0.105271815346) | (−0.238574673864, 0.032100766708, 0.105271815346) |
| Default, both wheels | (−0.454504360010, −0.202402490596, −0.107999572008) | (−0.238574573690, 0.032100866708, 0.107999572008) |
| Explicit, 0.14.0 | (−0.454504360010, −0.201717784363, −0.108139831056) | (−0.238574573690, 0.032100866708, 0.108139831056) |

### Oracle section parameter

The oracle STEP side surface (`#40`) is an unweighted Bézier patch of
degree 12 around the ring and degree 2 along the loft. Its first row,
`#41`, `#42`, `#43`, is the seam from the first to the last section.
The endpoints are on the input circles' positive X axes in their drawing
frames. Let `d0`, `d1` and `d2` be the three poles' signed distances from
the middle drawing plane. The unique root in (0, 1) of
`d0*(1-t)**2 + 2*d1*t*(1-t) + d2*t**2` is `0.17308586586083582`.
At that parameter, the other Bézier pole rows locate the same plane within
2.8e−13. The seam agrees with the exact middle circle's positive X point
within 2.0e−14. Sampling the transverse polynomial in 2,001 evenly spaced
positions gives a maximum middle-circle radius error of 1.45e−8.

Passing `section_parameters=(0.0, 0.17308586586083582, 1.0)` to the reduced
arris program drops the relative volume gap from 0.00456 to 2.37e−7, the
relative area gap from 0.00202 to 2.71e−9 and the centroid distance over
the box diagonal from 7.84e−4 to 9.92e−6. Gym's recorded box, from
`Model.bounds`, still exceeds the oracle box by up to 0.0195904.

A separate `Model.tight_bounds` query on the 0.14.0 checked body bytes
reports lower Y of −0.182434540832 and upper Z of 0.105249926820 with
default parameters. Its largest box difference from the oracle is
0.000307121. With explicit parameters those coordinates reach
−0.182127325843 and 0.105271729686, and the maximum difference is about
1.00e−7 across all six coordinates. The explicit parameter resolves the
tight box within the ADR-0005 bounds tolerance. The volume, area and
centroid still exceed their agreement thresholds even with that box, and
`Solid.makeLoft` stays deferred.
[ADR-0005](../adr/0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)
