# ADR-0041: `cq` val reads the current solid and bounds are in world coordinates

- Status: accepted
- Date: 2026-12-01
- Extends ADR-0015, ADR-0016 and ADR-0039.

## Context

`Workplane.val()` is the first blocker on 16 upstream-scored records in
the frozen Vision2Code cleanup replay. Nine are in matched Sol, two in
matched Astra and five in expansion Astra. Two matched Sol predictions
center their part at `(0.5, 0.5, 0.5)` using bounds read from `val()`
and the existing `Workplane.translate()`. The others also need
standalone shape transformations.
[Cleanup replay](../reports/benchcad-vision2code-workplane-clean.md)

CadQuery 2.3.0's `Workplane.val` in `cadquery/cq.py` returns the first
stack object, with a plane-origin fallback for an empty stack.
`Shape.BoundingBox` in `cadquery/occ_impl/shapes.py` delegates to
`BoundBox._fromTopoDS` in `cadquery/occ_impl/geom.py`. The latter
uses Open CASCADE's optimal bounding-box query by default.

## Decision

Declare one zero-argument form each for `Workplane.val(self) -> Solid`
and `Solid.BoundingBox(self) -> BoundBox`. `val()` reads the first
object on the current stack when it is a solid or a compound held
as one value. Wrap its existing arris solid and seam records in
`cq.Solid`. An empty stack or one holding points, wires, a sketch,
faces or edges raises `UnsupportedApi` with
`Workplane.val on a stack without a solid`, including when the parent
chain holds stock. Arguments are refused by the subset declaration.
[ADR-0012](0012-reach-is-decided-statically-from-the-subsets-declarations.md) ·
[ADR-0016](0016-a-cq-compound-is-one-solid-whose-body-holds-a-shell-per-piece.md)

`BoundingBox()` uses the pinned wheel's `Model.tight_bounds` in the
program worker. The world-space `cq.BoundBox` exposes the read-only
coordinates `xmin`, `ymin`, `zmin`, `xmax`, `ymax`, `zmax`, their
differences `xlen`, `ylen`, `zlen`, and the midpoint as `center: Vector`.
Direct construction, other public members and explicit tolerances are
outside the subset. The query also applies to the cylinder factory's
values. Compare bounds to the locked oracle using ADR-0005's absolute
tolerance of `1e-6`.
[Pinned arris API](../ARRIS_API.md#model) ·
[ADR-0005](0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)

The wrapper can be the selected program result or a tool for
`Workplane.cut`. Carry its seam records into the cut. For a selected
result, use the body and measures policy of the source Workplane.
The wrapper's origin distinguishes it from a factory cylinder, whose
selected result uses tight bounds under ADR-0039. The last
`show_object` argument, then `result`, then `r` win by presence.
The census follows `val()` from a `Workplane` to a `Solid`, including
when assigned to a name.
[ADR-0015](0015-a-cq-result-is-the-last-shown-value-then-result-then-r.md) ·
[ADR-0039](0039-cq-solid-cylinders-are-placed-in-world-coordinates.md)

## Measured controls

The x86-64 control run used Python 3.12.3, CadQuery 2.3.0 and
cadquery-ocp 7.9.3.0 in the oracle and arris 0.12.0 in Gym.

| Construction | Value from the oracle's `val()` | World bounds |
| --- | --- | --- |
| Placed 2 × 4 × 6 box | `Solid`, one solid, volume 48 | `(4, -5, -1)` to `(6, -1, 5)` |
| Disjoint unit cubes at X = 0 and X = 3 | `Compound`, two solids, volume 2 within rounding | `(0, 0, 0)` to `(4, 1, 1)` |
| Cylindrical stock with an offset through cut | `Compound`, one solid | `(-4, -7, 1)` to `(5, 3, 3)` |
| Point above a stock box | `Vector(1, 2, 3)` | — |

The curved cut's extremum at X = 5 is the pair of intersections of
the two circles. Its largest bounds coordinate difference between
the wheel and the oracle's `BoundingBox()` was `2.67e-15`.
[Constructed controls](../../tests/fixtures/workplane-val/)

Both matched Sol prefixes agree in volume, area, centroid and bounds
under ADR-0005, before and after placement. For both, the oracle's
`BoundingBox()` corners and the wheel's tight bounds are bit-equal
before placement. The translation vectors computed from those corners
are bit-equal. The largest translated tight-bounds coordinate
difference is `5.56e-17`. The kernels agree on one solid. Arris
retains split faces from the repeated fuses, giving 74 versus 12 faces
and 22 versus 8 faces. Four-view renders of the curved cut and the two
placed knobs show the same profiles, bores and bosses in both kernels.

| Matched Sol official record ID | Translation |
| --- | --- |
| `lobed_knob_007888_s20260505` | `(0.48895203710450263, 0.5004505061443978, 0.368)` |
| `lobed_knob_008970_s20260505` | `(0.44396551724137934, 0.5107758620689655, 0.36637931034482757)` |

The isolated Gym probe supplied only solid selection and tight bounds to
the 16 predictions. Two programs reached `ok`, ten first reached
`Solid.scale` and four first reached `Solid.translate`. The measurements
and per-record program hashes are part of the fixture evidence.
[Bounds and placement measurements](../../tests/fixtures/workplane-val/bounds-controls.json) ·
[Affected arm records](../../tests/fixtures/workplane-val/vision2code.jsonl)

## Consequences

The frozen replay verifies paired scores on the two completed predictions
and counts the useful pairs. Other stack values,
`vals()`, standalone scaling and translation, and `Workplane(obj=...)`
are outside this decision.

## Alternatives considered

- Defer bounds. Both bounds-driven Workplane translations would stop at
  the query even with solid selection available.
- Use `Model.bounds` for the query. It gives conservative, padded bounds
  and can overestimate an oblique cylinder by more than the agreement
  tolerance, as measured in ADR-0039.
