# Vision2Code standalone cut and cleanup replay

The local replay of eleven frozen arms reaches 294 paired scores and 274
useful pairs across 720 Gym records and 310 upstream scores. Two Matched
Luna knobs reach paired scoring after the lift to one-tool `Solid.cut`
and zero-argument `Solid.clean`. Both frozen upstream voxel IoUs are
zero, so neither new pair is useful.
[Solid cone and Boolean control](benchcad-vision2code-solid-fuse.md#verification-after-retirement-review) ·
[Probe and locked CadQuery evidence](../../tests/fixtures/solid-cut/README.md)

## Local replay

The replay at `2d225b1` uses arris 0.13.0, reward version 1, four workers,
5 s program and target deadlines and a 60 s scoring deadline. All frozen
program and target hashes match the control. Two Gym rows change and 718
reproduce exactly. Mean reward across all 720 records moves from −0.497295
to −0.493965.
[Commands](../../tools/benchcad/README.md#standalone-cut-and-cleanup-replay) ·
[Per-arm Gym and comparison digests, frozen-input digests and changed rows](../../tests/fixtures/benchcad-vision2code/solid-cut/replay.json)

| Gym score status | Solid fuse control | Solid cut and cleanup replay |
|---|---:|---:|
| `ok` | 293 | 295 |
| `unsupported_api` | 83 | 81 |
| `arris_refusal` | 10 | 10 |
| `runtime` | 5 | 5 |
| `syntax` | 329 | 329 |
| `timeout` | 0 | 0 |
| Total | 720 | 720 |

## Changed records and first blockers

Both Matched Luna records stopped at `Solid.cut(Solid)` in the control.
The first ends at the cut. The second runs `Solid.clean()` after the cut
and keeps the body bytes and score established by the cut. Both replay
rows finish `ok` at scoring with no remaining blocker.
[Binary cut](../adr/0045-cq-solid-cones-revolve-a-world-space-profile.md) ·
[Standalone cleanup](../adr/0046-cq-solid-clean-unifies-edge-selection-when-wrapped.md) ·
[Stage reports and scores](../../tests/fixtures/solid-cut/stages.jsonl)

| Record | Terminal operation | Gym exact IoU | Gym voxel IoU at 64 | Gym reward |
|---|---|---:|---:|---:|
| `lobed_knob_002911_s20260505` | `Solid.cut(Solid)` | 0 | 0.563077 | 0.191012 |
| `lobed_knob_008970_s20260505` | `Solid.clean()` | 0 | 0.381235 | 0.206832 |

Of the 310 upstream-scored records, 16 still lack a paired score. Ten
end at a kernel refusal, including the third Matched Luna knob
`lobed_knob_008476_s20260505` at its second fuse with
`kernel bug: one curve entered twice on a face was not found`. The six
unsupported rows stop at the forms below. All 16 stop during program
execution.
[Reduced cylinder bridge](../../tests/fixtures/regression/cq-fuse-cylinder-bridge/) ·
[All remaining blockers by arm and record](../../tests/fixtures/benchcad-vision2code/solid-cut/replay.json)

| First unsupported form | Upstream-scored records |
|---|---:|
| `cq.Wire` | 2 |
| `Solid.makeLoft` | 1 |
| `Vector.normalized` | 1 |
| `Workplane.add` | 1 |
| `Workplane.translate(call)` | 1 |

## Local deadline probes

The x86-64 probes use the same deadlines. Each of four concurrent scores
per record reproduces its replay score digest. The table gives the seconds
remaining at completion, rounded to three decimal places.
[Full wall-time margins and score digests](../../tests/fixtures/benchcad-vision2code/solid-cut/replay.json)

| Record | Program | Target | Scoring | Minimum concurrent scoring |
|---|---:|---:|---:|---:|
| `lobed_knob_002911_s20260505` | 4.751 | 4.936 | 57.717 | 57.601 |
| `lobed_knob_008970_s20260505` | 4.815 | 4.943 | 59.089 | 59.030 |

## Cross-architecture verification

The branch-scoped run uses `plan/solid-cut` at `bccd675` on
`ubuntu-latest` (x86-64) and `ubuntu-24.04-arm` (aarch64). The two timing
jobs finish before the Vision2Code, C1 and C2 jobs start. Each runner uses
four workers. Vision2Code and C1 rescore use 5 s program and target
deadlines and a 60 s scoring deadline. C1 fidelity and C2 CAD-Recode use
30 s program deadlines. C2 BenchCAD uses 240 s.
[Timing, gate and replay run](https://github.com/arris-labs/arris-gym/actions/runs/47713490200)

Both timing probes reproduce the local score digest on each runner,
including four concurrent scores per knob. The table gives seconds
remaining at completion.

| Architecture | Matched Luna record | Program margin (s) | Target margin (s) | Score margin (s) | Minimum concurrent score margin (s) | Artifacts |
|---|---|---:|---:|---:|---:|---|
| x86-64 | `lobed_knob_002911_s20260505` | 4.631 | 4.878 | 57.380 | 55.825 | [Timing run](https://github.com/arris-labs/arris-gym/actions/runs/47713490200/artifacts/16014521951) |
| x86-64 | `lobed_knob_008970_s20260505` | 4.692 | 4.888 | 58.764 | 58.059 | [Timing run](https://github.com/arris-labs/arris-gym/actions/runs/47713490200/artifacts/16014521951) |
| aarch64 | `lobed_knob_002911_s20260505` | 4.624 | 4.914 | 56.205 | 55.920 | [Timing run](https://github.com/arris-labs/arris-gym/actions/runs/47713490200/artifacts/16014481742) |
| aarch64 | `lobed_knob_008970_s20260505` | 4.715 | 4.927 | 58.213 | 58.087 | [Timing run](https://github.com/arris-labs/arris-gym/actions/runs/47713490200/artifacts/16014481742) |

Each runner's eleven Vision2Code Gym files and eleven comparison files
match the local replay byte for byte. The counts are 720 records, 310
upstream scores, 294 paired scores, 274 useful pairs and zero Gym
timeouts. The replay fixture records the per-arm digests.
[Per-arm digests](../../tests/fixtures/benchcad-vision2code/solid-cut/replay.json)

Both gates pass. C1 reproduces the committed artifacts byte for byte with
300 fidelity agreements and 300 `ok` rescores, all with exact IoU 1.
[Committed C1 fixtures](../../tests/fixtures/c1/README.md)

C2 BenchCAD reaches 15,656 of 17,900 with 12,824 oracle agreements.
C2 CAD-Recode reaches all 968 with 916 agreements. On both architectures,
the decompressed fidelity tables and oracle reports match the solid-fuse
control byte for byte. Each corpus has zero timeouts, unclassified rows
and in-subset `cq_bug` rows.
[Solid-fuse control](benchcad-vision2code-solid-fuse.md#verification-after-retirement-review)

| Replay | Canonical table digest on both architectures |
|---|---|
| C1 fidelity | `1d4c45df5c6fe1d78ed31d589a53cbfb79140f00bca0e963310715de4cd27295` |
| C1 rescore | `51725f9290e773ea691a977f590ee48dae4fe0dbf6dec046ce1489bca02f177e` |
| C2 BenchCAD | `c305ae84738b819ca4c69c17d9cc18de50fdd8216253fede8027c83f40928782` |
| C2 CAD-Recode | `deb1789fa4e1bfddbc108c3bb58bfb247ee3673221caa9f4637a62e8aa66153d` |

The Vision2Code wall times sum the eleven replay commands.

| Replay | x86-64 CPU | aarch64 CPU | x86-64 wall (s) | aarch64 wall (s) | Artifacts |
|---|---|---|---:|---:|---|
| C1 fidelity | AMD EPYC 9V74 | Neoverse-N2 | 69.26 | 40.71 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47713490200/artifacts/16014860666) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47713490200/artifacts/16014501091) |
| C1 rescore | AMD EPYC 9V74 | Neoverse-N2 | 476.91 | 329.26 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47713490200/artifacts/16014419391) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47713490200/artifacts/16014786285) |
| C2 BenchCAD | Intel Xeon 6975P-C | Neoverse-N2 | 2833.97 | 2229.94 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47713490200/artifacts/16016670153) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47713490200/artifacts/16015634289) |
| C2 CAD-Recode | AMD EPYC 7763 | Neoverse-N2 | 143.65 | 76.27 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47713490200/artifacts/16014616338) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47713490200/artifacts/16014007849) |
| Vision2Code | AMD EPYC 9V45 | Neoverse-N2 | 260.39 | 235.79 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47713490200/artifacts/16014427734) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47713490200/artifacts/16013953240) |

### Verification after retirement review

The repair in `8a4a8d0` declares the one- and two-tool overloads of
`Solid.cut`. The decorated runtime implementation and census forms are
identical to the implementation used for the first run. The local replay
at the repaired commit reproduces all 22 Gym and comparison files byte
for byte. The strict mypy regression checks the refused three-tool call.
[Typed overloads](../../src/arris_gym/cq/_solid.py)

The rerun at `c6837ff` reproduces the same Vision2Code artifacts and C1 and
C2 canonical digests on both architectures. Both timing jobs reproduce
the local score digests before the matrices start. The minimum margin is
4.621 s for program execution, 4.879 s for target reading and 55.729 s
for a concurrent score.
[Verification rerun](https://github.com/arris-labs/arris-gym/actions/runs/47720547047)

The Vision2Code wall times sum the eleven replay commands.

| Replay | x86-64 CPU | aarch64 CPU | x86-64 wall (s) | aarch64 wall (s) | Artifacts |
|---|---|---|---:|---:|---|
| C1 fidelity | AMD EPYC 9V45 | Neoverse-N2 | 50.32 | 44.28 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47720547047/artifacts/16017053966) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47720547047/artifacts/16017466148) |
| C1 rescore | AMD EPYC 7763 | Neoverse-N2 | 585.39 | 325.40 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47720547047/artifacts/16017109277) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47720547047/artifacts/16016922935) |
| C2 BenchCAD | AMD EPYC 7763 | Neoverse-V3 | 4277.59 | 1853.95 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47720547047/artifacts/16020048987) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47720547047/artifacts/16018378460) |
| C2 CAD-Recode | AMD EPYC 9V74 | Neoverse-N2 | 125.97 | 76.92 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47720547047/artifacts/16017416488) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47720547047/artifacts/16017730629) |
| Vision2Code | AMD EPYC 7763 | Neoverse-N2 | 410.64 | 235.26 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47720547047/artifacts/16018075693) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47720547047/artifacts/16018105274) |
