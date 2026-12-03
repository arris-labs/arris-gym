# BenchCAD Vision2Code `Workplane.translate(list)` replay

The four-worker offline replay raises paired scores from 274 to 276 and
useful pairs from 256 to 258 across the 720 frozen arm records. All 12
changes are in Matched Bonsai. The other 708 Gym rows match the rotation
control field for field. The replay has 310 upstream scores and zero Gym
timeouts.
[Translation semantics](../adr/0037-cq-translate-moves-the-current-solid-in-world-coordinates.md) ·
[Rotation control artifacts](benchcad-vision2code-workplane-rotate.md#cross-architecture-verification)

## Frozen inputs and results

The local replay used the implementation captured in `869bb0f` on an
x86-64 AMD Ryzen 9 7950X with 32 logical CPUs, Python 3.12.3, glibc 2.39,
arris 0.13.0, NumPy 2.3.4 and reward version 1. It used the frozen programs,
STEP targets and upstream grades from the 11-arm replay sequence at a 60 s
score deadline.
The verifier joins the rotation artifacts by arm, official record ID and
program hash. It checks canonical input hashes, both Gym and comparison
digests per arm, full before and after rows for all 12 changes and
remaining first blockers for upstream-scored records.
[Replay sequence](../../tools/benchcad/README.md#translation-replay) ·
[Replay fixture](../../tests/fixtures/benchcad-vision2code/workplane-translate-list/replay.json) ·
[Offline verifier](../../tests/test_benchcad_workplane_translate_list_replay.py)

A paired score requires an upstream score and both Gym geometry IoU and
field metrics for the same record. A useful pair requires positive
upstream voxel IoU and positive Gym `voxel_iou_64`. Mean rewards include
every record. Before columns use the rotation control.

| Arms | Records | Scored upstream | Paired before → after | Useful before → after | Mean reward before → after |
|---|---:|---:|---:|---:|---:|
| Matched Bonsai | 30 | 10 | 0 → 2 | 0 → 2 | −1.000000 → −0.921698 |
| Other ten arms | 690 | 300 | 274 → 274 | 256 → 256 | −0.507279 → −0.507279 |
| **All arms** | **720** | **310** | **274 → 276** | **256 → 258** | **−0.527809 → −0.524546** |

Run the verifier with the translation replay directory and the
corresponding rotation artifact root to check every Gym row.

```sh
BENCHCAD_WORKPLANE_TRANSLATE_LIST_BEFORE="$control" \
  BENCHCAD_WORKPLANE_TRANSLATE_LIST_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_workplane_translate_list_replay.py
```

## Changed records

Two solid cases move from `unsupported_api` and reward −1.0 to an
`ok` program and score. Both use the exact IoU route. The venturi tube
has zero world-space overlap and positive `voxel_iou_64`, which
normalizes the bodies independently.
[Field metrics](../ARCHITECTURE.md#the-reward)

| Official record ID | Upstream voxel IoU | Gym exact IoU | Gym `voxel_iou_64` | Gym reward |
|---|---:|---:|---:|---:|
| `phone_stand_007788_s20260505` | 0.0316 | 3.4581 × 10⁻⁵ | 0.031622 | 0.191881 |
| `venturi_tube_006562_s20260505` | 0.1439 | 0 | 0.142763 | 0.157169 |

Seven upstream-scored wire cases reach
`Workplane.translate on a stack without a solid`. Gym ends at the
program stage with `unsupported_api` and reward −1.0 on those seven
records and on the three whose upstream outcome is `export_error`.

| Official record ID with upstream export error | Gym first blocker |
|---|---|
| `lobed_knob_007888_s20260505` | `Workplane.translate on a stack without a solid` |
| `phone_stand_000985_s20260505` | `Workplane.translate on a stack without a solid` |
| `venturi_tube_002456_s20260505` | `Workplane.rotate(call, num)` |

Of the 310 upstream-scored records, 34 remain unpaired, all at the
program stage. Gym records 25 `unsupported_api` and nine `arris_refusal`
rows among them. The most frequent first blockers are the translation
stack refusal on seven records, `cq.Plane` on six, and `Solid.fuse` and
`Solid.makeCone` on three each.

## Local deadline probes

The timing CLI used the full frozen Matched Bonsai bundle for each
changed record. Program and target calls had 5 s deadlines and a
512 MiB worker memory limit. All 12 targets loaded successfully, and all
program statuses and program, candidate, target and STEP hashes match
the replay. Scoring ran on the two successful programs under the 60 s
deadline. The serial scores match the replay score digests, and all
four concurrent scores for each record reproduce the serial digest.

| Official record ID | Program (s) | Target (s) | Serial score (s) | Four concurrent scores (s) |
|---|---:|---:|---:|---:|
| `lobed_knob_007888_s20260505` | 0.153 | 0.083 | — | — |
| `phone_stand_000985_s20260505` | 0.147 | 0.020 | — | — |
| `phone_stand_003541_s20260505` | 0.144 | 0.014 | — | — |
| `phone_stand_004217_s20260505` | 0.143 | 0.016 | — | — |
| `phone_stand_004478_s20260505` | 0.145 | 0.015 | — | — |
| `phone_stand_004697_s20260505` | 0.147 | 0.019 | — | — |
| `phone_stand_005924_s20260505` | 0.151 | 0.019 | — | — |
| `phone_stand_007788_s20260505` | 0.170 | 0.015 | 0.319 | 0.326–0.379 |
| `phone_stand_009177_s20260505` | 0.153 | 0.016 | — | — |
| `phone_stand_010322_s20260505` | 0.155 | 0.021 | — | — |
| `venturi_tube_002456_s20260505` | 0.178 | 0.106 | — | — |
| `venturi_tube_006562_s20260505` | 0.193 | 0.089 | 1.269 | 1.278–1.324 |

| Official record ID | Matching serial, concurrent and replay score digest |
|---|---|
| `phone_stand_007788_s20260505` | `6c2d799d9b09305ade15e2083668b080e91261262d4c49675974bc3fa54640bf` |
| `venturi_tube_006562_s20260505` | `9ba705f91ac47d01debab6d1925d7cdb89333824a365fa3636304425d293b888` |

The smallest measured margins were 4.807 s for program execution,
4.894 s for target loading and 58.676 s for concurrent scoring. The
local probes found no changed record close to a deadline.

## Cross-architecture verification

The three matrices ran on `plan/workplane-translate-list` at
`93b2394c197955216ac830b5576c51caae44b892`, with arris 0.13.0,
NumPy 2.3.4 and reward version 1. Both gate jobs passed in 12m 16s
on x86-64 and 12m 34s on aarch64. The local timing margins supported
running the full matrices directly.
[Vision2Code workflow](https://github.com/arris-labs/arris-gym/blob/93b2394c197955216ac830b5576c51caae44b892/.github/workflows/vision2code-workplane-translate-list-replay.yml) ·
[Vision2Code run](https://github.com/arris-labs/arris-gym/actions/runs/47219701889) ·
[C1 and gate run](https://github.com/arris-labs/arris-gym/actions/runs/47219701771) ·
[C2 fidelity run](https://github.com/arris-labs/arris-gym/actions/runs/47219701634) ·
[x86-64 gate log](https://github.com/arris-labs/arris-gym/actions/runs/47219701771/job/144658391046) ·
[aarch64 gate log](https://github.com/arris-labs/arris-gym/actions/runs/47219701771/job/144658391164)

Every replay used four logical CPUs and four workers. The x86-64
`ubuntu-latest` jobs used Python 3.12.16 and glibc 2.43. The aarch64
`ubuntu-24.04-arm` jobs used Neoverse-N2, Python 3.12.3 and glibc 2.39.
C1 fidelity and CAD-Recode used 30 s program deadlines, and BenchCAD
used 240 s. C1 rescore and Vision2Code used 60 s scoring deadlines.
The wall times come from the artifact logs. The Vision2Code wall times
sum the eleven replay commands.

| Replay | x86-64 CPU | x86-64 wall (s) | aarch64 wall (s) | Artifacts |
|---|---|---:|---:|---|
| C1 fidelity | AMD EPYC 9V74 | 66.57 | 37.84 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47219701771/artifacts/15782340105) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47219701771/artifacts/15782600406) |
| C1 rescore | AMD EPYC 7763 | 590.10 | 329.44 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47219701771/artifacts/15782610987) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47219701771/artifacts/15781641558) |
| C2 BenchCAD | AMD EPYC 9V45 | 2569.83 | 2236.29 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47219701634/artifacts/15784102206) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47219701634/artifacts/15783552180) |
| C2 CAD-Recode | AMD EPYC 9V74 | 154.26 | 66.74 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47219701634/artifacts/15782026541) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47219701634/artifacts/15781391449) |
| Vision2Code | AMD EPYC 9V74 | 362.61 | 228.90 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47219701889/artifacts/15781995992) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47219701889/artifacts/15782190480) |

All 22 Vision2Code Gym and comparison JSON files match byte for byte
across both architectures and the local replay. On each architecture
the verifier matches the 12 changed rows to the committed fixture
and the other 708 Gym rows to the corresponding rotation artifacts.
The totals are 276 paired scores, 258 useful pairs and zero Gym
timeouts across 720 records.
[Per-arm digests and changed rows](../../tests/fixtures/benchcad-vision2code/workplane-translate-list/replay.json) ·
[Offline verifier](../../tests/test_benchcad_workplane_translate_list_replay.py)

C1 fidelity reproduces its 300 agreements. C1 rescore reproduces
300 `ok` rows and exact IoUs of 1.0. The compared C1 artifacts match
the committed files byte for byte on both architectures.
[C1 fixture](../../tests/fixtures/c1/README.md)

C2's reach stems match the rotation control. BenchCAD reaches 15,656
of 17,900 with 12,824 agreements, and CAD-Recode reaches all 968 with
916 agreements. Both architectures reproduce the rotation fidelity rows,
reach reports, arris reports and decompressed oracle data for both
corpora. The C2 tables have zero timeouts, unclassified rows and
in-subset `cq_bug` rows.
[BenchCAD fixture](../../tests/fixtures/c2/benchcad/README.md#the-table) ·
[CAD-Recode fixture](../../tests/fixtures/c2/cadrecode/README.md#the-table) ·
[Rotation CI evidence](benchcad-vision2code-workplane-rotate.md#cross-architecture-verification)

| Replay | Matching canonical table digest |
|---|---|
| C1 fidelity | `1d4c45df5c6fe1d78ed31d589a53cbfb79140f00bca0e963310715de4cd27295` |
| C1 rescore | `51725f9290e773ea691a977f590ee48dae4fe0dbf6dec046ce1489bca02f177e` |
| C2 BenchCAD | `c305ae84738b819ca4c69c17d9cc18de50fdd8216253fede8027c83f40928782` |
| C2 CAD-Recode | `deb1789fa4e1bfddbc108c3bb58bfb247ee3673221caa9f4637a62e8aa66153d` |
