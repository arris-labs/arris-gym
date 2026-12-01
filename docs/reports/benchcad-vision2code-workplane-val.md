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

## Cross-architecture verification

All three workflow matrices run at `bdb8a5c46fc38170a877975b45c37ed674c75513` from `plan/workplane-val`.
Both architectures reproduce every local Gym and comparison file byte for byte.
Both compare equal to their reviewed cleanup controls on the other 704 Gym rows.
Each run uses four workers. Vision2Code and C1 use a 60 s score deadline.
C2 uses a 240 s program deadline for BenchCAD and 30 s for CAD-Recode.

| Architecture | Vision2Code CPU | C1 CPUs | C1 rescore wall time |
| --- | --- | ---: | ---: |
| x86-64 | AMD EPYC 7763 64-Core Processor | 4 | 584.57 s |
| aarch64 | Neoverse-N2 | 4 | 334.86 s |

The C1 table matches the committed 300-program digest `7653aec26a1f12111b53e4ec7587b926431eb68a9628a3b95443a3107ba23551` with zero timeouts.

| C2 corpus | Reach | Agreements | Full fidelity digest |
| --- | ---: | ---: | --- |
| benchcad | 15,656/17,900 | 12,791 | `86d23d15faec578dcd5e31859b8b718b3517dc8996746df49289a2852a6ec57e` |
| cadrecode | 968/968 | 893 | `1e7423651529e79525b00ddd0565c6b9f2dbb72b48b1d3e124485366e5ed9204` |

Both C2 tables have zero timeouts, unclassified rows and in-subset `cq_bug` rows.
The fidelity workflow checks the committed oracle reports and compares the
full tables at the package version under test.

| Matrix | x86-64 artifact | aarch64 artifact |
| --- | --- | --- |
| Vision2Code | [Replay](https://github.com/arris-labs/arris-gym/actions/runs/46697883830/artifacts/15513449795) | [Replay](https://github.com/arris-labs/arris-gym/actions/runs/46697883830/artifacts/15515360635) |
| C1 rescore | [Rescore](https://github.com/arris-labs/arris-gym/actions/runs/46697883580/artifacts/15515251701) | [Rescore](https://github.com/arris-labs/arris-gym/actions/runs/46697883580/artifacts/15514169859) |
| C2 BenchCAD | [Fidelity](https://github.com/arris-labs/arris-gym/actions/runs/46697883625/artifacts/15518748215) | [Fidelity](https://github.com/arris-labs/arris-gym/actions/runs/46697883625/artifacts/15519190668) |
| C2 CAD-Recode | [Fidelity](https://github.com/arris-labs/arris-gym/actions/runs/46697883625/artifacts/15515225631) | [Fidelity](https://github.com/arris-labs/arris-gym/actions/runs/46697883625/artifacts/15512929885) |

[Vision2Code run](https://github.com/arris-labs/arris-gym/actions/runs/46697883830) · [C1 run](https://github.com/arris-labs/arris-gym/actions/runs/46697883580) · [C2 run](https://github.com/arris-labs/arris-gym/actions/runs/46697883625)
