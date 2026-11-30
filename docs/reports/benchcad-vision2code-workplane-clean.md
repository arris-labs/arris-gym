# BenchCAD Vision2Code `Workplane.clean` replay

Supporting `Workplane.clean` raises paired scores from 242 to 248 and
useful pairs from 225 to 230 across 720 frozen arm records. Six of the
11 upstream-scored records first blocked at cleanup finish with a Gym
program status of `ok`. The other five reach `Workplane.val`.
[Cleanup semantics](../adr/0040-cq-workplane-clean-unifies-selection-on-the-current-solid.md)

## Frozen inputs and results

The replay uses 300 pilot records, six matched arms of 30, two expansion
arms of 90 and two Qwen prompt probe arms of 30. Within each arm, records
join by official ID and program hash. The task metadata, STEP target hashes
and upstream grades agree with the cylinder control. The local replay at
`0c088eb` ran on an x86-64 AMD Ryzen 9 7950X with arris 0.12.0, reward
version 1, four workers and a 60 s score deadline.
[Cylinder control](benchcad-vision2code-cq-solid.md) ·
[Control CI artifacts](../../tests/fixtures/benchcad-vision2code/cq-solid/ci.md#full-matrices)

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
| Matched | `gpt-6.1-terra` | 30 | 29 → 30 | 28 → 29 | 0.176954 → 0.216773 |
| Matched | `gpt-6.2-sol` | 30 | 12 → 15 | 12 → 14 | −0.500534 → −0.381433 |
| Matched | `gpt-6.2-astra` | 30 | 25 → 25 | 24 → 24 | 0.007533 → 0.007533 |
| Expansion | `gpt-6.1-terra` | 90 | 80 → 82 | 74 → 76 | 0.126784 → 0.154898 |
| Expansion | `gpt-6.2-astra` | 90 | 77 → 77 | 76 → 76 | 0.058720 → 0.058720 |
| Qwen prompt probe | Default | 30 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| Qwen prompt probe | Compact | 30 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| **All arms** | | **720** | **242 → 248** | **225 → 230** | **−0.581468 → −0.571332** |

## Changed records

The other 709 Gym rows compare equal. All 11 changed records are
`lobed_knob` predictions. Each had Gym reward −1.0 and
`unsupported_api` at `Workplane.clean` in the program stage.
[Changed rows and per-arm digests](../../tests/fixtures/benchcad-vision2code/workplane-clean/replay.json)

All six `ok` programs reach paired scoring. The matched Sol record
`lobed_knob_011510_s20260505` has an upstream voxel IoU of zero and a
Gym voxel IoU of 0.618847, leaving five additional useful pairs.

| Cohort and arm | Official record ID | Gym outcome after cleanup |
|---|---|---|
| Expansion Terra | `lobed_knob_007598_s20260505` | `ok` |
| Expansion Terra | `lobed_knob_007894_s20260505` | `ok` |
| Matched Terra | `lobed_knob_008148_s20260505` | `ok` |
| Matched Sol | `lobed_knob_001098_s20260505` | `unsupported_api` at `Workplane.val` |
| Matched Sol | `lobed_knob_005851_s20260505` | `ok` |
| Matched Sol | `lobed_knob_007888_s20260505` | `unsupported_api` at `Workplane.val` |
| Matched Sol | `lobed_knob_008148_s20260505` | `unsupported_api` at `Workplane.val` |
| Matched Sol | `lobed_knob_008476_s20260505` | `unsupported_api` at `Workplane.val` |
| Matched Sol | `lobed_knob_008970_s20260505` | `unsupported_api` at `Workplane.val` |
| Matched Sol | `lobed_knob_009650_s20260505` | `ok` |
| Matched Sol | `lobed_knob_011510_s20260505` | `ok` |

Across all arms, 310 of 720 records scored upstream and 62 remain
unpaired. The most frequent first blockers on those 62 records are
`Workplane.val` on 16, `Workplane.rotate` on 10,
`Workplane.translate(list)` on nine and `cq.Plane` on six.

## Deadlines

Both replays recorded zero Gym timeouts. The frozen upstream scoring
timeout on expansion Terra's `lobed_knob_004155_s20260505` remains in the
720-record denominator.

Wall-clock measurements around 249 Gym score calls put the slowest at
11.19 s for matched Terra's `lobed_knob_006797_s20260505`, an unchanged
row. The slowest changed row was expansion Terra's
`lobed_knob_007598_s20260505` at 6.81 s. Both finish well within the
60 s score deadline on the local machine.
