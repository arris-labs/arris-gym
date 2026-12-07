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
