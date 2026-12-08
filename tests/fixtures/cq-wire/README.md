# Standalone polygon wire and placed box controls

The frozen Matched Astra `phone_stand_000985_s20260505` and Matched Luna
`phone_stand_007788_s20260505` programs reached `unsupported_api` at
`cq.Wire` in the introducing checkout's `vision2code.py replay
--record-id` runs. Both predictions
and both full target files match the SHA-256 values in their archived
grades. BenchCAD revision `5919f578ab09ec283603a082fab07c7639ab56eb`
supplies the targets under CC-BY-4.0. OpenAI API terms apply to the
frozen predictions and their edited Workplane controls.
[Matched capture and attribution](../benchcad-vision2code/matched/) ·
[Stage reports, hashes and grades](stages.jsonl)

The first edit draws and closes the XZ outline and extrudes in the
signed direction of the XZ workplane. Astra builds its prism, then
reaches `Solid.makeBox`. Luna builds its first panel, then reaches
`Solid.rotate`. Luna's first panel has trapezoidal area
`(0.865 + 0.545) × 0.96 / 2` and a thickness of `0.018`, giving volume
`0.0121824`. Astra's outline has shoelace area `0.09638335` and a
thickness of `0.77`, giving prism volume `0.0742151795`.

The live factory reproduces both original prism prefixes against those
locked oracle measures. The complete Luna original reached
`unsupported_api` at `Solid.rotate` in the archived replay. The live
test compares both complete programs with their locked oracle reports.
[Standalone rotation](../solid-rotate/)

The complete Astra control uses three uncentered XY Workplane boxes and
keeps all three cuts and cleanup. The complete Luna control wraps the
panels in Workplanes for rotation and takes their solids before the
original fuse. Each edited complete program gives one checked solid.
Their volumes, areas, centroids and bounds agree with the corresponding
originals in the locked oracle under ADR-0005.
[Edited Astra](astra-workplane.py) · [Edited Luna](luna-workplane.py) ·
[Agreement tolerance](../../../docs/adr/0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)

| Frozen program | Oracle faces | Oracle volume | Upstream voxel IoU at 64 | Edited Gym voxel IoU at 64 | Edited Gym reward |
|---|---:|---:|---:|---:|---:|
| Astra | 25 | 0.06839770486842106 | 0.0373 | 0.0372557928214448 | 0.19153830742143374 |
| Luna | 14 | 0.024363246022858488 | 0 | 0 | 0.20218979850253974 |

The edited Astra scores exact IoU zero in world coordinates. The edited
Luna scores exact IoU `1.876292898954676e-7`. The stage reports keep the
scores under reward version 1 and the original program and target hashes
for each row. The original programs stay frozen in the Matched archive.

## Polygon and displacement controls

The live [rectangle](rectangle-prism/) and [concave](concave-prism/)
fixtures check the closed forms below under ADR-0005. The rectangle reuses
one wire for both directions after clearing the source vertex list.

The [bare wire fixture](bare-wire/) uses a straight-through collinear
corner and selects the wire as the program result. The selection returns
the existing non-solid `runtime` outcome after construction succeeds.

[Recorded oracle and native rows](boundaries.jsonl) cover the programs
defined in [boundaries.py](boundaries.py). The `make-polygon` rows
select the produced wire for measurement. The NaN and infinity cases
instead build a unit cube after the wire call to determine whether
construction returns. The matching `extrude` rows attempt a prism from
the same input. The `native-extrude` rows project onto XZ using the
pinned wheel in a separate Gym worker.

| Vertex data | Oracle wire construction | Oracle extrusion |
|---|---|---|
| Open rectangle | ok | invalid |
| One corner | runtime | same construction failure |
| Two distinct corners | ok | ok, zero volume |
| Consecutive repeat | ok | ok, rectangle after removing the repeat |
| Nonconsecutive repeat | ok | ok, volume 12 |
| Straight-through collinear corner | ok | ok, seven faces |
| Entirely collinear | ok | ok, zero volume |
| Self-crossing with either zero or nonzero signed area | ok | invalid |
| Varying Y | ok | runtime, wires not planar |
| NaN vertex | returns | runtime, wires not planar |
| Infinite vertex | returns | ok, triangle of volume 12 |

A 3-by-4 rectangle displaced by distance 2 has volume `3 × 4 × 2 = 24`
and area `2 × (3 × 4 + 3 × 2 + 4 × 2) = 52`. From Y=5 the occupied Y
interval is [3,5] for displacement −2 and [5,7] for +2, with centroids
(1.5,4,2) and (1.5,6,2). Reversing the vertices leaves the negative prism
unchanged. Adding a straight-through corner leaves the region unchanged and
splits a side face. The concave outline is a 3-by-1 rectangle plus a
1-by-3 rectangle. Its area is 6, perimeter 14 and centroid in XZ
is (1,1.5). The prism has volume 12, area 40, centroid (1,4,1.5) and
bounds from (0,3,0) to (3,5,4).

The oracle raises on zero displacement, length `1e-7` and infinity.
The attempt with a NaN displacement reaches the five-second deadline.
The pinned wheel refuses a `1e-7` displacement for having no thickness.

## Placed box controls

The live [placed box fixture](placed-box/) checks the closed form below
under ADR-0005 and queries both world corners through `BoundingBox()`.

The 2-by-3-by-4 box beginning at (−3,5,7) has volume 24, area 52,
centroid (−2,6.5,9), and opposite corner (−1,8,11). The oracle rejects
zero, negative and positive dimensions at or below `1e-7` in the
length probes. At the origin, the next binary64 value above `1e-7`
passes with six faces. The native checker rejects four side faces
there. NaN and infinite dimensions produce invalid boxes in the
oracle. An infinite corner leaves that worker without a valid frame.
[Boundary rows](boundaries.jsonl) ·
[Thin native box regression](../regression/arris-box-oracle-minimum/)

With the placed box factory, the original Astra prediction runs all three
cuts and cleanup. The replay verifies its complete program and target
against the archived hashes and gives one solid with 25 faces. Its volume
is `0.06839770486842105`. Its volume, area, centroid and bounds agree with
the locked oracle for the original under ADR-0005. Its exact IoU is zero,
its normalized voxel IoU at 64 is `0.0372557928214448`, and its reward is
`0.19153830249269554` under reward version 1.

The original and the edited Workplane control both tessellate to 88
triangles. Their triangle coordinates and order differ, which changes
seeded surface sampling. The surface term changes from
`0.026239788977610937` to `0.026239752468439022`, accounting for the
reward decrease of approximately `4.93e-9`. The measures and topology
terms and both IoUs agree. The field Chamfer changes from
`116.63380474282569` to `116.6354722229996`.

```sh
root=$(mktemp -d)
uv run --locked --offline python tools/benchcad/vision2code.py prepare-matched \
  --include-api-arms --out "$root/matched"
uv run --locked --offline python tools/benchcad/vision2code.py replay \
  --bundle "$root/matched/gpt-6.2-astra" --record-id phone_stand_000985_s20260505 \
  --out "$root/astra-wire" --workers 4 --score-timeout 60
```

## Reproduction

Run the recorder from the standalone-wire introducing checkout
(`5fb13d1`) to reproduce the original blocker reports.
The evidence includes the measured timeout. The verifier compares
Gym records exactly. It verifies successful oracle reports by program
hash, versions, status, counts and ADR-0005 measures. Luna's prism-only
edit ending in a fuse regenerated with a changed oracle STEP hash and
last-bit volume and centroid differences. The committed reports retain
the recorded bytes and full-precision values. [Live oracle repeatability](../../../docs/adr/0030-c2-fidelity-replays-committed-oracle-reports.md)
Runs use locked CadQuery 2.3.0 and cadquery-ocp 7.9.3.0 under the
oracle worker and arris 0.13.0 under the Gym worker. The program and
target deadlines are 5 s and the score deadline is 60 s. The recorder
saves the exact probe texts, raw oracle reports and inspection dumps in
the output directory. With `--pictures` it also renders the successful
edited Gym stages.

```sh
root=$(mktemp -d)
fixture=tests/fixtures/cq-wire
uv sync --locked --offline --project tools/oracle
uv run --locked --offline python tools/benchcad/vision2code.py prepare-matched \
  --include-api-arms --out "$root/matched"
PYTHONPATH=tools uv run --locked --offline python "$fixture/record.py" \
  "$root/matched" "$root/evidence" --pictures --verify
uv run --locked --offline pytest tests/test_cq_wire_evidence.py tests/test_regression.py
```
