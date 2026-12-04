# BenchCAD Vision2Code explicit plane replay

The four-worker offline replay raises paired scores from 283 to 289 and
useful pairs from 265 to 271 across 720 frozen arm records. Six
upstream-scored phone-stand predictions clear their original `cq.Plane`
blocker and score. Three predictions with an upstream `export_error`
reach an unsupported positional constructor. The other 711 Gym rows
match the pending rectangle control field for field. The replay has 310
upstream scores and zero Gym timeouts.
[Plane semantics](../adr/0044-cq-plane-sets-an-explicit-drawing-plane.md) ·
[Pending rectangle control](benchcad-vision2code-workplane-translate-pending-rectangles.md)

## Frozen inputs and results

The local replay used `1883a28` on an x86-64 AMD Ryzen 9 7950X with 32
logical CPUs, Python 3.12.3, glibc 2.39, arris 0.13.0, NumPy 2.3.4 and
reward version 1. It used the frozen predictions, STEP targets and
upstream grades from the 11-arm replay sequence with 5 s program and
target deadlines and a 60 s scoring deadline. All 22 control JSON
files match byte for byte with the pending rectangle CI artifacts
from both architectures. The verification test compares by arm, official record
ID and program hash. It checks the frozen input hashes, both Gym and
comparison digests per arm, the nine changed rows and the first blockers
on the remaining upstream-scored records without a pair.
[Replay sequence](../../tools/benchcad/README.md#translation-replay) ·
[Control artifacts](benchcad-vision2code-workplane-translate-pending-rectangles.md#cross-architecture-verification) ·
[Replay fixture](../../tests/fixtures/benchcad-vision2code/cq-plane/replay.json)

A paired score requires an upstream `scored` grade and both Gym geometry
IoU and field metrics. A useful pair requires positive upstream voxel
IoU and positive Gym `voxel_iou_64`. Mean rewards include every record.

| Arms | Records | Scored upstream | Paired before → after | Useful before → after | Mean reward before → after |
|---|---:|---:|---:|---:|---:|
| Expansion GPT-6.1 Terra | 90 | 89 | 82 → 84 | 76 → 78 | 0.154898 → 0.181574 |
| Expansion GPT-6.2 Astra | 90 | 90 | 86 → 88 | 85 → 87 | 0.179355 → 0.206781 |
| Matched GPT-6.2 Sol | 30 | 30 | 26 → 28 | 25 → 27 | 0.059691 → 0.140848 |
| Pilot and Qwen compact | 330 | 2 | 2 → 2 | 2 → 2 | −0.992922 → −0.992922 |
| Other six arms | 180 | 99 | 87 → 87 | 77 → 77 | −0.408775 → −0.408775 |
| **All arms** | **720** | **310** | **283 → 289** | **265 → 271** | **−0.513014 → −0.502870** |

Set `control` to the pending rectangle artifact root and `root/replay` to
the new 11-arm replay output to check every Gym row.

```sh
BENCHCAD_CQ_PLANE_BEFORE="$control" \
  BENCHCAD_CQ_PLANE_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_cq_plane_replay.py
```

## Changed records and first blockers

Each of the six scored records moves from `unsupported_api` and
reward −1.0 to an `ok` program and score. Five use the exact IoU route.
The Terra prediction for `phone_stand_002633_s20260505` builds two
solids and scores with sampled IoU. Three world-space IoUs are zero,
including the sampled result. The upstream grades and Gym field metrics
normalize the bodies independently, so each of the six rows has
positive voxel IoU on both graders. These predictions use the pinned
BenchCAD corpus (CC-BY-4.0).
[Field metrics](../ARCHITECTURE.md#the-reward) ·
[Expansion attribution](../../tests/fixtures/benchcad-vision2code/expansion/README.md) ·
[Matched attribution](../../tests/fixtures/benchcad-vision2code/matched/README.md)

| Arm | Official record ID | Upstream voxel IoU | Gym world-space IoU | Gym `voxel_iou_64` | Gym `chamfer_x1000` | Gym reward |
|---|---|---:|---:|---:|---:|---:|
| Expansion Terra | `phone_stand_002633_s20260505` | 0.1697 | 0 (sampled) | 0.16969794087012258 | 167.26261582985842 | 0.191264 |
| Expansion Terra | `phone_stand_004002_s20260505` | 0.2553 | 8.387549746487993e-07 | 0.2553488148468676 | 2.094008767763113 | 0.209592 |
| Expansion Astra | `phone_stand_003032_s20260505` | 0.0065 | 0.021338139103234628 | 0.0064637002341920375 | 142.07998493551045 | 0.263689 |
| Expansion Astra | `phone_stand_004002_s20260505` | 0.6708 | 5.882450608209288e-07 | 0.6707987603718885 | 0.8842507226160771 | 0.204654 |
| Matched Sol | `phone_stand_009177_s20260505` | 0.0184 | 0 | 0.018409670622158147 | 277.4298564317119 | 0.215327 |
| Matched Sol | `phone_stand_010322_s20260505` | 0.6010 | 0 | 0.6009854944081497 | 0.996387979771098 | 0.219392 |

Each of the three changed upstream `export_error` records calls
`cq.Plane` with three positional `cq.Vector` expressions. The first
blocker moves from the missing symbol `cq.Plane` to the unsupported
form `cq.Plane(call, call, call)`. Gym still records `unsupported_api`
at the program stage, reward −1.0, and no IoU or field metrics.

| Arm | Official record ID |
|---|---|
| Pilot | `lobed_knob_010160_s20260505` |
| Pilot | `venturi_tube_008744_s20260505` |
| Qwen compact | `phone_stand_000985_s20260505` |

Of the 310 upstream-scored records, 21 remain unpaired, all at the
program stage. Gym records 12 `unsupported_api` and nine `arris_refusal`
rows among them. `Solid.fuse`, `Solid.makeCone` and the invalid profile
whose segments 2 and 7 cross each block three. `cq.Wire` blocks two.
[Per-record first blockers](../../tests/fixtures/benchcad-vision2code/cq-plane/replay.json)

## Local deadline probes

The timing CLI used each changed record's full frozen arm bundle with
`--record-id`. Program and target calls had 5 s deadlines and a 512 MiB
worker memory limit. All nine targets loaded. Program statuses and the
program, candidate, target and STEP hashes match the replay. On the six
successful programs, the serial and all four concurrent scores
reproduce the replay score's digest under the 60 s deadline. The
fixture stores the wall-time margins for each probe.

| Arm | Official record ID | Program (s) | Target (s) | Serial score (s) | Four concurrent scores (s) |
|---|---|---:|---:|---:|---:|
| Expansion Terra | `phone_stand_002633_s20260505` | 0.158 | 0.016 | 0.339 | 0.358–0.370 |
| Expansion Terra | `phone_stand_004002_s20260505` | 0.155 | 0.018 | 0.309 | 0.317–0.336 |
| Expansion Astra | `phone_stand_003032_s20260505` | 0.154 | 0.021 | 0.292 | 0.300–0.308 |
| Expansion Astra | `phone_stand_004002_s20260505` | 0.160 | 0.018 | 0.306 | 0.329–0.334 |
| Matched Sol | `phone_stand_009177_s20260505` | 0.151 | 0.016 | 0.256 | 0.276–0.278 |
| Matched Sol | `phone_stand_010322_s20260505` | 0.156 | 0.021 | 0.278 | 0.276–0.287 |
| Pilot | `lobed_knob_010160_s20260505` | 0.141 | 0.053 | — | — |
| Pilot | `venturi_tube_008744_s20260505` | 0.161 | 0.088 | — | — |
| Qwen compact | `phone_stand_000985_s20260505` | 0.147 | 0.022 | — | — |

The smallest measured deadline margins were 4.839 s for program
execution, 4.912 s for target loading and 59.630 s for concurrent
scoring. These margins support running the full CI matrices directly.
