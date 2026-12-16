# BenchCAD Vision2Code retries

Retries repaired 9 of 11 eligible originals across 300 frozen API records.
Seven repairs took one retry and two took two. The two remaining programs,
both matched Luna venturi tubes, reached the three-retry limit with
`unsupported_api`. Luna repaired 5 of 7 and Terra 3 of 3 at their
original model and low effort. Separately, expansion Astra repaired its
single eligible original using GPT-6.3 Astra at medium effort, after an
original from GPT-6.2 Astra at low effort. The observed changes combine
another generation opportunity with feedback and, for Astra, a model
and effort change.

Only a Gym execution failure on an extracted program made an original
eligible. Each retry carried the preceding program and its Gym execution
diagnostic with the original prompt and image. Each budget selects the
latest attempt within that budget, carrying stopped outcomes forward.
The 17 retries all produced programs. [ADR-0057](../adr/0057-bound-and-replay-benchcad-vision2code-retries.md)

## Scores by retry budget

All-task means cover 300 tasks at each budget. Upstream voxel IoU assigns
zero to failures. Gym reward includes the program failure penalties. A
paired row has an upstream score and both Gym IoUs. A useful pair has
positive voxel IoU from both graders.

| Budget | Gym ok | Gym refusal | Gym unsupported | Mean upstream IoU | Change | Mean Gym reward | Change | Paired | Useful |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 289 | 7 | 4 | 0.468299 | +0.000000 | 0.186135 | +0.000000 | 288 | 266 |
| 1 | 296 | 1 | 3 | 0.471220 | +0.002921 | 0.204130 | +0.017996 | 295 | 271 |
| 2 | 298 | 0 | 2 | 0.471242 | +0.002943 | 0.210591 | +0.024457 | 297 | 273 |
| 3 | 298 | 0 | 2 | 0.471242 | +0.002943 | 0.210591 | +0.024457 | 297 | 273 |

Each budget has 298 upstream scores, one export error and one scoring
timeout. The original export error clears on a Luna phone stand and
moves to a Luna venturi tube. Upstream scored zeros fall from 26 to 24.
Mean paired upstream IoU falls from 0.482866 to 0.475896 and mean paired
Gym voxel IoU from 0.516740 to 0.509147 as the paired denominator grows
from 288 to 297. The all-task means rise. Budget 3 changes the selected
programs for two IDs while preserving their statuses and scores. The full
tables include both graders' statuses and paired metrics for every budget
by arm, family and their intersection, with changes from budget zero.
[Tables](../../tests/fixtures/benchcad-vision2code/retries/replay/comparison.md) ·
[Machine-readable comparison](../../tests/fixtures/benchcad-vision2code/retries/replay/comparison.json)

## Attempt trajectories

Each cell gives Gym program status / upstream voxel IoU or outcome / Gym
reward. U is `unsupported_api`, R is `arris_refusal` and OK is `ok`.
A dash means the task had already stopped.

| Original arm | Official ID | Attempt 1 | Attempt 2 | Attempt 3 | Attempt 4 |
|---|---|---|---|---|---|
| Matched Luna | `phone_stand_003541_s20260505` | U / export error / -1.000000 | U / 0.0403 / -1.000000 | OK / 0.0403 / 0.221804 | — |
| Matched Luna | `phone_stand_009177_s20260505` | R / 0.1152 / -0.500000 | OK / 0.1152 / 0.192823 | — | — |
| Matched Luna | `venturi_tube_000123_s20260507` | R / 0.0000 / -0.500000 | OK / 0.0000 / 0.192819 | — | — |
| Matched Luna | `venturi_tube_000483_s20260507` | U / 0.0317 / -1.000000 | U / 0.0317 / -1.000000 | U / 0.0317 / -1.000000 | U / 0.0317 / -1.000000 |
| Matched Luna | `venturi_tube_001886_s20260505` | R / 0.0000 / -0.500000 | OK / 0.0294 / 0.193073 | — | — |
| Matched Luna | `venturi_tube_002867_s20260505` | U / 0.0382 / -1.000000 | U / export error / -1.000000 | U / export error / -1.000000 | U / export error / -1.000000 |
| Matched Luna | `venturi_tube_009069_s20260505` | U / 0.0603 / -1.000000 | OK / 0.0381 / 0.193357 | — | — |
| Expansion Terra | `phone_stand_005044_s20260505` | R / 0.1789 / -0.500000 | R / 0.1764 / -0.500000 | OK / 0.1830 / 0.216513 | — |
| Expansion Terra | `venturi_tube_000151_s20260505` | R / 0.0000 / -0.500000 | OK / 0.8695 / 0.208154 | — | — |
| Expansion Terra | `venturi_tube_000559_s20260505` | R / 0.0000 / -0.500000 | OK / 0.0000 / 0.193156 | — | — |
| Expansion Astra | `lobed_knob_000203_s20260507` | R / 1.0000 / -0.500000 | OK / 1.0000 / 0.225283 | — | — |

Three eligible IDs lose upstream overlap at some point. Matched Luna
`venturi_tube_009069_s20260505` loses 0.0222 IoU while gaining Gym execution.
Matched Luna `venturi_tube_002867_s20260505` loses 0.0382 zero-filled IoU
when all three retries fail export with `ValueError: No pending wires present`.
Expansion Terra `phone_stand_005044_s20260505` loses 0.0025 on attempt 2,
then finishes 0.0041 above its original on attempt 3.

Terra's `venturi_tube_000151_s20260505` accounts for 0.8695 of the total
0.8828 gain in summed upstream IoU. Two repaired programs still score
zero upstream. The Astra retry preserves its upstream IoU of 1.0000,
with Gym reward rising from -0.500000 to 0.225283. Across all retries,
upstream scores 14 programs, including five that Gym rejects.
[Attempt rows](../../tests/fixtures/benchcad-vision2code/retries/replay/attempts.jsonl) ·
[Frozen grade diagnostics](../../tests/fixtures/benchcad-vision2code/retries/upstream.jsonl)

## Capture cost

The 2026-12-16 capture recorded 20 unique deliveries with complete usage
and zero overages. The observed USD amounts price the telemetry at the
dated Standard rates, including probes. Reservations price the full
16,384-token input allowance at the 30-minute cache-write rate and the
4,096-token output cap.

| Requested and returned model | Probes | Retries | Reserved USD | Probe USD | Retry USD |
|---|---:|---:|---:|---:|---:|
| GPT-6 Luna | 1 | 12 | 0.053248 | 0.000005600 | 0.004923300 |
| GPT-6.1 Terra | 1 | 4 | 0.204800 | 0.000056000 | 0.009266000 |
| GPT-6.3 Astra | 1 | 1 | 0.655360 | 0.000448000 | 0.022360000 |
| Total | 3 | 17 | 0.913408 | 0.000509600 | 0.036549300 |

The combined telemetry-priced total was **$0.037058900** against a
$2 ceiling. The full schedule would have reserved $1.810432.
[Capture evidence and rates](../../tests/fixtures/benchcad-vision2code/retries/README.md#live-retry-capture)

## Offline verification

The local replay and both Ubuntu 24.04 CI jobs reproduced all 317 attempt
rows, the JSON and Markdown comparisons and the canonical checksums.
The jobs ran commit `9287a45c63f200c14468f44b64c959e9998a6068` with
arris 0.14.0, four workers, 5 s program and target deadlines and a 60 s
scoring deadline. Replay took 380.42 s on x86-64 and 230.71 s on aarch64.
Timings are excluded from the comparison digest
`40d4f238166db5012a5c7df3001a31c55604aefcd2beae52c43d0e4901c952a8`.
There were zero Gym timeouts. The original upstream scoring timeout for
expansion Terra `lobed_knob_004155_s20260505` carries through every budget.
[CI run](https://github.com/arris-labs/arris-gym/actions/runs/49894655397) ·
[x86-64 artifact](https://github.com/arris-labs/arris-gym/actions/runs/49894655397/artifacts/17043444960) ·
[aarch64 artifact](https://github.com/arris-labs/arris-gym/actions/runs/49894655397/artifacts/17045650348) ·
[Replay commands and checksums](../../tests/fixtures/benchcad-vision2code/retries/README.md#retry-grades-and-replay)
