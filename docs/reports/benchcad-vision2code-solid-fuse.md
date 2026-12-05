# Vision2Code solid cone and Boolean replay

The eleven frozen arms retain 720 Gym records and 310 upstream scores.
The five-argument cone and measured standalone Boolean forms bring all
three venturi predictions to useful paired scoring. The local replay
has 292 paired scores, 274 useful pairs and zero Gym timeouts.
[Explicit-plane control](benchcad-vision2code-cq-plane.md) ·
[Probe and locked CadQuery evidence](../../tests/fixtures/solid-fuse/README.md)

## Local replay

The offline sequence uses four workers, 5 s program and target deadlines
and a 60 s scoring deadline. The comparison verifies each arm's frozen
program and target hashes against the control. Six Gym rows change and
714 Gym rows reproduce exactly. The mean reward across all 720 records
moves from −0.502870 to −0.497295.
[Commands](../../tools/benchcad/README.md#solid-cone-and-boolean-replay) ·
[Per-arm digests and changed rows](../../tests/fixtures/benchcad-vision2code/solid-fuse/replay.json)

| Gym score status | Explicit-plane control | Solid cone and Boolean replay |
|---|---:|---:|
| `ok` | 290 | 293 |
| `unsupported_api` | 87 | 83 |
| `arris_refusal` | 9 | 10 |
| `runtime` | 5 | 5 |
| `syntax` | 329 | 329 |
| Total | 720 | 720 |

## Changed records and first blockers

| Arm | Record | Control blocker | Replay outcome |
|---|---|---|---|
| Matched Sol | `venturi_tube_009069_s20260505` | `Solid.makeCone` | Paired score after cone, binary fuse and Workplane cut |
| Expansion Terra | `venturi_tube_005998_s20260505` | `Solid.makeCone` | Paired score after cone, four-tool fuse and two-tool cut |
| Expansion Terra | `venturi_tube_001778_s20260505` | `Solid.makeCone` | Paired score after cone and existing Workplane operations |
| Matched Luna | `lobed_knob_002911_s20260505` | `Solid.fuse` | `unsupported_api` at `Solid.cut(Solid)` |
| Matched Luna | `lobed_knob_008970_s20260505` | `Solid.fuse` | `unsupported_api` at `Solid.cut(Solid)` |
| Matched Luna | `lobed_knob_008476_s20260505` | `Solid.fuse` | `arris_refusal` at the second fuse |

The knob refusal is `kernel bug: one curve entered twice on a face was not found`.
Of the 18 upstream-scored records without a paired score, ten end
`arris_refusal` and eight end `unsupported_api`. The replay fixture
keeps each record's first blocker.
[Reduced cylinder bridge](../../tests/fixtures/regression/cq-fuse-cylinder-bridge/) ·
[Remaining blockers by arm](../../tests/fixtures/benchcad-vision2code/solid-fuse/replay.json)

## Local deadline probes

The `timing.py --record-id` runs check the six changed records.
The minimum wall-time margins are 4.747 s for program execution, 4.896 s
for target reading and 56.638 s for scoring. For the three scoring
records, each of four concurrent scores reproduces the replay score's
digest. The minimum concurrent scoring margin is 56.379 s.
[Timing margins and score digests](../../tests/fixtures/benchcad-vision2code/solid-fuse/replay.json)

## Cross-architecture verification

The three matrices ran on `plan/solid-fuse` at `a4f4edf` on
`ubuntu-latest` (x86-64) and `ubuntu-24.04-arm` (aarch64).
The replay uses four workers. Vision2Code and C1 rescore use 5 s
program and target deadlines and a 60 s scoring deadline. C1 fidelity
and C2 CAD-Recode use 30 s program deadlines. C2 BenchCAD uses 240 s.
[Gate and C1 runs](https://github.com/arris-labs/arris-gym/actions/runs/47490832815) ·
[C2 run](https://github.com/arris-labs/arris-gym/actions/runs/47490832874) ·
[Vision2Code run](https://github.com/arris-labs/arris-gym/actions/runs/47490832853)

The 22 Vision2Code Gym and comparison JSON files match the local
replay byte for byte on both architectures. Each runner reproduces
292 paired scores, 274 useful pairs and zero Gym timeouts.

C1 reproduces all 300 fidelity agreements and 300 `ok` rescores,
each with exact IoU 1. The fidelity and rescore artifacts match the
committed tables byte for byte.
[C1 fixtures](../../tests/fixtures/c1/README.md)

C2 BenchCAD reaches 15,656 of 17,900 with 12,824 oracle agreements.
C2 CAD-Recode reaches all 968 with 916 agreements. Both corpora match the
explicit-plane control on each architecture, including the decompressed
fidelity tables and oracle reports. Each run has zero timeouts,
unclassified rows and in-subset `cq_bug` rows.

| Replay | Matching canonical table digest |
|---|---|
| C1 fidelity | `1d4c45df5c6fe1d78ed31d589a53cbfb79140f00bca0e963310715de4cd27295` |
| C1 rescore | `51725f9290e773ea691a977f590ee48dae4fe0dbf6dec046ce1489bca02f177e` |
| C2 BenchCAD | `c305ae84738b819ca4c69c17d9cc18de50fdd8216253fede8027c83f40928782` |
| C2 CAD-Recode | `deb1789fa4e1bfddbc108c3bb58bfb247ee3673221caa9f4637a62e8aa66153d` |

The Vision2Code wall times sum the eleven replay commands.

| Replay | x86-64 CPU | aarch64 CPU | x86-64 wall (s) | aarch64 wall (s) | Artifacts |
|---|---|---|---:|---:|---|
| C1 fidelity | AMD EPYC 9V74 | Neoverse-N2 | 61.22 | 42.36 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47490832815/artifacts/15920049238) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47490832815/artifacts/15920337738) |
| C1 rescore | AMD EPYC 9V45 | Neoverse-N2 | 348.05 | 333.09 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47490832815/artifacts/15920347985) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47490832815/artifacts/15920745988) |
| C2 BenchCAD | AMD EPYC 9V74 | Neoverse-N2 | 3542.11 | 2220.25 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47490832874/artifacts/15923005674) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47490832874/artifacts/15921473727) |
| C2 CAD-Recode | Intel Xeon 6975P-C | Neoverse-N2 | 87.29 | 67.56 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47490832874/artifacts/15920198017) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47490832874/artifacts/15920835003) |
| Vision2Code | AMD EPYC 9V74 | Neoverse-N2 | 342.21 | 236.20 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47490832853/artifacts/15920552853) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47490832853/artifacts/15920750777) |

### Verification after retirement review

The repair in `547416e` counts infix operations on known vectors in
the census and refuses a parallel edge selection when the conical
seam's meridian can change which edges it keeps. Cone construction
keeps the same body bytes. The local replay reproduces all 22 Gym and
comparison files byte for byte. The pinned C2 corpus census records and
reachable stems also match before and after the repair.
[Vector regression](../../tests/fixtures/regression/census-vector-bool-multiplication/) ·
[Conical seam regression](../../tests/fixtures/regression/cq-oblique-cone-parallel-seam/)

The rerun at `eafea0d` reproduces the same Vision2Code artifacts and
C1 and C2 canonical table digests on both architectures. The C2 reach
and agreement counts remain unchanged, with zero timeouts,
unclassified rows and in-subset `cq_bug` rows.
[Gate and C1 rerun](https://github.com/arris-labs/arris-gym/actions/runs/47498385963) ·
[C2 rerun](https://github.com/arris-labs/arris-gym/actions/runs/47498385742) ·
[Vision2Code rerun](https://github.com/arris-labs/arris-gym/actions/runs/47498385730)

The Vision2Code wall times sum the eleven replay commands.

| Replay | x86-64 CPU | aarch64 CPU | x86-64 wall (s) | aarch64 wall (s) | Artifacts |
|---|---|---|---:|---:|---|
| C1 fidelity | AMD EPYC 7763 | Neoverse-V3 | 72.86 | 38.91 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47498385963/artifacts/15924090749) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47498385963/artifacts/15924165069) |
| C1 rescore | AMD EPYC 9V45 | Neoverse-N2 | 349.02 | 334.71 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47498385963/artifacts/15923877126) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47498385963/artifacts/15923508094) |
| C2 BenchCAD | AMD EPYC 7763 | Neoverse-N2 | 4258.54 | 2260.82 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47498385742/artifacts/15925858994) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47498385742/artifacts/15924733075) |
| C2 CAD-Recode | AMD EPYC 9V45 | Neoverse-N2 | 87.15 | 74.69 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47498385742/artifacts/15923761649) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47498385742/artifacts/15923876357) |
| Vision2Code | AMD EPYC 9V74 | Neoverse-N2 | 337.91 | 228.88 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47498385730/artifacts/15923219472) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47498385730/artifacts/15924200414) |
