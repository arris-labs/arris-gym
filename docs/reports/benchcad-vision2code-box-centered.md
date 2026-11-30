# BenchCAD Vision2Code box-centering replay

Adding the `centered` keyword to `Workplane.box` raised paired scores from
196 to 221 and useful pairs from 180 to 205 across 720 frozen arm records.
All 25 new pairs are useful. Of the 32 records whose first blocker was a
box centering tuple, five reached an unsupported call and two reached the
same arris planar fuse refusal. [Box centering semantics](../adr/0038-cq-box-centering-uses-the-local-workplane-axes.md)

## Frozen inputs and results

The replay used 300 pilot records, six matched arms of 30, two expansion
arms of 90, and two Qwen prompt probe arms of 30. Each official record ID
retained its prediction hash, STEP target hash and upstream grade. The
control used the translation CI outputs from `c80f48cc`. Those outputs
match byte-for-byte across x86-64 and aarch64 and reproduce the translation
fixture. The local box-centering replay used `6843ec1` on x86-64, with
arris 0.12.0, reward version 1, four workers and a 60 s score deadline.
[Translation control](benchcad-vision2code-translate.md) ·
[Replay and verification](../../tools/benchcad/README.md#box-centering-replay)

A paired score includes an upstream score and both Gym geometry IoU and
field metrics for the same record. A useful pair has positive upstream
voxel IoU and positive Gym `voxel_iou_64`. Pair counts and reward means
use all records in each arm. The mean across all 720 records rose from
−0.659410 to −0.615622.

| Cohort | Arm | Records | Paired before → after | Useful before → after | Mean reward before → after |
|---|---|---:|---:|---:|---:|
| Pilot | Qwen | 300 | 2 → 2 | 2 → 2 | −0.992214 → −0.992214 |
| Matched | Qwen | 30 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| Matched | Bonsai | 30 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| Matched | `gpt-6-luna` | 30 | 13 → 16 | 5 → 8 | −0.432542 → −0.312522 |
| Matched | `gpt-6.1-terra` | 30 | 16 → 22 | 15 → 21 | −0.338087 → −0.096866 |
| Matched | `gpt-6.2-sol` | 30 | 12 → 12 | 12 → 12 | −0.517201 → −0.500534 |
| Matched | `gpt-6.2-astra` | 30 | 24 → 25 | 23 → 24 | −0.034730 → 0.007533 |
| Expansion | `gpt-6.1-terra` | 90 | 54 → 67 | 49 → 62 | −0.217916 → −0.042183 |
| Expansion | `gpt-6.2-astra` | 90 | 75 → 77 | 74 → 76 | 0.024199 → 0.058720 |
| Qwen prompt probe | Default | 30 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| Qwen prompt probe | Compact | 30 | 0 → 0 | 0 → 0 | −1.000000 → −1.000000 |
| **All arms** | | **720** | **196 → 221** | **180 → 205** | **−0.659410 → −0.615622** |

## Changed records

The replay changed exactly 32 Gym rows across 22 official `phone_stand`
IDs. Every one previously returned `unsupported_api` at the program
stage on `Workplane.box(num, num, num; centered=tuple)`, with reward
−1.0. Each had an upstream score. The compact record gives the prediction
hash, upstream voxel IoU, exact Gym score and statuses for every changed row,
along with all 11 arms' input hashes and before-and-after Gym and comparison
digests. The other 688 Gym rows compare equal.
[Compact replay record](../../tests/fixtures/benchcad-vision2code/box-centered/replay.json)

| Cohort and arm | Official record ID | Gym program and score status | First blocker |
|---|---|---|---|
| Matched Luna | `phone_stand_004478_s20260505` | `unsupported_api` | `Workplane.rotate` |
| Matched Sol | `phone_stand_005924_s20260505` | `arris_refusal` | `OpDegenerateError` |
| Matched Sol | `phone_stand_007980_s20260505` | `unsupported_api` | `Workplane.val` |
| Matched Astra | `phone_stand_005924_s20260505` | `unsupported_api` | `Workplane.val` |
| Expansion Terra | `phone_stand_002633_s20260505` | `unsupported_api` | `cq.Plane` |
| Expansion Terra | `phone_stand_004002_s20260505` | `unsupported_api` | `cq.Plane` |
| Expansion Astra | `phone_stand_005218_s20260505` | `arris_refusal` | `OpDegenerateError` |

Both refusals first occur at the union of a box and a full-width upright
extruded from a `YZ` profile. Each operand builds on its own. The local
`tools/oracle_run.py` run recorded in
`.scratch/inspect/workplane-box-centered/replay-tangent/oracle.jsonl`
returned `ok` and one solid for each first failing prefix with CadQuery
2.3.0 and OCP 7.9.3.0. The oracle reports and the arris refusal dumps agree
on the prefix hashes.

| Frozen prediction | Prefix file | Prefix SHA-256 | Oracle faces | Oracle volume |
|---|---|---|---:|---:|
| Expansion Astra `phone_stand_005218_s20260505` | `astra-4.py` | `7d1a9cbcb95a376623d3923608e6fe339490f3f270892c69ad4f99600e8d3c22` | 10 | 0.10382019999999995 |
| Matched Sol `phone_stand_005924_s20260505` | `sol-2.py` | `550f0608cd5cbf76983cde8e4fdcc739195494c4a04be46a4301470abc8bf6de` | 8 | 0.032761897196950114 |

To reconstruct the files from the frozen predictions, keep each `program`
through its first upright union, inclusive, and end it with a newline.
Astra ends at `result = base.union(lip).union(plate)`. Sol ends at
`part = base.union(upright)`, with `part` renamed to `result` on that line
so the oracle worker exports the union.

The constructed regression fixture preserves the triangular overlap with
one endpoint of the upright's diagonal on the stock's top face and the
other on its bottom rear edge. Its own oracle report records one solid of
volume 6, and arris reports a tangent contact during the planar fuse.
[Regression fixture](../../tests/fixtures/regression/cq-box-upright-planar-fuse/README.md)

Across all arms, 310 of 720 records scored upstream and 89 of those 310
remain unpaired. The most frequent first blockers are `cq.Solid` on 28
records across 26 official IDs, `Workplane.clean` on 11, `Workplane.val`
on 11, `Workplane.rotate` on 10, `Workplane.translate(list)` on 9, and
`cq.Plane` on six. The compact record includes the remaining blocker
counts by arm. [Compact replay record](../../tests/fixtures/benchcad-vision2code/box-centered/replay.json)

## Deadlines

Neither replay recorded a Gym timeout. The frozen upstream scoring
timeout on expansion Terra's `lobed_knob_004155_s20260505` remains in the
denominator. The longest local full arm runs were expansion Terra at
31.49 s and expansion Astra at 32.22 s. Every other arm took at most
15.40 s. Timed repeats of both expansion arms reproduced the regular
replay's Gym and comparison JSON byte-for-byte. The slowest individual
score in each was `lobed_knob_001614_s20260505` at 7.21 s for Terra and
7.88 s for Astra, among 68 and 77 completed score calls respectively.
These measurements flagged zero rows for near-deadline checks before
the cross-architecture runs.

## Cross-architecture replay

The Vision2Code matrix on `plan/workplane-box-centered` at `c4a97e1`
reproduced all 11 arms on x86-64 and aarch64. Every arm's `comparison.json`
and `rescore.json` matched the local replay byte-for-byte, including the
per-arm comparison and Gym digests. Both runners recorded 221 paired
scores, 205 useful pairs and zero Gym timeouts. The longest full arm
was expansion Astra at 63.44 s on x86-64 and 52.78 s on aarch64.
The 60 s deadline applies to each score.
[Vision2Code run](https://github.com/arris-labs/arris-gym/actions/runs/46410112290) ·
[Per-arm digests](../../tests/fixtures/benchcad-vision2code/box-centered/replay.json)

The C2 matrix at the same commit produced a matching full fidelity
digest on both architectures for each corpus. For the comparison with
the historical C2 fixtures, both validated tables matched after omitting
the table digest and each row's `versions.arris_gym`. The decompressed
oracle rows, the reach report and both arris report files matched the
committed fixtures byte-for-byte. Both corpora had zero unclassified
rows, timeouts and in-subset `cq_bug` rows.
[C2 fidelity run](https://github.com/arris-labs/arris-gym/actions/runs/46410112055) ·
[C2 replay contract](../adr/0030-c2-fidelity-replays-committed-oracle-reports.md)

| Corpus | Reach | Agreements | Full fidelity digest on both architectures |
|---|---:|---:|---|
| BenchCAD | 15,656/17,900 | 12,791 | `86d23d15faec578dcd5e31859b8b718b3517dc8996746df49289a2852a6ec57e` |
| CAD-Recode | 968/968 | 893 | `1e7423651529e79525b00ddd0565c6b9f2dbb72b48b1d3e124485366e5ed9204` |

The test and rescore jobs succeeded on both runner types.
[Test and rescore run](https://github.com/arris-labs/arris-gym/actions/runs/46410112203) ·
[Machine records and artifact links](../../tests/fixtures/benchcad-vision2code/box-centered/ci.md)

The repeat matrices at `71cce02` include the review fix that checks the
actual type of a malformed `centered` argument. They reproduce the full
Vision2Code JSON and both C2 fidelity digests on x86-64 and aarch64.
The test and rescore jobs pass on both architectures.
[Reviewed Vision2Code run](https://github.com/arris-labs/arris-gym/actions/runs/46421777405) ·
[Reviewed C2 fidelity run](https://github.com/arris-labs/arris-gym/actions/runs/46421777448) ·
[Reviewed test and rescore run](https://github.com/arris-labs/arris-gym/actions/runs/46421777496)
