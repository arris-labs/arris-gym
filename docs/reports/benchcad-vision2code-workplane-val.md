# BenchCAD Vision2Code `Workplane.val` replay

Supporting `Workplane.val()` and `Solid.BoundingBox()` raises paired
scores from 248 to 250 and useful pairs from 230 to 232 across 720 frozen
arm records. Two matched Sol programs reach scoring. The other 14 former
`Workplane.val` blockers reach `Solid.scale` or `Solid.translate`.
[Solid selection and bounds](../adr/0041-cq-val-reads-the-current-solid-and-bounds-are-in-world-coordinates.md)

## Frozen inputs and results

The replay uses 300 pilot records, six matched arms of 30, two expansion
arms of 90 and two Qwen prompt probe arms of 30. Within each arm, records
join by official ID and program hash. All task metadata, STEP target hashes
and upstream grades agree with the reviewed cleanup control at `3ba99b17`.
The local replay at `9fb2c5f` used an x86-64 AMD Ryzen 9 7950X, Python
3.12.3, arris 0.12.0, reward version 1, four workers and a 60 s score
deadline.
[Cleanup control](benchcad-vision2code-workplane-clean.md#cross-architecture-verification) ·
[Replay commands](../../tools/benchcad/README.md#workplane-val-replay)

A paired score requires an upstream score and both Gym geometry IoU and
field metrics for the same record. A useful pair has positive upstream
voxel IoU and positive Gym `voxel_iou_64`. Means include every record in
each arm.

| Cohort | Arm | Records | Paired before → after | Useful before → after | Mean reward before → after |
|---|---|---:|---:|---:|---:|
| Pilot | Qwen | 300 | 2 → 2 | 2 → 2 | −0.992214 → −0.992214 |
| Matched | Qwen | 30 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| Matched | Bonsai | 30 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| Matched | `gpt-6-luna` | 30 | 17 → 17 | 9 → 9 | −0.273552 → −0.273552 |
| Matched | `gpt-6.1-terra` | 30 | 30 → 30 | 29 → 29 | 0.216773 → 0.216773 |
| Matched | `gpt-6.2-sol` | 30 | 15 → 17 | 14 → 16 | −0.381433 → −0.302026 |
| Matched | `gpt-6.2-astra` | 30 | 25 → 25 | 24 → 24 | 0.007533 → 0.007533 |
| Expansion | `gpt-6.1-terra` | 90 | 82 → 82 | 76 → 76 | 0.154898 → 0.154898 |
| Expansion | `gpt-6.2-astra` | 90 | 77 → 77 | 76 → 76 | 0.058720 → 0.058720 |
| Qwen prompt probe | Default | 30 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| Qwen prompt probe | Compact | 30 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| **All arms** | | **720** | **248 → 250** | **230 → 232** | **−0.571332 → −0.568023** |

## Changed records

Complete Gym rows compare equal on 704 of 720 arm records. The remaining
16 had Gym reward −1.0 and `unsupported_api` at `Workplane.val` in the
program stage. Their outcomes match the Step 1 predictions by arm, official
ID and program hash.
[Changed rows and per-arm digests](../../tests/fixtures/benchcad-vision2code/workplane-val/replay.json) ·
[Bounds and placement controls](../../tests/fixtures/workplane-val/)

| Arm | Former `val` blockers | Paired and useful | `Solid.scale` | `Solid.translate` |
|---|---:|---:|---:|---:|
| Matched Sol | 9 | 2 | 3 | 4 |
| Matched Astra | 2 | 0 | 2 | 0 |
| Expansion Astra | 5 | 0 | 5 | 0 |
| **Total** | **16** | **2** | **10** | **4** |

The two matched Sol programs use their own bounds to move the box center
to `(0.5, 0.5, 0.5)`. Their world-space exact IoUs are zero. Both
predictions fit inside a unit cube and lie within the STEP targets'
Z-aligned through bores, which are centered at X = Y = 0 and have radii
of 8 and 3. Gym's field metric normalizes both bodies independently.
[BenchCAD field metrics](../ARCHITECTURE.md#the-reward)

| Matched Sol official record ID | Upstream voxel IoU | Gym `voxel_iou_64` | Gym reward |
|---|---:|---:|---:|
| `lobed_knob_007888_s20260505` | 0.9638 | 0.940081 | 0.186168 |
| `lobed_knob_008970_s20260505` | 0.9637 | 0.944112 | 0.196050 |

Across all arms, 310 of 720 records scored upstream and 60 remain
unpaired. The most frequent first blockers on those 60 records are
`Solid.scale` and `Workplane.rotate` on ten each,
`Workplane.translate(list)` on nine, `cq.Plane` on six and
`Solid.translate` on four. The compact record includes the full
per-arm blocker counts.

## Deadlines

Both replays recorded zero Gym timeouts. The frozen upstream scoring
timeout on expansion Terra's `lobed_knob_004155_s20260505` remains in the
720-record denominator.

Of 251 timed Gym score calls in the local replay, the longest took
11.23 s for matched Terra's `lobed_knob_006797_s20260505`, an unchanged
row. The two newly scored calls took 7.08 s and 1.95 s in the order shown
above. All calls finished within the 60 s score deadline. The 14 new
unsupported calls ended in the program stage.
