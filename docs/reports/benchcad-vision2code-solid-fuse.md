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
