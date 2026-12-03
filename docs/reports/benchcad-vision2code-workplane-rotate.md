# BenchCAD Vision2Code `Workplane.rotate` replay

`Workplane.rotate` raises paired scores from 264 to 274 and useful pairs
from 246 to 256 on the 720 frozen arm records. All ten former rotation
blockers run and score successfully. The other 710 Gym rows compare equal
field for field to the scale control. The local replay records zero Gym
timeouts.
[Rotation semantics](../adr/0043-cq-workplane-rotate-turns-the-current-solid-about-a-world-line.md) ·
[Scale control](benchcad-vision2code-solid-scale.md#cross-architecture-verification)

## Frozen inputs and results

The four-worker offline replay at `0b0ccb9` used an x86-64 AMD Ryzen 9
7950X with 32 logical CPUs, Python 3.12.3, glibc 2.39, arris 0.13.0,
NumPy 2.3.4, reward version 1 and a 60 s score deadline. The comparison
joins the scale control by arm, official record ID and program hash.
Task metadata, STEP targets and upstream grades match across all arms.
The fixture records canonical input hashes, both Gym and comparison
digests for each arm, complete before and after rows for the ten changes,
and remaining blockers for upstream-scored records.
[Replay sequence](../../tools/benchcad/README.md#translation-replay) ·
[Replay fixture](../../tests/fixtures/benchcad-vision2code/workplane-rotate/replay.json)

A paired score requires an upstream score and both Gym geometry IoU and
field metrics for the same record. A useful pair requires positive
upstream voxel IoU and positive Gym `voxel_iou_64`. Mean rewards include
every record. Before columns use the scale control.

| Cohort | Arm | Records | Scored upstream | Paired before → after | Useful before → after | Mean reward before → after |
|---|---|---:|---:|---:|---:|---:|
| Pilot | Qwen | 300 | 2 | 2 → 2 | 2 → 2 | −0.992214 → −0.992214 |
| Matched | Qwen | 30 | 0 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| Matched | Bonsai | 30 | 10 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| Matched | `gpt-6-luna` | 30 | 29 | 17 → 19 | 9 → 11 | −0.273552 → −0.192137 |
| Matched | `gpt-6.1-terra` | 30 | 30 | 30 → 30 | 29 → 29 | 0.216787 → 0.216787 |
| Matched | `gpt-6.2-sol` | 30 | 30 | 24 → 26 | 23 → 25 | −0.021133 → 0.059691 |
| Matched | `gpt-6.2-astra` | 30 | 30 | 27 → 29 | 26 → 28 | 0.087094 → 0.167633 |
| Expansion | `gpt-6.1-terra` | 90 | 89 | 82 → 82 | 76 → 76 | 0.154898 → 0.154898 |
| Expansion | `gpt-6.2-astra` | 90 | 90 | 82 → 86 | 81 → 85 | 0.125657 → 0.179355 |
| Qwen prompt probe | Default | 30 | 0 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| Qwen prompt probe | Compact | 30 | 0 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| **All arms** | | **720** | **310** | **264 → 274** | **246 → 256** | **−0.544637 → −0.527809** |

## Changed records

Each changed record goes from `unsupported_api` and reward −1.0 to an
`ok` program and score. Gym used the exact IoU route on all ten, with
zero world-space overlap on eight. The field metric normalizes each body
independently. The inspected Matched Astra `venturi_tube_000887_s20260505`
has a `voxel_iou_64` of 0.925993 and a candidate Y span of about 1 versus
the target's 408.0025. The candidate's centroid is near `(0.5, 0.497, 0.5)`
and the target's near `(0, 203.341, 0)`. Both have one solid with four
conical, six cylindrical and two planar faces.
[Field metrics](../ARCHITECTURE.md#the-reward)

| Arm | Official record ID | Upstream voxel IoU | Gym exact IoU | Gym `voxel_iou_64` | Gym reward |
|---|---|---:|---:|---:|---:|
| Matched Luna | `phone_stand_004217_s20260505` | 0.0234 | 0.028240 | 0.023423 | 0.283331 |
| Matched Luna | `phone_stand_004478_s20260505` | 0.0146 | 1.75 × 10⁻⁶ | 0.014599 | 0.159133 |
| Matched Sol | `phone_stand_004697_s20260505` | 0.3108 | 0 | 0.310760 | 0.216573 |
| Matched Sol | `venturi_tube_006810_s20260505` | 0.6971 | 0 | 0.622200 | 0.208142 |
| Matched Astra | `venturi_tube_000123_s20260507` | 0.9597 | 0 | 0.696925 | 0.207854 |
| Matched Astra | `venturi_tube_000887_s20260505` | 0.7116 | 0 | 0.925993 | 0.208302 |
| Expansion Astra | `venturi_tube_000151_s20260505` | 0.8850 | 0 | 0.712327 | 0.208214 |
| Expansion Astra | `venturi_tube_000559_s20260505` | 0.9865 | 0 | 0.769754 | 0.208172 |
| Expansion Astra | `venturi_tube_001921_s20260505` | 0.5375 | 0 | 0.718437 | 0.208084 |
| Expansion Astra | `venturi_tube_004538_s20260505` | 0.8939 | 0 | 0.712863 | 0.208373 |

Of the 310 upstream-scored records, 36 remain unpaired. At the program
stage, 27 end in `unsupported_api` and nine in `arris_refusal`. The most
frequent first blockers are `Workplane.translate(list)` on nine records,
`cq.Plane` on six, and `Solid.fuse` and `Solid.makeCone` on three each.
The frozen upstream timeout for expansion Terra's
`lobed_knob_004155_s20260505` stays in the all-record denominator.

## Local deadline probes

The timing CLI ran each changed ID from its full frozen bundle. All ten
program and target calls succeeded under their 5 s deadlines and
512 MiB worker memory limit. Each serial score matches its full replay
row, and its four concurrent scores match the serial score digest. The
smallest measured margins were 4.819 s for program execution, 4.900 s
for target loading and 58.485 s for concurrent scoring. The local probes
found no changed record close to a deadline.

| Arm | Official record ID | Program (s) | Target (s) | Serial score (s) | Four concurrent scores (s) | Minimum concurrent score margin (s) |
|---|---|---:|---:|---:|---:|---:|
| Matched Luna | `phone_stand_004217_s20260505` | 0.161 | 0.015 | 0.271 | 0.293–0.295 | 59.705 |
| Matched Luna | `phone_stand_004478_s20260505` | 0.181 | 0.015 | 0.273 | 0.284–0.292 | 59.708 |
| Matched Sol | `phone_stand_004697_s20260505` | 0.151 | 0.018 | 0.260 | 0.271–0.284 | 59.716 |
| Matched Sol | `venturi_tube_006810_s20260505` | 0.148 | 0.094 | 1.303 | 1.418–1.430 | 58.570 |
| Matched Astra | `venturi_tube_000123_s20260507` | 0.151 | 0.075 | 0.780 | 0.826–0.841 | 59.159 |
| Matched Astra | `venturi_tube_000887_s20260505` | 0.154 | 0.081 | 0.907 | 0.998–1.085 | 58.915 |
| Expansion Astra | `venturi_tube_000151_s20260505` | 0.153 | 0.073 | 0.715 | 0.769–0.770 | 59.230 |
| Expansion Astra | `venturi_tube_000559_s20260505` | 0.152 | 0.099 | 1.180 | 1.322–1.350 | 58.650 |
| Expansion Astra | `venturi_tube_001921_s20260505` | 0.153 | 0.100 | 1.323 | 1.508–1.515 | 58.485 |
| Expansion Astra | `venturi_tube_004538_s20260505` | 0.151 | 0.099 | 1.222 | 1.316–1.334 | 58.666 |
