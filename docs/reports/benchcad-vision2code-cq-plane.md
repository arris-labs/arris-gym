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

## Cross-architecture verification

The three matrices ran at `4e4de386130fd896c1a8bbcb65c60fc00c1ec001`
with arris 0.13.0, NumPy 2.3.4 and reward version 1. Both gate jobs
passed. The local timing margins supported running the full matrices
directly.
[Vision2Code run](https://github.com/arris-labs/arris-gym/actions/runs/47361744066) ·
[C1 and gate run](https://github.com/arris-labs/arris-gym/actions/runs/47361743718) ·
[C2 fidelity run](https://github.com/arris-labs/arris-gym/actions/runs/47361743712)

The replays used four logical CPUs and four workers. The x86-64
`ubuntu-latest` jobs used Python 3.12.16 and glibc 2.43. The aarch64
`ubuntu-24.04-arm` jobs used Python 3.12.3 and glibc 2.39. C1 fidelity
and CAD-Recode used 30 s program deadlines, and C2 BenchCAD used 240 s.
C1 rescore and Vision2Code used 5 s program and target deadlines
and 60 s scoring deadlines.

All 22 Vision2Code Gym and comparison JSON files match byte for byte
with the local replay on each architecture. The replay test checks the
nine changed rows and compares the other 711 Gym rows with the pending
rectangle control on each architecture. Both runs reproduce 289
paired scores, 271 useful pairs and zero Gym timeouts.
[Per-arm Gym and comparison digests](../../tests/fixtures/benchcad-vision2code/cq-plane/replay.json)

C1 reproduces all 300 fidelity agreements and 300 `ok` rescores with
exact IoUs of 1.0. On both architectures the final artifacts match the
committed tables byte for byte. The first x86-64 rescore attempt had
one program-stage timeout on `lobed_knob_006797_s20260505` and 299
`ok` rows. The rerun used the same revision, worker count and deadlines,
and reproduced the committed table.
[C1 fixture](../../tests/fixtures/c1/README.md) ·
[First x86-64 rescore artifact](https://github.com/arris-labs/arris-gym/actions/runs/47361743718/artifacts/15854458178)

C2 reproduces the pending rectangle control's reach stems, fidelity
rows, arris reports and decompressed oracle data. BenchCAD reaches
15,656 of 17,900 with 12,824 fidelity agreements. CAD-Recode reaches all
968 with 916 agreements. Both tables have zero timeouts, unclassified
rows and in-subset `cq_bug` rows.
[BenchCAD fixture](../../tests/fixtures/c2/benchcad/README.md#the-table) ·
[CAD-Recode fixture](../../tests/fixtures/c2/cadrecode/README.md#the-table)

| Replay | Matching canonical table digest |
|---|---|
| C1 fidelity | `1d4c45df5c6fe1d78ed31d589a53cbfb79140f00bca0e963310715de4cd27295` |
| C1 rescore | `51725f9290e773ea691a977f590ee48dae4fe0dbf6dec046ce1489bca02f177e` |
| C2 BenchCAD | `c305ae84738b819ca4c69c17d9cc18de50fdd8216253fede8027c83f40928782` |
| C2 CAD-Recode | `deb1789fa4e1bfddbc108c3bb58bfb247ee3673221caa9f4637a62e8aa66153d` |

The Vision2Code wall times sum the eleven replay commands.

| Replay | x86-64 CPU | aarch64 CPU | x86-64 wall (s) | aarch64 wall (s) | Artifacts |
|---|---|---|---:|---:|---|
| C1 fidelity | AMD EPYC 9V74 | Neoverse-N2 | 68.62 | 43.53 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47361743718/artifacts/15855463221) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47361743718/artifacts/15856125186) |
| C1 rescore | AMD EPYC 7763 | Neoverse-V3 | 581.80 | 266.36 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47361743718/artifacts/15858645610) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47361743718/artifacts/15854762442) |
| C2 BenchCAD | AMD EPYC 7763 | Neoverse-N2 | 4262.63 | 2245.68 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47361743712/artifacts/15860724722) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47361743712/artifacts/15859137011) |
| C2 CAD-Recode | AMD EPYC 7763 | Neoverse-N2 | 144.60 | 74.58 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47361743712/artifacts/15854852268) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47361743712/artifacts/15855023631) |
| Vision2Code | AMD EPYC 7763 | Neoverse-N2 | 405.59 | 237.96 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47361744066/artifacts/15856236368) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47361744066/artifacts/15854742479) |

The local replay at `32c79a0` after the constructor validation repair
reproduces the same 22 Gym and comparison JSON files byte for byte.
The repair covers objects whose class names or reported classes resemble
the supported tuple or number types. The frozen Vision2Code programs
that call `cq.Plane` declare no custom classes, and the pinned C1 and C2
programs contain no explicit plane constructors.
