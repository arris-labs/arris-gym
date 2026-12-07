# Vision2Code positional Vector translation replay

Positional `cq.Vector` arguments to `Workplane.translate` bring one frozen
Matched Bonsai phone stand to useful paired scoring. Across 720 Gym records
and 310 upstream scores, the local replay reaches 295 paired scores and 275
useful pairs. A useful pair has positive voxel IoU from both graders.
[Translation contract](../adr/0037-cq-translate-moves-the-current-solid-in-world-coordinates.md) ·
[Solid cut and cleanup control](benchcad-vision2code-solid-cut.md#verification-after-retirement-review)

## Local replay

The eleven-arm replay at `3987108` uses arris 0.13.0, reward version 1,
four workers, 5 s program and target deadlines and a 60 s scoring deadline.
All frozen program and target hashes match the control, and 719 Gym rows
reproduce field for field. The other ten arms reproduce both digests. The
mean Gym reward over all 720 records moves from −0.493965 to −0.492333.
[Replay sequence](../../tools/benchcad/README.md#translation-replay) ·
[Per-arm Gym and comparison digests, frozen-input digests and row diff](../../tests/fixtures/benchcad-vision2code/workplane-translate-vector/replay.json)

| Gym score status | Standalone cut control | Vector translation replay |
|---|---:|---:|
| `ok` | 295 | 296 |
| `unsupported_api` | 81 | 80 |
| `arris_refusal` | 10 | 10 |
| `runtime` | 5 | 5 |
| `syntax` | 329 | 329 |
| `timeout` | 0 | 0 |
| Total | 720 | 720 |

## Changed record and remaining blockers

The original `phone_stand_007980_s20260505` prediction advances from
`unsupported_api` at `Workplane.translate(call)` to `ok` with no
remaining blocker. The Vector replay reproduces the candidate body hash
and the entire Gym score of the tuple probe. The locked CadQuery oracle
also produces identical STEP data-section hashes for the Vector and tuple
programs.
[Oracle comparison, tuple probe and licence](../../tests/fixtures/translate/vector-probe/README.md)

| Upstream voxel IoU | Gym exact IoU | Gym voxel IoU at 64 | Gym reward |
|---:|---:|---:|---:|
| 0.0002 | 0.000001648792 | 0.000233168173 | 0.174811 |

Of the 310 upstream-scored records, 15 still lack a paired score. All 15
stop during program execution. Ten end at a kernel refusal. Six have
self-crossing profiles, three have tangent contacts within a lump, and
`lobed_knob_008476_s20260505` reaches its second fuse and reports
`kernel bug: one curve entered twice on a face was not found`. The other
five stop at an unsupported form.
[Remaining blockers by arm and record](../../tests/fixtures/benchcad-vision2code/workplane-translate-vector/replay.json) ·
[Reduced cylinder bridge](../../tests/fixtures/regression/cq-fuse-cylinder-bridge/)

| First unsupported form | Upstream-scored records |
|---|---:|
| `cq.Wire` | 2 |
| `Solid.makeLoft` | 1 |
| `Vector.normalized` | 1 |
| `Workplane.add` | 1 |

## Local deadline probe

The x86-64 probe uses the same deadlines. The standalone score and all
four concurrent scores reproduce the replay score digest
`394273c3853d566bd613c1eb1eb9566041b769bd6479771ca2ddcdcbc7f4c9a8`.
The table gives the seconds remaining at completion, rounded to three
decimal places.
[Full timing margins](../../tests/fixtures/benchcad-vision2code/workplane-translate-vector/replay.json)

| Record | Program | Target | Scoring | Minimum concurrent scoring |
|---|---:|---:|---:|---:|
| `phone_stand_007980_s20260505` | 4.831 | 4.979 | 59.716 | 59.702 |

## Cross-architecture verification

The diagnostic ref `plan/workplane-translate-vector` at `66e96a3` runs
on `ubuntu-latest` (x86-64) and `ubuntu-24.04-arm` (aarch64). The two
four-worker timing jobs reproduce the local score digest before the
matrices start.
[Timing, gate and replay run](https://github.com/arris-labs/arris-gym/actions/runs/47862483460)

| Architecture | Matched Bonsai record | Program margin (s) | Target margin (s) | Score margin (s) | Minimum concurrent score margin (s) | Artifacts |
|---|---|---:|---:|---:|---:|---|
| x86-64 | `phone_stand_007980_s20260505` | 4.634 | 4.874 | 59.553 | 59.263 | [Timing run](https://github.com/arris-labs/arris-gym/actions/runs/47862483460/artifacts/16078224721) |
| aarch64 | `phone_stand_007980_s20260505` | 4.758 | 4.974 | 59.484 | 59.430 | [Timing run](https://github.com/arris-labs/arris-gym/actions/runs/47862483460/artifacts/16076829657) |

Both gates pass. All 22 Vision2Code Gym and comparison files on each
runner match the local replay byte for byte. C1 reproduces the committed
reports with 300 fidelity agreements and 300 `ok` rescores, all with
exact IoU 1. C2 reaches 15,656 of 17,900 BenchCAD programs with 12,824
oracle agreements and all 968 CAD-Recode programs with 916 agreements.
Both corpora have zero timeouts, unclassified rows and in-subset
`cq_bug` rows. The C2 fidelity tables and oracle reports match the
standalone-cut controls byte for byte after decompression.
[Vision2Code digests](../../tests/fixtures/benchcad-vision2code/workplane-translate-vector/replay.json) ·
[C1 controls](../../tests/fixtures/c1/README.md) ·
[C2 controls](benchcad-vision2code-solid-cut.md#verification-after-retirement-review)

| Artifact | Canonical digest on both architectures |
|---|---|
| C1 fidelity | `1d4c45df5c6fe1d78ed31d589a53cbfb79140f00bca0e963310715de4cd27295` |
| C1 rescore | `51725f9290e773ea691a977f590ee48dae4fe0dbf6dec046ce1489bca02f177e` |
| C2 BenchCAD fidelity | `c305ae84738b819ca4c69c17d9cc18de50fdd8216253fede8027c83f40928782` |
| C2 BenchCAD oracle | `db298f073af368bc5a73f6856134cd0c8bcafa4bb3a9f6a7911de668fd49136b` |
| C2 CAD-Recode fidelity | `deb1789fa4e1bfddbc108c3bb58bfb247ee3673221caa9f4637a62e8aa66153d` |
| C2 CAD-Recode oracle | `8d28ce1199f0b98f0878bdd63789fcfed2ee2e2648178b9a7289b17f2c1f195f` |

The Vision2Code wall times sum the eleven replay commands.

| Replay | x86-64 CPU | aarch64 CPU | x86-64 wall (s) | aarch64 wall (s) | Artifacts |
|---|---|---|---:|---:|---|
| C1 fidelity | AMD EPYC 9V74 | Neoverse-N2 | 61.31 | 43.35 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47862483460/artifacts/16077968121) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47862483460/artifacts/16078799228) |
| C1 rescore | AMD EPYC 9V74 | Neoverse-N2 | 471.23 | 323.36 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47862483460/artifacts/16078609205) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47862483460/artifacts/16079222425) |
| C2 BenchCAD | AMD EPYC 9V74 | Neoverse-N2 | 3591.54 | 2235.03 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47862483460/artifacts/16083033656) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47862483460/artifacts/16081223525) |
| C2 CAD-Recode | Intel Xeon Platinum 8370C | Neoverse-N2 | 146.83 | 70.04 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47862483460/artifacts/16080045697) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47862483460/artifacts/16078288253) |
| Vision2Code | Intel Xeon 6973P-C | Neoverse-N2 | 273.16 | 235.37 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47862483460/artifacts/16076984716) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47862483460/artifacts/16078238920) |
