# Explicit drawing plane controls

`program.py` builds an offset prism on an explicit drawing plane. The supplied
directions give local X = `(0, 1, 0)`, Z = `(3/5, 0, 4/5)` and
Y = `(-4/5, 0, 3/5)`. For local coordinates `(u, v, w)`, the world
point is `(2 - 4v/5 + 3w/5, 3 + u, 5 + 3v/5 + 4w/5)`.
Evaluate the eight corners at u in [0, 4], v in [−4, 2] and w in
[0, 5]. The volume is 4 × 6 × 5 and the area is
2 × (4 × 6 + 4 × 5 + 6 × 5). There are six planar faces on one solid.

The locked oracle is CadQuery 2.3.0 on Open CASCADE 7.9.3.0.
`oracle.json` records this exact program. `oracle-both.json` records
the program with `.extrude(5)` replaced by `.extrude(5, both=True)`.
For native controls, draw the same prism with arris 0.13.0 in the
`arris` dialect using
`Workplane.of(origin, normal, x_axis=xDir).rect(4, 6, center=(2, -1)).extrude(depth, both=both)`
from `arris.build`. The oracle command takes the program and any control
files as arguments.

```sh
uv sync --locked --project tools/oracle
uv run --locked python tools/oracle_run.py --out oracle.jsonl \
  tests/fixtures/regression/cq-explicit-plane/program.py
```

The following exact figures come from the construction. The translated
YZ control uses origin `(-7, 11, 13)`, x direction `(0, 3, 0)` and
normal `(2, 0, 0)`. For the two-sided cases the w interval is [−5, 5]
for either signed depth.

| Placement and extrusion | Volume | Area | Centroid | Tight bounds |
|---|---:|---:|---|---|
| Tilted, +5 | 120 | 148 | (4.3, 5, 6.4) | (0.4, 3, 2.6) to (8.2, 7, 10.2) |
| Tilted, −5 | 120 | 148 | (1.3, 5, 2.4) | (−2.6, 3, −1.4) to (5.2, 7, 6.2) |
| Tilted, ±5 with `both=True` | 240 | 248 | (2.8, 5, 4.4) | (−2.6, 3, −1.4) to (8.2, 7, 10.2) |
| Translated YZ, −5 | 120 | 148 | (−9.5, 13, 12) | (−12, 11, 9) to (−7, 15, 15) |

## Frozen placements

The six blocked predictions' program hashes match the pending rectangle
control. The seven constructions below take their placements from those
predictions. The BenchCAD inputs are CC-BY-4.0.
[Pending rectangle control](../../../../docs/reports/benchcad-vision2code-workplane-translate-pending-rectangles.md)

| Arm and phone-stand ID number | Origin | x direction | Normal | Extrusion |
|---|---|---|---|---|
| Expansion Terra 002633 | (0, 0, 0) | (1, 0, 0) | (0, −1, −0.35) | Both |
| Expansion Terra 004002 | (0.5, 0.07, 0.17) | (1, 0, 0) | (0, −0.8944, 0.4472) | Both |
| Expansion Astra 003032 | (1.78125, 0, 5) | (0, 1, 0) | (0.9420080211588556, 0, −0.33559035753784233) | Both |
| Expansion Astra 004002, stock | (−0.35, 0, 0) | (0, 1, 0) | (1, 0, 0) | +5 |
| Expansion Astra 004002, tongue | (−0.0825, 0, 0) | (0, 1, 0) | (1, 0, 0) | +5 |
| Matched Sol 009177 | (0.27, 0.345, 0) | (0, 1, 0) | (1, 0, 0) | +5 |
| Matched Sol 010322 | (0.5, 0.7546602002503128, 0.20500000000000002) | (1, 0, 0) | (0, −1, 0.36545682102628285) | Both |

Both kernels agree with the closed forms for these seven placements and
the signed controls above under ADR-0005. The native controls produce one
checker-valid solid with six planar faces. Dividing each direction by
its largest absolute component preserves agreement. Across those scaled
controls, an exact positive scaling by powers of two, a rounded
perpendicular pair and the two admitted skew controls below, the largest
relative gaps are 4.74e−16 for volume and 6.88e−16 for area. The largest
centroid gap divided by the bounding-box diagonal is 2.60e−16. The largest
bounds gap is 2.01e−7, consistent with arris's bounding-box padding.

## Direction validation

The tested roundoff boundary for the absolute cosine of the angle
between the directions is `2**-49` (about 1.776e−15), eight times the
binary64 spacing at 1.
Independent maximum-component scaling bounds each scaled direction's
squared length between one and three. The cosine cutoff allows roundoff
from the component divisions, products, sum and final normalization.
The decimal pair `(0.1, 0.2, 0.3)` and `(0.2, 0.2, -0.2)` is
perpendicular as written and gives a residual below 6e−17 in the
unit-direction dot product. The frozen placements all have a zero dot
product.

With x direction `(1, 0, s)` and normal `(0, 0, 1)`, the two kernels
agree on the prism when s is at the cutoff or its immediate floating-point
neighbors on either side. They also agree on the prism for s = 0.125.
For that probe the oracle reports `xDir.z = 0.12403473458920847`, while
its local-to-world transform projects X into the plane. The subset admits
the cutoff inclusively and treats additional skew of either sign as a
value error.

| Probe using the tilted control as a base | Oracle | Native arris 0.13.0 |
|---|---|---|
| Zero x direction or normal | `runtime`, `xDir should be non null` or `normal should be non null` | `SketchError`, `direction (0, 0, 0) has no length` |
| Parallel or antiparallel directions | `runtime`, `gp_Vec::Normalized() - vector has zero norm` | `SketchError`, `direction (0, 0, 0) has no length` |
| NaN or infinity in origin, x direction or normal | `runtime`, `Cannot build face(s): wires not planar` | Nonfinite direction raises `SketchError`. Nonfinite origin reaches `OpDegenerateError` on extrusion |
| X = `(0, 2**-538, 0)`, or Z = `(2**512, 0, 2**511)` | `runtime` from zero or overflowed norm | Raw `SketchError`. Supplying max-scaled directions gives the closed form |
| Z = `(2**-537, 0, 1.5 * 2**-537)` | `ok`, volume about 3.92% below the closed form | Raw and max-scaled directions give the closed form |
| X = `(0, m, 0)`, Z = `(0.75 * M, 0, M)`, or X = `(0, M, 0)`, Z = `(3*m, 0, 4*m)`, where m = `math.ulp(0.0)` and M = `sys.float_info.max` | `runtime` in direction normalization | Raw `SketchError`. Both max-scaled prisms have the original tilted control's measures |
| Origin = `(sys.float_info.max, 3, 5)` | `runtime`, `Cannot build face(s): wires not planar` | `OpProfileError` from the extrusion, after the drawing plane is built |

Zero directions, nonfinite components and skew beyond the cutoff are
constructor value errors with status `runtime`. Wrong tuple lengths,
objects that [imitate a tuple](../cq-plane-class-named-tuple/) and
[nonnumeric members](../cq-plane-class-named-num/) are unsupported API
forms. An origin can be finite while its translated geometry exceeds
the kernel's numeric range.
Refusals from the native drawing plane or a subsequent operation keep
the kernel's original type and words.

`tests/test_cq_explicit_plane.py` checks the prism and two-sided extrusion
against the recorded oracle reports and closed forms, exercises the
validation boundary, and generates independent branches on one frozen
plane. [ADR-0044](../../../../docs/adr/0044-cq-plane-sets-an-explicit-drawing-plane.md)
