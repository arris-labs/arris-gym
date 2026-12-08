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
