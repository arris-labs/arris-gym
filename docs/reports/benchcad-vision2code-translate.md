# BenchCAD Vision2Code translation replay

Adding `Workplane.translate(tuple)` raised paired scores from 126 to 196
of 720 arm records and useful pairs from 112 to 180. Both upstream-scored
pilot rows reached Gym scoring. The largest gain was 37 pairs for
Astra in the expansion. [Translation semantics and controls](../adr/0037-cq-translate-moves-the-current-solid-in-world-coordinates.md)

This replay supplies the control for the [box-centering replay](benchcad-vision2code-box-centered.md).

## Frozen inputs and measurement

The replay used the 300-record Qwen pilot, all six 30-record matched
arms, both 90-record expansion arms and both 30-record Qwen prompt probe
arms. Each arm retained its official record IDs, program and STEP target
hashes, and upstream grades. Each Gym replay used arris 0.12.0, reward
version 1, four workers and a 60 s score deadline. The local comparison
uses the pre-lift revision `e19de38` and the working-tree lift later
committed as `63d7dad`. The CadQuery dialect source is byte-identical
to that commit. The control digests reproduce the published measurements.
[Pilot](benchcad-vision2code-baseline.md) ·
[Matched comparison](benchcad-vision2code-model-comparison.md) ·
[Expansion](benchcad-vision2code-expansion.md) ·
[Qwen prompt probe](benchcad-vision2code-qwen-prompt.md) ·
[Replay and verification](../../tools/benchcad/README.md#translation-replay)

A paired score has an upstream score and both Gym geometry IoU and field
metrics on the same record. A useful pair has positive upstream voxel
IoU and positive Gym `voxel_iou_64`. Each count below uses the arm's
full record count as its denominator.

| Cohort | Arm | Records | Paired before | Paired after | Paired gain | Useful before | Useful after | Useful gain |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Pilot | Qwen | 300 | 0 | 2 | +2 | 0 | 2 | +2 |
| Matched | Qwen | 30 | 0 | 0 | 0 | 0 | 0 | 0 |
| Matched | Bonsai | 30 | 0 | 0 | 0 | 0 | 0 | 0 |
| Matched | `gpt-6-luna` | 30 | 9 | 13 | +4 | 3 | 5 | +2 |
| Matched | `gpt-6.1-terra` | 30 | 14 | 16 | +2 | 13 | 15 | +2 |
| Matched | `gpt-6.2-sol` | 30 | 4 | 12 | +8 | 4 | 12 | +8 |
| Matched | `gpt-6.2-astra` | 30 | 12 | 24 | +12 | 11 | 23 | +12 |
| Expansion | `gpt-6.1-terra` | 90 | 49 | 54 | +5 | 44 | 49 | +5 |
| Expansion | `gpt-6.2-astra` | 90 | 38 | 75 | +37 | 37 | 74 | +37 |
| Qwen prompt probe | Default | 30 | 0 | 0 | 0 | 0 | 0 | 0 |
| Qwen prompt probe | Compact | 30 | 0 | 0 | 0 | 0 | 0 | 0 |
| **All arms** | | **720** | **126** | **196** | **+70** | **112** | **180** | **+68** |

## Changed records

Gym previously ended at `program/unsupported_api` on `Workplane.translate`
for all 90 changed rows, including 84 upstream-scored rows. After the
lift, 70 of the 90 scored in Gym and all 70 paired with upstream.
The two added Luna pairs that fall outside the useful count,
`lobed_knob_007888_s20260505` and `lobed_knob_008148_s20260505`,
have positive Gym voxel IoU and frozen upstream scores of zero.
The compact record names every changed official ID with its new program
and score status, first blocker, and pair outcome. It also records all
11 arms' before/after Gym and comparison digests.
[Compact replay record](../../tests/fixtures/benchcad-vision2code/translate/replay.json)

Both successful pilot rows use the same cylinder program. Gym gave it
`ok` on both frozen targets. Original-coordinate Gym geometry IoU was
zero on both pairs.

| Pilot ID | Upstream voxel IoU | Gym `voxel_iou_64` |
|---|---:|---:|
| `lobed_knob_001614_s20260505` | 0.6551 | 0.644806 |
| `lobed_knob_008661_s20260505` | 0.6197 | 0.612876 |

The other 20 changed rows still stop at `program/unsupported_api`.

| Cohort and arm | First blocker | Records |
|---|---|---|
| Pilot | `Workplane.solid` | `lobed_knob_007531_s20260505` |
| Matched Bonsai | Out-of-form `Workplane.translate` | 12 list, 1 call, 1 two-number argument list and 1 three-number argument list |
| Matched Sol | `cq.Solid` | `venturi_tube_009069_s20260505` |
| Matched Astra | `Workplane.val` | `phone_stand_007980_s20260505` |
| Expansion Astra | `Workplane.val` | `phone_stand_001405_s20260505`, `phone_stand_001552_s20260505` |

Both local runs recorded zero Gym timeouts. The only upstream timeout
remains the frozen scoring timeout for expansion Terra's
`lobed_knob_004155_s20260505`. On local x86-64 (Ryzen 9 7950X), every
complete post-lift arm finished in under 35 s. Expansion Astra was the
longest at 34.17 s, so the local replay flagged no rows for a
near-deadline check against the 60 s deadline.

## Cross-architecture verification

CI ran the same replay on x86-64 and aarch64 at `c80f48cc`, which adds
only workflow changes over the tested lift at `63d7dad`. Both runners
retained the frozen inputs for all 720 records. Their Gym and comparison
JSON files match byte-for-byte across architectures, and each of the 11
Gym and comparison digest pairs matches the local compact record. Each
runner reproduced 196 paired scores, 180 useful pairs and zero Gym
timeouts. The separate CI test and rescore jobs also passed on both
architectures. [CI runs, machine records and artifacts](../../tests/fixtures/benchcad-vision2code/translate/ci.md)

The C2 replay reused committed oracle reports under ADR-0030 with four
workers and deadlines of 240 s for BenchCAD and 30 s for CAD-Recode. The
full fidelity tables and their digests match across architectures. For
the historical comparison, we compared the validated tables with the
top-level digest and each row's `versions.arris_gym` omitted. The
uncompressed oracle rows, reach report and both arris reports match their
committed contents.
[ADR-0030](../adr/0030-c2-fidelity-replays-committed-oracle-reports.md)

| C2 corpus | Reach | Unclassified | Timeouts | In-subset `cq_bug` | Full replay digest on both architectures |
|---|---:|---:|---:|---:|---|
| BenchCAD | 15,656/17,900 | 0 | 0 | 0 | `86d23d15faec578dcd5e31859b8b718b3517dc8996746df49289a2852a6ec57e` |
| CAD-Recode | 968/968 | 0 | 0 | 0 | `1e7423651529e79525b00ddd0565c6b9f2dbb72b48b1d3e124485366e5ed9204` |
