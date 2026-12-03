# BenchCAD Vision2Code `Solid.scale` replay

Supporting `Solid.scale`, `Solid.translate` and `Workplane(obj=solid)`
raises paired scores from 250 to 264 and useful pairs from 232 to 246
across the 720 frozen arm records. All 14 former scale and translation
blockers reach scoring. The local replay records zero Gym timeouts.
[Scale and placement decisions](../adr/0042-cq-solid-scale-copies-about-the-world-origin.md)

## Frozen inputs and results

The replay uses 300 pilot records, six matched arms of 30, two expansion
arms of 90 and two Qwen prompt probe arms of 30. Within each arm, records
join by official ID and program hash. Task metadata, STEP targets and
upstream grades match the val control at `bdb8a5c4` and the arris 0.13.0
control at `1837c5a`. The lifted local replay at `b621cd0` used an x86-64
AMD Ryzen 9 7950X with 32 logical CPUs, Python 3.12.3, glibc 2.39, arris
0.13.0, NumPy 2.3.4, reward version 1, four workers and a 60 s score
deadline.
[Val replay](benchcad-vision2code-workplane-val.md) ·
[Same-pin control](arris-0.13.0.md#vision2code-replay) ·
[Replay sequence](../../tools/benchcad/README.md#translation-replay)

A paired score requires an upstream score and both Gym geometry IoU and
field metrics for the same record. A useful pair has positive upstream
voxel IoU and positive Gym `voxel_iou_64`. Means include every record.
The before columns use the same-pin control.

| Cohort | Arm | Records | Scored upstream | Paired before → lifted | Useful before → lifted | Mean reward before → lifted |
|---|---|---:|---:|---:|---:|---:|
| Pilot | Qwen | 300 | 2 | 2 → 2 | 2 → 2 | −0.992214 → −0.992214 |
| Matched | Qwen | 30 | 0 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| Matched | Bonsai | 30 | 10 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| Matched | `gpt-6-luna` | 30 | 29 | 17 → 17 | 9 → 9 | −0.273552 → −0.273552 |
| Matched | `gpt-6.1-terra` | 30 | 30 | 30 → 30 | 29 → 29 | 0.216787 → 0.216787 |
| Matched | `gpt-6.2-sol` | 30 | 30 | 17 → 24 | 16 → 23 | −0.302026 → −0.021133 |
| Matched | `gpt-6.2-astra` | 30 | 30 | 25 → 27 | 24 → 26 | 0.007533 → 0.087094 |
| Expansion | `gpt-6.1-terra` | 90 | 89 | 82 → 82 | 76 → 76 | 0.154898 → 0.154898 |
| Expansion | `gpt-6.2-astra` | 90 | 90 | 77 → 82 | 76 → 81 | 0.058720 → 0.125657 |
| Qwen prompt probe | Default | 30 | 0 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| Qwen prompt probe | Compact | 30 | 0 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| **All arms** | | **720** | **310** | **250 → 264** | **232 → 246** | **−0.568023 → −0.544637** |

## Changed records

The pin changed the recorded arris version in all 720 rows and the score
in one. Matched Terra's `lobed_knob_008148_s20260505` went from sampled IoU
0.023255814 to exact IoU 0.024047244 and remained a useful pair. The lift
leaves this Terra row equal to the same-pin control. Matched Sol supplies a
different program for the same official ID and gains a useful pair from
the lift. Complete Gym rows compare equal to the same-pin control on 706
of 720 arm records.
[Pin score and interference probe](arris-0.13.0.md#vision2code-replay) ·
[All changed rows and per-arm digests](../../tests/fixtures/benchcad-vision2code/solid-scale/replay.json)

Each changed row went from an `unsupported_api` program status and
reward −1.0 to an `ok` program and score. All 14 are now paired and
useful. Gym computed exact IoU for all 14. Six are zero, and the largest
is 1.76 × 10⁻⁶. The predictions scale their parts to roughly a unit
maximum span and place them in unit coordinates. Exact IoU uses world
coordinates, and the field metric normalizes each body independently. For example,
the inspected Sol knob `lobed_knob_001098_s20260505` has a candidate
X extent of 1 and a target X extent of 80, with corresponding volumes
0.313005 and 164,933.83.
[Field metrics](../ARCHITECTURE.md#the-reward)

| Arm | Official record ID | First blocker before lift | Upstream voxel IoU | Gym exact IoU | Gym `voxel_iou_64` | Gym reward |
|---|---|---|---:|---:|---:|---:|
| Matched Sol | `lobed_knob_001098_s20260505` | `Solid.translate` | 0.9606 | 0 | 0.974261 | 0.186799 |
| Matched Sol | `lobed_knob_002911_s20260505` | `Solid.translate` | 0.9913 | 0 | 0.956776 | 0.224706 |
| Matched Sol | `lobed_knob_008148_s20260505` | `Solid.translate` | 0.9641 | 0 | 0.953411 | 0.187465 |
| Matched Sol | `lobed_knob_008476_s20260505` | `Solid.scale` | 0.9346 | 0 | 0.929950 | 0.193832 |
| Matched Sol | `phone_stand_004478_s20260505` | `Solid.scale` | 0.5704 | 1.76 × 10⁻⁶ | 0.570410 | 0.213850 |
| Matched Sol | `phone_stand_007788_s20260505` | `Solid.scale` | 0.0983 | 7.11 × 10⁻⁷ | 0.098297 | 0.213382 |
| Matched Sol | `phone_stand_007980_s20260505` | `Solid.translate` | 0.2299 | 3.68 × 10⁻⁷ | 0.229923 | 0.206740 |
| Matched Astra | `phone_stand_005924_s20260505` | `Solid.scale` | 0.7470 | 0 | 0.747121 | 0.190886 |
| Matched Astra | `phone_stand_007980_s20260505` | `Solid.scale` | 0.2903 | 4.44 × 10⁻⁷ | 0.290312 | 0.195950 |
| Expansion Astra | `phone_stand_001405_s20260505` | `Solid.scale` | 0.5907 | 6.68 × 10⁻⁷ | 0.590677 | 0.185071 |
| Expansion Astra | `phone_stand_001552_s20260505` | `Solid.scale` | 0.4404 | 0 | 0.440399 | 0.216725 |
| Expansion Astra | `phone_stand_004477_s20260505` | `Solid.scale` | 0.8767 | 1.33 × 10⁻⁶ | 0.876712 | 0.216111 |
| Expansion Astra | `phone_stand_005969_s20260505` | `Solid.scale` | 0.6398 | 4.09 × 10⁻⁷ | 0.639834 | 0.215388 |
| Expansion Astra | `phone_stand_010522_s20260505` | `Solid.scale` | 0.6066 | 1.01 × 10⁻⁶ | 0.606672 | 0.191053 |

Of the 310 upstream-scored records, 46 remain unpaired. At the program
stage, 37 return `unsupported_api` and nine return `arris_refusal`.
The most frequent first blockers are `Workplane.rotate` on ten records,
`Workplane.translate(list)` on nine and `cq.Plane` on six. The replay
record lists each unpaired upstream-scored row with its arm, official ID,
program hash, stage, status and diagnostic message.
[Replay record](../../tests/fixtures/benchcad-vision2code/solid-scale/replay.json)

## Local deadline probes

The lifted replay and both historical artifact roots contain zero Gym
timeouts. The frozen upstream scoring timeout on expansion Terra's
`lobed_knob_004155_s20260505` remains in the 720-record denominator.

The local timing CLI ran each selected ID from its full frozen bundle
on the replay machine. Each of the 14 candidate and target calls succeeded
with a 5 s deadline and 512 MiB worker memory limit. Each serial score
matches its full replay row. The four concurrent scores per ID all
match that ID's serial score digest. The smallest measured wall margins
were 4.618 s for program execution, 4.926 s for target loading and 55.680 s
for a concurrent score.

| Arm | Official record ID | Program (s) | Target (s) | Serial score (s) | Four concurrent scores (s) | Minimum concurrent score margin (s) |
|---|---|---:|---:|---:|---:|---:|
| Matched Sol | `lobed_knob_001098_s20260505` | 0.375 | 0.074 | 4.037 | 4.274–4.320 | 55.680 |
| Matched Sol | `lobed_knob_002911_s20260505` | 0.166 | 0.063 | 0.978 | 1.048–1.060 | 58.940 |
| Matched Sol | `lobed_knob_008148_s20260505` | 0.382 | 0.054 | 3.862 | 4.079–4.112 | 55.888 |
| Matched Sol | `lobed_knob_008476_s20260505` | 0.238 | 0.072 | 2.509 | 2.653–2.684 | 57.316 |
| Matched Sol | `phone_stand_004478_s20260505` | 0.143 | 0.015 | 0.254 | 0.271–0.273 | 59.727 |
| Matched Sol | `phone_stand_007788_s20260505` | 0.143 | 0.014 | 0.346 | 0.378–0.384 | 59.616 |
| Matched Sol | `phone_stand_007980_s20260505` | 0.157 | 0.020 | 0.320 | 0.346–0.355 | 59.645 |
| Matched Astra | `phone_stand_005924_s20260505` | 0.154 | 0.019 | 0.247 | 0.259–0.268 | 59.732 |
| Matched Astra | `phone_stand_007980_s20260505` | 0.151 | 0.018 | 0.302 | 0.334–0.335 | 59.665 |
| Expansion Astra | `phone_stand_001405_s20260505` | 0.151 | 0.019 | 0.296 | 0.321–0.326 | 59.674 |
| Expansion Astra | `phone_stand_001552_s20260505` | 0.159 | 0.020 | 0.233 | 0.250–0.252 | 59.748 |
| Expansion Astra | `phone_stand_004477_s20260505` | 0.154 | 0.013 | 0.334 | 0.362–0.377 | 59.623 |
| Expansion Astra | `phone_stand_005969_s20260505` | 0.147 | 0.014 | 0.252 | 0.267–0.276 | 59.724 |
| Expansion Astra | `phone_stand_010522_s20260505` | 0.149 | 0.017 | 0.270 | 0.293–0.298 | 59.702 |

## Cross-architecture verification

The three CI matrices ran on `plan/solid-scale` at
`721455ff3a8927eabe7be19ef831e1158d00d954`, with arris 0.13.0,
NumPy 2.3.4 and reward version 1. The gate jobs passed in 14m 20s on
x86-64 and 11m 55s on aarch64. The Vision2Code matrix adapted the val
workflow at `bdb8a5c4` to verify the scale replay.
[Val workflow](https://github.com/arris-labs/arris-gym/blob/bdb8a5c46fc38170a877975b45c37ed674c75513/.github/workflows/vision2code-workplane-val-replay.yml) ·
[C1 and gate run](https://github.com/arris-labs/arris-gym/actions/runs/47134514721) ·
[C2 fidelity run](https://github.com/arris-labs/arris-gym/actions/runs/47134514867) ·
[Vision2Code run](https://github.com/arris-labs/arris-gym/actions/runs/47134514939) ·
[x86-64 gate log](https://github.com/arris-labs/arris-gym/actions/runs/47134514721/job/144352830990) ·
[aarch64 gate log](https://github.com/arris-labs/arris-gym/actions/runs/47134514721/job/144352831272)

Every replay used four logical CPUs and four workers. The x86-64
`ubuntu-latest` jobs used Python 3.12.16 and glibc 2.43. The aarch64
`ubuntu-24.04-arm` jobs used Neoverse-N2, Python 3.12.3 and glibc 2.39.
Program deadlines were 30 s for C1 fidelity and CAD-Recode and 240 s for
BenchCAD. C1 rescore and Vision2Code used a 60 s score deadline.

| Replay | x86-64 CPU | x86-64 wall (s) | aarch64 wall (s) | Artifacts |
|---|---|---:|---:|---|
| C1 fidelity | AMD EPYC 9V74 | 61.09 | 42.84 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47134514721/artifacts/15737847608) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47134514721/artifacts/15739707459) |
| C1 rescore | AMD EPYC 7763 | 578.22 | 335.17 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47134514721/artifacts/15737758807) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47134514721/artifacts/15739422340) |
| C2 BenchCAD | Intel Xeon Platinum 8573C | 3700.68 | 2266.21 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47134514867/artifacts/15748360831) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47134514867/artifacts/15743692910) |
| C2 CAD-Recode | AMD EPYC 9V74 | 145.59 | 68.35 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47134514867/artifacts/15739232918) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47134514867/artifacts/15737822618) |
| Vision2Code | AMD EPYC 9V74 | 325.28 | 225.54 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47134514939/artifacts/15739957281) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47134514939/artifacts/15737643219) |

Wall times come from the artifact telemetry. Vision2Code times sum the
11 replay commands. Both artifact roots match the 11 committed Gym
and comparison digest pairs and preserve the frozen inputs across all
720 records. Both record 310 upstream scores, 264 paired scores,
246 useful pairs and zero Gym timeouts. The local four-way probes above
gave the 14 affected records margins of at least 4.618 s for program
execution, 4.926 s for target loading and 55.680 s for scoring. Those
margins and the prior same-pin CI probes on both architectures supported
running the full matrices directly.
[Verified per-arm digests](../../tests/fixtures/benchcad-vision2code/solid-scale/replay.json) ·
[Pin deadline probes](arris-0.13.0.md#deadline-probes)

C1 fidelity reproduced all 300 agreements. C1 rescore reproduced all
300 `ok` rows and exact IoUs. Both reports match the committed files
byte for byte on each architecture. The C2 checker verified both tables,
reach and arris reports and uncompressed oracle bytes on each
architecture. Both corpora have zero timeouts, unclassified rows or
in-subset `cq_bug` rows. The committed censuses give identical stem sets
under the pin control at `1837c5a` and the lifted subset, with reach of
15,656/17,900 on BenchCAD and 968/968 on CAD-Recode.
[C1 fixture](../../tests/fixtures/c1/README.md) ·
[BenchCAD fixture](../../tests/fixtures/c2/benchcad/README.md#the-table) ·
[CAD-Recode fixture](../../tests/fixtures/c2/cadrecode/README.md#the-table)

| Replay | Matching canonical table digest |
|---|---|
| C1 fidelity | `1d4c45df5c6fe1d78ed31d589a53cbfb79140f00bca0e963310715de4cd27295` |
| C1 rescore | `51725f9290e773ea691a977f590ee48dae4fe0dbf6dec046ce1489bca02f177e` |
| C2 BenchCAD | `c305ae84738b819ca4c69c17d9cc18de50fdd8216253fede8027c83f40928782` |
| C2 CAD-Recode | `deb1789fa4e1bfddbc108c3bb58bfb247ee3673221caa9f4637a62e8aa66153d` |

## Retirement verification

The retirement review added regressions for numeric subclass conversion
and for vector and solid subclasses and same-name impostors. The full
gate on the final repair at `1ea74bf` passed 4,526 tests. The focused
acceptance and artifact checks passed 361 tests. A fresh four-worker,
60 s replay reproduced all 22 Gym and comparison JSON files byte for
byte against both CI artifacts above.

The pinned C2 input ASTs contain no class declarations, scale calls or
`obj` keywords, and the committed censuses contain no `Solid.translate`
forms. The subclass and numeric-form repairs preserve the paths used
by C1 and C2. Their cross-architecture evidence is from `721455f`.
