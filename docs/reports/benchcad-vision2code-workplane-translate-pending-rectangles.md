# BenchCAD Vision2Code pending rectangle translation replay

The four-worker offline replay raises paired scores from 276 to 283 and
useful pairs from 258 to 265 across the 720 frozen arm records. Seven scored
rectangles clear the original translation blocker and reach scoring. An
eighth rectangle reaches `Workplane.round`. All eight changes are in
Matched Bonsai. The other 712 Gym rows match the list translation control
field for field. The replay has 310 upstream scores and zero Gym timeouts.
[Translation semantics](../adr/0037-cq-translate-moves-the-current-solid-in-world-coordinates.md) ·
[List translation control](benchcad-vision2code-workplane-translate-list.md)

## Frozen inputs and results

The local replay used `0ed213e` on an x86-64 AMD Ryzen 9 7950X with 32
logical CPUs, Python 3.12.3, glibc 2.39, arris 0.13.0, NumPy 2.3.4 and
reward version 1. It used the frozen predictions, STEP targets and
upstream grades from the 11-arm replay sequence with 5 s program and
target deadlines and a 60 s scoring deadline. All 22 control JSON
files match those of the list translation CI on both architectures.
The verification test joins by arm, official record ID and program hash. It
checks frozen input hashes, both Gym and comparison digests per arm,
all eight changed rows and the remaining first blockers.
[Replay sequence](../../tools/benchcad/README.md#translation-replay) ·
[Control artifacts](benchcad-vision2code-workplane-translate-list.md#cross-architecture-verification) ·
[Replay fixture](../../tests/fixtures/benchcad-vision2code/workplane-translate-pending-rectangles/replay.json)

A paired score requires an upstream `scored` grade and both Gym geometry
IoU and field metrics. A useful pair requires positive upstream voxel
IoU and positive Gym `voxel_iou_64`. Mean rewards include every record.

| Arms | Records | Scored upstream | Paired before → after | Useful before → after | Mean reward before → after |
|---|---:|---:|---:|---:|---:|
| Matched Bonsai | 30 | 10 | 2 → 9 | 2 → 9 | −0.921698 → −0.644933 |
| Other ten arms | 690 | 300 | 274 → 274 | 256 → 256 | −0.507279 → −0.507279 |
| **All arms** | **720** | **310** | **276 → 283** | **258 → 265** | **−0.524546 → −0.513014** |

Set `control` to the list translation artifact root and `root/replay` to
the new 11-arm replay output to check every Gym row.

```sh
BENCHCAD_WORKPLANE_TRANSLATE_PENDING_RECTANGLES_BEFORE="$control" \
  BENCHCAD_WORKPLANE_TRANSLATE_PENDING_RECTANGLES_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_workplane_translate_pending_rectangles_replay.py
```

## Changed records and first blockers

Each of the seven scored rectangles moves from `unsupported_api` and
reward −1.0 to an `ok` program and score. All use the exact IoU route.
Four have zero world-space overlap. All seven have positive upstream
and Gym voxel IoU, which normalize the bodies independently. These
records are from the pinned BenchCAD corpus (CC-BY-4.0).
[Field metrics](../ARCHITECTURE.md#the-reward) ·
[Matched cohort attribution](../../tests/fixtures/benchcad-vision2code/matched/README.md)

| Official record ID | Upstream voxel IoU | Gym exact IoU | Gym `voxel_iou_64` | Gym `chamfer_x1000` | Gym reward |
|---|---:|---:|---:|---:|---:|
| `phone_stand_003541_s20260505` | 0.0478 | 4.58146179179992e-06 | 0.047793338326526574 | 55.28097889133038 | 0.188046 |
| `phone_stand_004217_s20260505` | 0.0543 | 1.6853111646155054e-06 | 0.054337496040148724 | 49.4062793779796 | 0.199914 |
| `phone_stand_004478_s20260505` | 0.0691 | 1.201011932644631e-05 | 0.06914496102239927 | 106.85193713707413 | 0.184652 |
| `phone_stand_004697_s20260505` | 0.0319 | 0 | 0.031864235055724416 | 85.76999220738941 | 0.194065 |
| `phone_stand_005924_s20260505` | 0.0256 | 0 | 0.025592885375494073 | 176.34720405815213 | 0.188078 |
| `phone_stand_009177_s20260505` | 0.0256 | 0 | 0.025578991872974115 | 164.20509111401128 | 0.189913 |
| `phone_stand_010322_s20260505` | 0.0266 | 0 | 0.026559297824331876 | 70.30834759450741 | 0.158285 |

Three Matched Bonsai records carry an upstream `export_error`. Gym ends
at the program stage with `unsupported_api` and reward −1.0 for each in
both runs. The rectangle lift changes the first blocker for
`phone_stand_000985_s20260505`.

| Official record ID | Gym first blocker before | Gym first blocker after |
|---|---|---|
| `lobed_knob_007888_s20260505` | `Workplane.translate on a stack without a solid` | `Workplane.translate on a stack without a solid` |
| `phone_stand_000985_s20260505` | `Workplane.translate on a stack without a solid` | `Workplane.round` |
| `venturi_tube_002456_s20260505` | `Workplane.rotate(call, num)` | `Workplane.rotate(call, num)` |

Of the 310 upstream-scored records, 27 remain unpaired, all at the
program stage. Gym records 18 `unsupported_api` and nine `arris_refusal`
rows among them. `cq.Plane` is the most frequent first blocker on six
records. `Solid.fuse`, `Solid.makeCone` and the invalid profile whose
segments 2 and 7 cross each block three.
[Per-record first blockers](../../tests/fixtures/benchcad-vision2code/workplane-translate-pending-rectangles/replay.json)

## Local deadline probes

The timing CLI used the full frozen Matched Bonsai bundle for each of
the eight changed records. Program and target calls had 5 s deadlines
and a 512 MiB worker memory limit. All eight targets loaded successfully.
Program statuses and program, candidate, target and STEP hashes match
the replay. Scoring ran on the seven successful programs under the 60 s
deadline. The serial and four concurrent scores for each record
reproduced its replay score digest.

| Official record ID | Program (s) | Target (s) | Serial score (s) | Four concurrent scores (s) |
|---|---:|---:|---:|---:|
| `phone_stand_000985_s20260505` | 0.169 | 0.022 | — | — |
| `phone_stand_003541_s20260505` | 0.185 | 0.018 | 0.311 | 0.339–0.346 |
| `phone_stand_004217_s20260505` | 0.155 | 0.016 | 0.391 | 0.429–0.434 |
| `phone_stand_004478_s20260505` | 0.167 | 0.017 | 0.297 | 0.319–0.322 |
| `phone_stand_004697_s20260505` | 0.178 | 0.022 | 0.305 | 0.323–0.328 |
| `phone_stand_005924_s20260505` | 0.154 | 0.021 | 0.282 | 0.301–0.303 |
| `phone_stand_009177_s20260505` | 0.147 | 0.019 | 0.263 | 0.283–0.285 |
| `phone_stand_010322_s20260505` | 0.209 | 0.021 | 0.339 | 0.362–0.365 |

The smallest measured deadline margins were 4.791 s for program
execution, 4.978 s for target loading and 59.566 s for concurrent scoring.
