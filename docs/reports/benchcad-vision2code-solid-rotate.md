# Vision2Code standalone solid rotation replay

Standalone `Solid.rotate` brings the frozen Matched Luna phone stand to
paired scoring. Across 720 Gym records and 310 upstream scores, the
replay yields **297 paired scores and 276 useful pairs**, up from 296 and
276. Luna's normalized voxel IoU at 64 is zero from both graders. A
useful pair requires a positive voxel IoU from both graders.
[Rotation contract](../adr/0043-cq-workplane-rotate-turns-the-current-solid-about-a-world-line.md#amendment-of-2026-12-08) ·
[Standalone wire control](benchcad-vision2code-cq-wire.md)

## Local replay

The eleven-arm replay at `f8b8afb` uses arris 0.13.0, reward version 1,
four workers, 5 s program and target deadlines and a 60 s scoring
deadline. The eleven commands took a combined 165.68 s on an AMD
Ryzen 9 7950X (x86-64, 32 logical CPUs, Python 3.12.3, glibc 2.39).
All frozen inputs match the control. Only the Luna row changes, and
the other 719 Gym rows agree field for field. Both canonical digests
change for the Matched Luna arm. The other ten arms reproduce both
digests. Mean Gym reward over all 720 records moves from −0.490678 to
−0.489008.
[Replay sequence](../../tools/benchcad/README.md#translation-replay) ·
[x86-64 control artifact](https://github.com/arris-labs/arris-gym/actions/runs/47934364750/artifacts/16112810495) ·
[Frozen input hashes, both rows, remaining blockers and all per-arm digests](../../tests/fixtures/benchcad-vision2code/solid-rotate/replay.json)

| Gym score status | Standalone wire control | Standalone rotation replay |
|---|---:|---:|
| `ok` | 297 | 298 |
| `unsupported_api` | 79 | 78 |
| `arris_refusal` | 10 | 10 |
| `runtime` | 5 | 5 |
| `syntax` | 329 | 329 |
| `timeout` | 0 | 0 |
| Total | 720 | 720 |

## Matched Luna phone stand

The frozen `phone_stand_007788_s20260505` completes both rotations
and the final fuse. Its body digest equals that of the diagnostic
program that wraps both rotation receivers in `Workplane` and unwraps
each copy with `.val()`. Both Gym bodies have one checked solid with
14 planar faces and volume `0.024363246022858505`. The locked oracle
for the original reports volume `0.024363246022858488`. Volume, area,
centroid and bounds agree under ADR-0005. The frozen original and the
diagnostic edit yield identical scores against the same target.
[Program provenance, diagnostic score and oracle measures](../../tests/fixtures/solid-rotate/README.md#frozen-matched-luna-phone-stand) ·
[Agreement tolerance](../adr/0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)

| Matched Luna | Gym status | Upstream voxel IoU at 64 | Gym exact IoU | Gym voxel IoU at 64 | Gym reward |
|---|---|---:|---:|---:|---:|
| Standalone wire control | `unsupported_api` at `Solid.rotate` | 0 | — | — | −1 |
| Standalone rotation replay | `ok` | 0 | 1.876292898954676e−7 | 0 | 0.20218979850253974 |

Of the 310 upstream-scored records, 13 still lack a paired score.
All stop during program execution. Ten reach kernel refusals. Six
have self-crossing profiles, three have tangent contacts within a
lump, and the second fuse in `lobed_knob_008476_s20260505` reports
`kernel bug: one curve entered twice on a face was not found`.
[Remaining blockers by arm and record](../../tests/fixtures/benchcad-vision2code/solid-rotate/replay.json) ·
[Reduced cylinder bridge](../../tests/fixtures/regression/cq-fuse-cylinder-bridge/)

| First unsupported form | Upstream-scored records |
|---|---:|
| `Solid.makeLoft` | 1 |
| `Vector.normalized` | 1 |
| `Workplane.add` | 1 |

## Local deadline probe

The standalone score and each of the four concurrent scores reproduce
the Matched Luna replay score digest
`9950b4208f3f6ad7047ae3219cc34d6d6635146489a35d0bbd11185f6daab3cc`.
The table gives seconds remaining at completion, rounded to three
decimal places. The diagnostic fixture recorded geometry and scores.
The frozen original replay supplies the timing measurements.
[Full timing margins](../../tests/fixtures/benchcad-vision2code/solid-rotate/replay.json)

| Record | Program | Target | Scoring | Minimum concurrent scoring |
|---|---:|---:|---:|---:|
| `phone_stand_007788_s20260505` | 4.822 | 4.968 | 59.556 | 59.541 |

```sh
uv run --locked --offline python tools/benchcad/timing.py "$root/matched/gpt-6-luna" \
  --record-id phone_stand_007788_s20260505
BENCHCAD_SOLID_ROTATE_BEFORE="$control" BENCHCAD_SOLID_ROTATE_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_solid_rotate_replay.py
```

## Cross-architecture verification

All 14 jobs pass at `e44fe545fc2d` on `plan/solid-rotate`. The two
Vision2Code jobs reproduce the local `rescore.json` and
`comparison.json` byte for byte for all eleven arms. Both artifact
sets pass the row comparison against the standalone wire control.
The timing jobs use four logical CPUs and four workers on an Intel
Xeon 6975P-C (x86-64) and an Arm Neoverse-N2 (aarch64). The program
and target deadlines are 5 s and the score deadline is 60 s. Each
of the four concurrent scores matches Luna's local score digest.
[GitHub Actions run](https://github.com/arris-labs/arris-gym/actions/runs/48015357244)

| Architecture | Program margin (s) | Target margin (s) | Score margin (s) | Smallest concurrent score margin (s) | Artifact |
|---|---:|---:|---:|---:|---|
| x86-64 | 4.772 | 4.957 | 59.524 | 59.239 | [Luna timing](https://github.com/arris-labs/arris-gym/actions/runs/48015357244/artifacts/16147700866) |
| aarch64 | 4.756 | 4.979 | 59.440 | 59.345 | [Luna timing](https://github.com/arris-labs/arris-gym/actions/runs/48015357244/artifacts/16145649848) |

C1 reproduces 300 fidelity agreements and 300 exact-IoU-1 scores.
C2 uses four workers with a 240 s program deadline for BenchCAD
and 30 s for CAD-Recode. BenchCAD reproduces 15,656 reachable
programs out of 17,900 and 12,824 agreements. CAD-Recode reproduces
reach of 968 out of 968 and 916 agreements. Both corpora reproduce
their committed oracle reports and have zero unclassified rows,
timeouts and in-subset `cq_bug` rows.

| Artifact | Canonical digest on both architectures |
|---|---|
| C1 fidelity | `1d4c45df5c6fe1d78ed31d589a53cbfb79140f00bca0e963310715de4cd27295` |
| C1 rescore | `51725f9290e773ea691a977f590ee48dae4fe0dbf6dec046ce1489bca02f177e` |
| C2 BenchCAD fidelity | `c305ae84738b819ca4c69c17d9cc18de50fdd8216253fede8027c83f40928782` |
| C2 BenchCAD oracle | `db298f073af368bc5a73f6856134cd0c8bcafa4bb3a9f6a7911de668fd49136b` |
| C2 CAD-Recode fidelity | `deb1789fa4e1bfddbc108c3bb58bfb247ee3673221caa9f4637a62e8aa66153d` |
| C2 CAD-Recode oracle | `8d28ce1199f0b98f0878bdd63789fcfed2ee2e2648178b9a7289b17f2c1f195f` |

The replay jobs use four logical CPUs and four workers. On x86-64,
they use Python 3.12.16 and glibc 2.43. On aarch64, they use Python
3.12.3 and glibc 2.39. BenchCAD runs on AMD EPYC 9V74 and Arm
Neoverse-N2, and Vision2Code runs on AMD EPYC 7763 and Arm
Neoverse-V3. Each artifact includes its machine settings. The
Vision2Code wall times sum the eleven replay commands.

| Replay | x86-64 wall (s) | aarch64 wall (s) | Artifacts |
|---|---:|---:|---|
| C1 fidelity | 75.34 | 41.11 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/48015357244/artifacts/16147222397) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/48015357244/artifacts/16147441723) |
| C1 rescore | 357.90 | 262.55 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/48015357244/artifacts/16148195567) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/48015357244/artifacts/16147419373) |
| C2 BenchCAD | 4517.62 | 2228.05 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/48015357244/artifacts/16152802377) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/48015357244/artifacts/16148109559) |
| C2 CAD-Recode | 135.50 | 77.40 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/48015357244/artifacts/16147956258) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/48015357244/artifacts/16146828467) |
| Vision2Code | 418.84 | 179.18 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/48015357244/artifacts/16146809313) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/48015357244/artifacts/16148315201) |

## Verification after retirement review

The review found that validating arguments and formatting refusals could
evaluate a custom type attribute or keyword formatter and return `runtime`.
The repair in `7e2e664` classifies standalone rotation arguments by
their actual types and reads keyword names as stored strings. The
regressions assert `unsupported_api` naming `Solid.rotate`.
[Argument type regression](../../tests/fixtures/regression/cq-solid-rotate-class-property/) ·
[Keyword name regression](../../tests/fixtures/regression/cq-solid-rotate-keyword-name/)

Both hosted gates pass in the follow-up run at `01613b970ea0`.
All 44 replay JSON files match the full run byte for byte. The four
concurrent timing scores on each architecture match Luna's committed score digest.
Both replay jobs use four logical CPUs and four workers. The x86-64
replay uses AMD EPYC 9V74, Python 3.12.16 and glibc 2.43. The
aarch64 replay uses Arm Neoverse-V3, Python 3.12.3 and glibc 2.39.
[Follow-up run](https://github.com/arris-labs/arris-gym/actions/runs/48031924268) ·
[x86-64 replay](https://github.com/arris-labs/arris-gym/actions/runs/48031924268/artifacts/16154734303) ·
[aarch64 replay](https://github.com/arris-labs/arris-gym/actions/runs/48031924268/artifacts/16154372234)

| Architecture | Program margin (s) | Target margin (s) | Score margin (s) | Smallest concurrent score margin (s) | Artifact |
|---|---:|---:|---:|---:|---|
| x86-64 | 4.639 | 4.880 | 59.495 | 59.163 | [Luna timing](https://github.com/arris-labs/arris-gym/actions/runs/48031924268/artifacts/16154831216) |
| aarch64 | 4.753 | 4.980 | 59.450 | 59.342 | [Luna timing](https://github.com/arris-labs/arris-gym/actions/runs/48031924268/artifacts/16155291033) |

The full run supplies the C1 and C2 corpus verification. The pinned
program texts match their hashes in the committed census rows.
BenchCAD accounts for all 156 `.rotate` references as
`Workplane.rotate` calls. The C1 slice and CAD-Recode each have
zero `.rotate` references.
