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
