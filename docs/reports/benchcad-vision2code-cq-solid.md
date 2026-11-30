# BenchCAD Vision2Code standalone cylinder replay

Supporting `cq.Solid.makeCylinder` as a tool for `Workplane.cut` raised
paired scores from 221 to 242 and useful pairs from 205 to 225 across
720 frozen arm records. All 21 records that reached the supported
cylinder-tool path produced a paired score. Seven of the 28 records
first blocked at `cq.Solid` reached another unsupported API.
[Standalone cylinder semantics](../adr/0039-cq-solid-cylinders-are-placed-in-world-coordinates.md)

## Frozen inputs and results

The replay used 300 pilot records, six matched arms of 30, two expansion
arms of 90 and two Qwen prompt probe arms of 30. Within each arm, the
official record ID, program hash, STEP target hash and upstream grade
match the box-centering control. Both architecture artifacts from the
control CI at `71cce02` reproduce the committed box-centering digests.
The local cylinder replay at `8071bf8` ran on x86-64 with arris 0.12.0,
reward version 1, four workers and a 60 s score deadline.
[Box-centering control](benchcad-vision2code-box-centered.md) ·
[Control CI artifacts](../../tests/fixtures/benchcad-vision2code/box-centered/ci.md#reviewed-revision) ·
[Replay and verification](../../tools/benchcad/README.md#standalone-cylinder-replay)

A paired score requires an upstream score and both Gym geometry IoU and
field metrics for the same record. A useful pair has positive upstream
voxel IoU and positive Gym `voxel_iou_64`. Pair counts and reward means
use all records in each arm.

| Cohort | Arm | Records | Paired before → after | Useful before → after | Mean reward before → after |
|---|---|---:|---:|---:|---:|
| Pilot | Qwen | 300 | 2 → 2 | 2 → 2 | −0.992214 → −0.992214 |
| Matched | Qwen | 30 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| Matched | Bonsai | 30 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| Matched | `gpt-6-luna` | 30 | 16 → 17 | 8 → 9 | −0.312522 → −0.273552 |
| Matched | `gpt-6.1-terra` | 30 | 22 → 29 | 21 → 28 | −0.096866 → 0.176954 |
| Matched | `gpt-6.2-sol` | 30 | 12 → 12 | 12 → 12 | −0.500534 → −0.500534 |
| Matched | `gpt-6.2-astra` | 30 | 25 → 25 | 24 → 24 | 0.007533 → 0.007533 |
| Expansion | `gpt-6.1-terra` | 90 | 67 → 80 | 62 → 74 | −0.042183 → 0.126784 |
| Expansion | `gpt-6.2-astra` | 90 | 77 → 77 | 76 → 76 | 0.058720 → 0.058720 |
| Qwen prompt probe | Default | 30 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| Qwen prompt probe | Compact | 30 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| **All arms** | | **720** | **221 → 242** | **205 → 225** | **−0.615622 → −0.581468** |

## Changed records

Exactly 28 Gym rows changed across 26 official IDs. Their control rows
had an upstream score and Gym reward −1.0, with `unsupported_api` at
`cq.Solid` in the program stage. The other 692 Gym rows compare equal.
All 21 new pairs are on `venturi_tube`. Both graders recorded zero voxel
IoU for expansion Terra's `venturi_tube_001929_s20260505`, the sole new
pair outside the useful count.
[Changed rows and per-arm digests](../../tests/fixtures/benchcad-vision2code/cq-solid/replay.json)

| Cohort and arm | Official record ID | First unsupported API after the lift |
|---|---|---|
| Expansion Terra | `venturi_tube_001778_s20260505` | `Solid.makeCone` |
| Expansion Terra | `venturi_tube_005998_s20260505` | `Solid.makeCone` |
| Matched Sol | `venturi_tube_009069_s20260505` | `Solid.makeCone` |
| Matched Luna | `lobed_knob_002911_s20260505` | `Solid.fuse` |
| Matched Luna | `lobed_knob_008476_s20260505` | `Solid.fuse` |
| Matched Luna | `lobed_knob_008970_s20260505` | `Solid.fuse` |
| Matched Luna | `venturi_tube_002867_s20260505` | `Solid.makeLoft` |

Across all arms, 310 of 720 records scored upstream and 68 of those 310
remain unpaired. The most frequent first blockers are `Workplane.clean`
and `Workplane.val` at 11 each, `Workplane.rotate` at 10,
`Workplane.translate(list)` at nine and `cq.Plane` at six.

## Deadlines

Both replays recorded zero Gym timeouts. The frozen upstream scoring
timeout on expansion Terra's `lobed_knob_004155_s20260505` stays in the
denominator. Local wall-clock measurements around 243 Gym score calls
placed the slowest at 19.03 s for matched Terra's
`lobed_knob_006797_s20260505`. Expansion Terra's slowest score took
11.40 s and expansion Astra's took 10.16 s. The matched Terra record
also completed separately with `replay --record-id` against its full
frozen bundle at four workers and a 60 s score deadline. It is the
timing probe for the CI matrices.

## Cross-architecture replay

The Vision2Code matrix at `766c0b7` reproduced every Gym and comparison
JSON file on x86-64 and aarch64. Both runners recorded 242 paired scores,
225 useful pairs and zero Gym timeouts. C2 fidelity reproduced the
committed reports on both architectures, and both test and C1 rescore
jobs passed.
[CI evidence](../../tests/fixtures/benchcad-vision2code/cq-solid/ci.md)

The class-only factory guard in `16d3102` refuses instance calls. The
local replay at that revision reproduces all 11 Gym and comparison JSON
files byte-for-byte. The pinned C2 program bytes match the oracle-row
hashes and contain no `makeCylinder` calls.
