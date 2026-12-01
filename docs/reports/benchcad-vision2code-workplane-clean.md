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

## Cross-architecture verification

All three matrices ran on `plan/workplane-clean` at
`3ba99b17e4d34eb76915bf961d22b007f7e810f5`. Each replay used four CPUs
and four workers.

### Vision2Code

Both runners reproduced all 11 local Gym tables and all 11 comparison
files byte-for-byte. The 720 Gym rows compare against the reviewed
cylinder artifacts on the same architecture. Exactly 11 rows change,
six finish `ok` and five reach `Workplane.val`. Paired scores rise
from 242 to 248 and useful pairs from 225 to 230. Both runs record
zero Gym timeouts.
[Vision2Code run](https://github.com/arris-labs/arris-gym/actions/runs/46601802179)
· [Per-arm Gym and comparison digests](../../tests/fixtures/benchcad-vision2code/workplane-clean/replay.json)
· [Cylinder artifacts](../../tests/fixtures/benchcad-vision2code/cq-solid/ci.md#full-matrices)

The score deadline was 60 s. Expansion Terra was the longest arm on
both runners. Its elapsed time includes all 90 records.

| Architecture | CPU | Expansion Terra elapsed |
|---|---|---:|
| x86-64 | AMD EPYC 9V45 | 70.67 s |
| aarch64 | ARM Neoverse-N2 | 64.36 s |

### C1 test and rescore

Both hosted gates passed. Both 300-program rescores match the committed
digest `7653aec26a1f12111b53e4ec7587b926431eb68a9628a3b95443a3107ba23551`
with zero timeouts. The score deadline was 60 s.
[C1 test and rescore run](https://github.com/arris-labs/arris-gym/actions/runs/46601801880)

| Architecture | Rescore CPU | Rescore elapsed |
|---|---|---:|
| x86-64 | AMD EPYC 9V74 | 476.40 s |
| aarch64 | ARM Neoverse-N2 | 335.05 s |

### C2 fidelity

Both corpora reproduced the committed oracle rows, reach reports and
arris reports. The fidelity checker validates the committed table and
updates its recorded Gym version to the tested version before comparing
the full digest. Both architectures record zero unclassified rows,
timeouts and in-subset `cq_bug` rows.
[C2 fidelity run](https://github.com/arris-labs/arris-gym/actions/runs/46601801950)

| Corpus | Reach | Agreements | Full fidelity digest |
|---|---:|---:|---|
| BenchCAD | 15,656/17,900 | 12,791 | `86d23d15faec578dcd5e31859b8b718b3517dc8996746df49289a2852a6ec57e` |
| CAD-Recode | 968/968 | 893 | `1e7423651529e79525b00ddd0565c6b9f2dbb72b48b1d3e124485366e5ed9204` |

| Corpus | Architecture | CPU | Python | Program deadline |
|---|---|---|---|---:|
| BenchCAD | x86-64 | AMD EPYC 9V74 80-Core Processor | 3.12.16 | 240 s |
| BenchCAD | aarch64 | Neoverse-N2 | 3.12.3 | 240 s |
| CAD-Recode | x86-64 | AMD EPYC 7763 | 3.12.16 | 30 s |
| CAD-Recode | aarch64 | ARM Neoverse-N2 | 3.12.3 | 30 s |

### Artifacts

The archives include the full replay tables and machine settings and
expire on 2027-03-01.

| Replay | x86-64 artifact | aarch64 artifact |
|---|---|---|
| Vision2Code | [Replay](https://github.com/arris-labs/arris-gym/actions/runs/46601802179/artifacts/15464452001) | [Replay](https://github.com/arris-labs/arris-gym/actions/runs/46601802179/artifacts/15463993524) |
| C1 rescore | [Rescore](https://github.com/arris-labs/arris-gym/actions/runs/46601801880/artifacts/15464338079) | [Rescore](https://github.com/arris-labs/arris-gym/actions/runs/46601801880/artifacts/15464890795) |
| C2 BenchCAD | [Fidelity](https://github.com/arris-labs/arris-gym/actions/runs/46601801950/artifacts/15468760992) | [Fidelity](https://github.com/arris-labs/arris-gym/actions/runs/46601801950/artifacts/15467470125) |
| C2 CAD-Recode | [Fidelity](https://github.com/arris-labs/arris-gym/actions/runs/46601801950/artifacts/15464396440) | [Fidelity](https://github.com/arris-labs/arris-gym/actions/runs/46601801950/artifacts/15464107711) |
