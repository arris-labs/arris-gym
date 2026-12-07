# ADR-0037: `cq` translate moves the current solid in world coordinates

- Status: accepted
- Date: 2026-11-30

## Context

`Workplane.translate` was the first Gym blocker on 84 upstream-scored
Vision2Code rows across the frozen pilot, matched comparison and expansion.
The two pilot scores use the same translated cylinder against different
targets. The frozen C2 reference programs contain zero `.translate` calls
across 17,900 BenchCAD and 968 CAD-Recode rows. Captured predictions supply
the demand for this form. [Pilot report](../reports/benchcad-vision2code-baseline.md)
· [C2 reference programs](../../tests/fixtures/c2)

In CadQuery 2.3.0, `Workplane.translate` maps the shapes on the current
stack using a world-space vector and passes other entries through.
`Workplane.newObject` copies the drawing plane, links the caller as parent
and shares the pending-wire context. `Workplane.findSolid` can then find
stock in a parent. [Pinned CadQuery source](https://github.com/CadQuery/cadquery/blob/2.3.0/cadquery/cq.py)

## Decision

Admit `Workplane.translate(tuple)` for a positional three-number tuple
on a stack holding a solid. Move that solid by the given displacement
in world coordinates using `Solid.moved`. The child holds the moved solid,
keeps the drawing plane and has the caller as parent. The source branch
retains its original solid. A compound moves as one body under ADR-0016.
Preserve the chain's pending placement, drawing-plane reference and
derived-body metadata. Move the cylindrical seam records and applicable
full-revolve meridian with the body under ADR-0020. Selectors and booleans
on the child use the moved solid. [Pinned arris API](../ARRIS_API.md#solid)

An out-of-form argument or a stack without a solid ends
`unsupported_api` naming the call or context. This applies even if an
ancestor holds stock. Valid numeric tuples go to the kernel, including
zero and non-finite displacements. The body worker checks a returned body.
The kernel's typed refusal passes through verbatim.

## Checked controls

The x86-64 run on 2026-11-30 at `e19de38` used `tools/oracle_run.py`
with CadQuery 2.3.0, cadquery-ocp 7.9.3.0 and Python 3.12.3, and
`arris_gym.run(..., dialect="arris")` with arris 0.12.0 and NumPy 2.3.4.
The two sides met ADR-0005 against the closed forms below. Face and
solid counts matched exactly. The body worker accepted all eight finite
arris controls with genus zero. The oracle also checked the selected-face
control, which probes the CadQuery stack and parent chain.

| Control | Volume | Area | Centroid | Tight bounds, min to max | Faces / solids |
|---|---:|---:|---|---|---:|
| Source `YZ` box | 48 | 88 | (1, 2, 3) | (0, 0, 0) to (2, 4, 6) | 6 / 1 |
| Box translated by (7, −5, 3) | 48 | 88 | (8, −3, 6) | (7, −5, 3) to (9, −1, 9) | 6 / 1 |
| Union of source and moved branches | 96 | 176 | (4.5, −0.5, 4.5) | (0, −5, 0) to (9, 4, 9) | 12 / 2 |
| Two 2-unit cubes at (0, 0, 0) and (4, 0, 0), united and moved by (4, −1, 6) | 16 | 48 | (6, −1, 6) | (3, −2, 5) to (9, 0, 7) | 12 / 2 |
| Pilot cylinder, radius and height 1/2, moved by (1/2, 1/2, 1/2) | π/8 | π | (1/2, 1/2, 3/4) | (0, 0, 1/2) to (1, 1, 1) | 3 / 1 |
| Moved cylinder after chamfering the top rim by 1/8 | 181π/1536 | π(49 + 7√2)/64 | (1/2, 1/2, 4271/5792) | (0, 0, 1/2) to (1, 1, 1) | 4 / 1 |

A `4 × 6 × 2` box centred on the `YZ` drawing plane has world dimensions
`2 × 4 × 6`. The first union sums two of these volumes, so it detects an
accidental move of the source. On the pinned oracle the translated
`YZ` box retained the plane and the pending-wire context and linked
the caller as parent. Translating the source box's selected `>Z` face
put that face's centre at `(8, -3, 9)`, while `findSolid()` still returned
the original box at `(1, 2, 3)`.

On the moved cylinder, `edges(">X")` kept the seam alone on the oracle,
with midpoint `(1, 0.5, 0.75)`. The arris seam had endpoints
`(1, 0.5, 0.5)` and `(1, 0.5, 1)`. The oracle's `edges(">Z")` kept
the top rim with centre `(0.5, 0.5, 1)`. Its chamfer leaves a cylinder
of height 3/8 and a frustum of height 1/8 from radius 1/2 to radius 3/8.
Integrating the disc areas and their first moments gives the volume and
centroid in the table. The two discs, the cylinder wall and the frustum
wall give the area.

The pilot cylinder's oracle STEP data SHA-256 was
`142eb608578631e120fcf1c9af22b3cdb49de6a74faa7cf1659cf079bef5f9c6`.
Its oracle measures were volume `0.39269908169872403`, area
`3.1415926535897922` and centroid
`(0.49999999999999983, 0.5, 0.7500000000000001)`. The arris text dump
gave `ok`, volume `0.39269908169872425`, area `3.1415926535897936`
and centroid `(0.5, 0.5, 0.75)` with one cylindrical face, two planar
faces and no checker violations. The four-view PNG sheets from the arris
body and the imported oracle STEP showed the same cylinder. The measure
checks establish the placement separately because each sheet fits its part
to the frame.

Zero displacement preserved the box's measures on both sides. Its
oracle STEP SHA-256 matched the source's
`2300590bbb59d51b153b525ad095eaae261043edf3c0e230ef366029151bf4e5`,
while the arris body SHA-256 changed. For NaN and either infinity in
the x coordinate, arris gave `arris_refusal`, kind `OpDegenerateError`,
message `degenerate result: translation is not finite` and no entities.
For those same three controls the oracle checker reported `invalid`
in the raw frame with NaN bounds. The oracle report reader classified
each malformed frame as `crash` with message
`the oracle worker delivered a result that is not a valid frame`. The
worker exited normally in all three cases.

## Consequences

- The C2 reference reach is unchanged. Programs returning a translated
  solid can use the new form, including the pilot cylinder. Replaying the
  frozen Vision2Code arms measures which programs reach paired scoring.
- Points, selected faces and edges, pending wires, and other argument
  forms remain deferred. Reach describes declared API forms under ADR-0012.
- A newly built candidate is measured and scored with the existing
  reward version under ADR-0021.

## Alternatives considered

- Adopt CadQuery's broader stack and vector handling. Selected shapes
  would need a moved selection with access to separate ancestor stock.
  The C3 evidence supports the finished-solid tuple form.
- Defer translation until a reference program needs it. This leaves
  the measured Vision2Code first blocker in place.

## Reproduction

From the repository root, create the exact programs for the probes and
run them through the two workers. The oracle environment is set up with
`uv sync --locked --project tools/oracle`.

```sh
uv run --locked python - <<'PY'
from pathlib import Path

root = Path(".scratch/inspect/workplane-translate")
cq_path, arris_path = root / "oracle", root / "arris"
cq_path.mkdir(parents=True, exist_ok=True)
arris_path.mkdir(parents=True, exist_ok=True)
cq_box = 'source = cq.Workplane("YZ", origin=(1, 2, 3)).box(4, 6, 2)\n'
cq_move_box = cq_box + '''moved = source.translate((7, -5, 3))
assert moved.plane == source.plane
assert moved.parent is source
assert moved.ctx is source.ctx
'''
cq_cyl = 'cylinder = cq.Workplane("XY").circle(0.5).extrude(0.5)\n'
cq_move_cyl = cq_cyl + 'moved = cylinder.translate((0.5, 0.5, 0.5))\n'
cq = {
    "box-source": cq_move_box + "result = source\n",
    "box-moved": cq_move_box + "result = moved\n",
    "box-branches": cq_move_box + "result = source.union(moved)\n",
    "cylinder": cq_move_cyl + "result = moved\n",
    "cylinder-rim": cq_move_cyl + '''rim = moved.edges(">Z")
assert rim.size() == 1
position_tolerance = 1e-9
assert all(
    abs(actual - expected) < position_tolerance
    for actual, expected in zip(rim.val().Center().toTuple(), (0.5, 0.5, 1.0), strict=True)
)
result = rim.chamfer(0.125)
''',
    "cylinder-seam": cq_move_cyl + '''seam = moved.edges(">X")
assert seam.size() == 1
assert seam.val().geomType() == "LINE"
assert seam.val().Center().toTuple() == (1.0, 0.5, 0.75)
result = moved
''',
    "compound": '''left = cq.Workplane("XY").box(2, 2, 2)
right = cq.Workplane("XY", origin=(4, 0, 0)).box(2, 2, 2)
result = left.union(right).translate((4, -1, 6))
''',
    "selected-face": cq_box + '''selected = source.faces(">Z")
moved = selected.translate((7, -5, 3))
assert moved.parent is selected
assert moved.val().Center().toTuple() == (8.0, -3.0, 9.0)
result = moved.findSolid()
assert result.Center().toTuple() == (1.0, 2.0, 3.0)
''',
    "zero": cq_box + "result = source.translate((0, 0, 0))\n",
}
arris_box = "source = b.Solid.box((0, 0, 0), (2, 4, 6))\n"
arris_move_box = arris_box + "moved = source.moved((7, -5, 3))\n"
arris_cyl = "cylinder = b.Workplane.XY().circle(0.5).extrude(0.5)\n"
arris_move_cyl = arris_cyl + "moved = cylinder.moved((0.5, 0.5, 0.5))\n"
arris = {
    "box-source": arris_move_box + "result = source\n",
    "box-moved": arris_move_box + "result = moved\n",
    "box-branches": arris_move_box + "result = source.fuse(moved)\n",
    "cylinder": arris_move_cyl + "result = moved\n",
    "cylinder-seam": arris_move_cyl + '''assert len(moved.edges().kind("circle").members) == 2
edge = moved.edges().kind("line").one()
curve = moved.model.curve(edge)
assert (curve.start, curve.end) == ((1, 0.5, 0.5), (1, 0.5, 1))
result = moved
''',
    "cylinder-rim": arris_move_cyl + '''rim = moved.edges().extreme((0, 0, 1))
result = moved.chamfer((rim.one(),), 0.125)
''',
    "compound": '''left = b.Solid.box((-1, -1, -1), (1, 1, 1))
right = b.Solid.box((3, -1, -1), (5, 1, 1))
result = left.fuse(right).moved((4, -1, 6))
''',
    "zero": arris_box + "result = source.moved((0, 0, 0))\n",
}
for slug, value in [("nan", "nan"), ("positive-infinity", "inf"), ("negative-infinity", "-inf")]:
    cq[slug] = cq_box + f'result = source.translate((float("{value}"), 0, 0))\n'
    arris[slug] = arris_box + f'result = source.moved((float("{value}"), 0, 0))\n'
for path, header, sources in [
    (cq_path, "import cadquery as cq", cq),
    (arris_path, "import arris.build as b", arris),
]:
    for slug, source in sources.items():
        (path / f"{slug}.py").write_text(f"{header}\n\n{source}")
PY
uv run --locked tools/oracle_run.py --workers 2 \
  --out .scratch/inspect/workplane-translate/oracle.jsonl \
  .scratch/inspect/workplane-translate/oracle/*.py

uv run --locked python - <<'PY'
from pathlib import Path

from arris_gym import dump_png, dump_text, run

root = Path(".scratch/inspect/workplane-translate")
for path in sorted((root / "arris").glob("*.py")):
    outcome = run(path.read_text(), dialect="arris")
    (root / f"{path.stem}.arris.txt").write_text(dump_text(outcome))
    if path.stem == "cylinder":
        dump_png(outcome, root / "cylinder.arris.png")
PY
```

## Amendment (2026-12-04). List displacements

`Workplane.translate(self, vec: tuple[float, float, float] | list[int] |
list[float], /) -> Workplane` accepts a positional list of three numbers on
the current solid or compound. Both API forms exclude booleans and use
the same world displacement, pending placement and parent link. The
declaration admits the argument kind, and runtime checks the component
count, element types and stack under ADR-0012. A two-number list ends
`unsupported_api` with `Workplane.translate(list with 2 numbers)`.
Nonfinite numbers still reach the wheel and keep its typed refusal
verbatim. Newly supported programs are scored under reward version 1.

On x86-64, arris 0.13.0 and the locked CadQuery 2.3.0 oracle agree
under ADR-0005 on the constructed YZ box moved by `[7, -5, 3]`. It
has volume 48, area 88, centroid `(8, -3, 6)` and bounds
`(7, -5, 3)` to `(9, -1, 9)` with six faces and one solid.
The four-view sheets of the arris result and the imported oracle STEP show
the same box proportions. The reported centroid and bounds check its
placement. In the oracle, `[7, -5]` supplies zero Z displacement. Its box
keeps volume 48 and area 88, with centroid `(8, -3, 3)` and bounds
`(7, -5, 0)` to `(9, -1, 6)`. The Gym boundary stays at three numbers.
The list moves the two-cube compound with both solids intact. In the pending
rectangle control, the cut stays where it was drawn while its stock moves.
[Constructed controls and oracle reports](../../tests/fixtures/translate/)
· [ADR-0005](0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)
· [ADR-0012](0012-reach-is-decided-statically-from-the-subsets-declarations.md)

In the frozen Vision2Code replay, two upstream export errors reach the
translation stack refusal and one reaches `Workplane.rotate(call, num)`.
The local four-worker probes leave at least 4.807 s of program margin,
4.894 s of target margin and 58.676 s of score margin. Both CI architectures
reproduce the full replay with the established deadlines.
[List translation replay](../reports/benchcad-vision2code-workplane-translate-list.md)

```sh
mkdir -p .scratch/inspect/workplane-translate-list
uv run --locked python tools/oracle_run.py --workers 2 \
  --out .scratch/inspect/workplane-translate-list/oracle.jsonl \
  tests/fixtures/translate/{box-moved-list,box-list-zero-z,compound-list,pending-rectangle-list}/program.py
```

## Amendment (2026-12-04). One pending rectangle

A stack holding one plain pending rectangle accepts the same positional
three-number tuple or list. The visible wire moves in world coordinates,
including along the plane normal. The child links its caller and keeps the
drawing plane, the reference plane and the original pending placement.
Only plain `extrude(distance)` consumes the child's pending wire. The
extrusion starts where the rectangle was drawn, combines with stock in
the chain and consumes that wire on its result. Both the source and the
translated branch keep their pending wire for reuse (ADR-0007, ADR-0026).
Other operations on the translated rectangle and its use as a boolean
operand end `unsupported_api`. Explicit `both=` and `taper=` end
`unsupported_api` even when their values match the defaults. Returning
the wire-only stack yields the usual no-solid `runtime` outcome. The
existing solid and compound receivers keep their placement rules.

On the pinned oracle, a 2 × 4 rectangle drawn on XZ has its visible
centre moved to `(7, -5, 3)` while its pending centre remains
`(0, 0, 0)`. CadQuery 2.3.0's `translate` moves the shape on the stack,
`newObject` shares the pending-wire context and `extrude` uses that
context. The translated and untranslated controls have the same STEP
digest. Extrusion by 3 produces a prism with volume 24, area 52, centroid
`(0, -1.5, 0)`, bounds `(-1, -3, -2)` to `(1, 0, 2)`, and six planar
faces on one solid. The arris result agrees under ADR-0005 with no checker
violations.
[CadQuery 2.3.0 source](https://github.com/CadQuery/cadquery/blob/2.3.0/cadquery/cq.py)
· [Oracle controls](../../tests/fixtures/regression/cq-translate-pending-rectangle/)

Zero displacement preserves both placements. NaN, either infinity and a
finite displacement that overflows the sketch origin yield the arris 0.13.0
refusal `OpDegenerateError` with `degenerate result: profile plane is not
finite` at translation. The oracle can place nonfinite coordinates on the
visible wire and still extrude the finite pending wire in the nonfinite
displacement controls. Newly supported programs are scored under reward
version 1 (ADR-0021).

## Amendment (2026-12-07). Positional Vector displacements

`Workplane.translate(self, vec: tuple[float, float, float] | list[int] |
list[float] | Vector, /) -> Workplane` accepts a positional Vector on the
current solid, compound or single plain pending rectangle. A Vector or
its subclass supplies its three stored world-space components. Tuple and
list inputs still require three numbers and exclude booleans. All three
forms keep the drawing plane, source branch, parent link and pending
placement. A subclass is recognized by its actual type, as for
`Solid.translate` in ADR-0042. The declaration admits the runtime
kind `call`. The census already admits this dynamic form under ADR-0012.
An unrelated value whose runtime kind is `call` ends `unsupported_api`
with `Workplane.translate(call)`. Unsupported stacks retain their
existing refusals. Nonfinite coordinates keep the kernel's typed refusal
for the equivalent tuple, including its message and entities. Newly
supported programs are scored under reward version 1.

The locked CadQuery 2.3.0 oracle gives the same STEP digest for each
constructed Vector and tuple pair. Arris 0.13.0 agrees under ADR-0005 on
the YZ box (volume 48), the two-cube compound (volume 16) and the prism
extruded from the XZ rectangle (volume 24). The rectangle's visible wire
moves to `(7, -5, 3)` while its pending wire stays at `(0, 0, 0)`.
Extrusion by 3 has centroid `(0, -1.5, 0)`. The original Matched Bonsai prediction for
`phone_stand_007980_s20260505` and its tuple probe also produce the same
oracle STEP digest. Both have volume 0.15, area 3.7 and two solids.
[Constructed controls and frozen probe evidence](../../tests/fixtures/translate/vector-probe/)
· [ADR-0005](0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)
· [ADR-0012](0012-reach-is-decided-statically-from-the-subsets-declarations.md)
· [ADR-0042](0042-cq-solid-scale-copies-about-the-world-origin.md)
