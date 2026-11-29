# BenchCAD Vision2Code expansion

Terra and Astra each received the same 90 held-out tasks, 30 per pilot family.
The selection takes ranks 11 through 40 in each family's SHA-256 order over record IDs.
Both models received the pinned default prompt and canonical four-view PNG.
Both graders received the same extracted program and frozen STEP for each task.
[Selection and capture](../adr/0035-expand-the-matched-benchcad-vision2code-comparison.md) · [Frozen evidence](../../tests/fixtures/benchcad-vision2code/expansion/README.md)

## All 90 tasks per model

Upstream mean voxel IoU includes zero for each failure. Gym mean reward includes
the reward assigned to every outcome. A scored zero can also come from an
exception caught by BenchCAD.
[Grading evidence](../../tests/fixtures/benchcad-vision2code/expansion/README.md#grading-evidence)

| Model | Predictions | Upstream outcomes | Upstream scored zeros | Upstream mean voxel IoU | Gym program statuses | Gym score statuses | Gym mean reward |
|---|---|---|---:|---:|---|---|---:|
| `gpt-6.1-terra` | `program` 90 | `timeout` 1, `scored` 89 | 8 | 0.328324 | `ok` 50, `unsupported_api` 37, `arris_refusal` 3 | `arris_refusal` 3, `ok` 50, `unsupported_api` 37 | -0.288021 |
| `gpt-6.2-astra` | `program` 90 | `scored` 90 | 1 | 0.665737 | `ok` 38, `unsupported_api` 51, `arris_refusal` 1 | `arris_refusal` 1, `ok` 38, `unsupported_api` 51 | -0.477419 |

## Paired geometry

Pairs require an upstream `scored` outcome and Gym geometry IoU and field metrics.
Useful pairs have positive normalized voxel IoU from both graders. The paired
means include scored zeros. The signed gap is Gym `voxel_iou_64` minus upstream
voxel IoU. The absolute gap takes the magnitude of each difference before averaging.
Both graders normalize each shape independently for voxel IoU. Gym's geometry
IoU and reward use the original coordinates.

| Model | Pairs | Useful pairs | Upstream voxel IoU | Gym voxel IoU | Gym original-coordinate IoU | Gym reward | Mean signed gap | Mean absolute gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `gpt-6.1-terra` | 49/90 | 44/90 | 0.478847 | 0.538783 | 0.077124 | 0.252772 | 0.059936 | 0.071668 |
| `gpt-6.2-astra` | 38/90 | 37/90 | 0.799182 | 0.801801 | 0.035904 | 0.224534 | 0.002620 | 0.031391 |

The first comparison used 30 tasks per model, ten per family.
[First matched comparison](benchcad-vision2code-model-comparison.md)

| Model | Family | Expansion pairs / useful | Original pairs / useful | Expansion mean signed / absolute gap | Original mean signed / absolute gap |
|---|---|---:|---:|---:|---:|
| `gpt-6.1-terra` | All | 49 / 44 of 90 | 14 / 13 of 30 | 0.059936 / 0.071668 | 0.054288 / 0.071713 |
| `gpt-6.1-terra` | `lobed_knob` | 27 / 22 of 30 | 9 / 8 of 10 | 0.113794 / 0.124884 | 0.084558 / 0.111432 |
| `gpt-6.1-terra` | `phone_stand` | 9 / 9 of 30 | 4 / 4 of 10 | 0.000005 / 0.000024 | 0.000008 / 0.000018 |
| `gpt-6.1-terra` | `venturi_tube` | 13 / 13 of 30 | 1 / 1 of 10 | -0.010431 / 0.010741 | -0.001023 / 0.001023 |
| `gpt-6.2-astra` | All | 38 / 37 of 90 | 12 / 11 of 30 | 0.002620 / 0.031391 | 0.033568 / 0.069609 |
| `gpt-6.2-astra` | `lobed_knob` | 26 / 25 of 30 | 8 / 7 of 10 | 0.003376 / 0.045420 | 0.050355 / 0.104402 |
| `gpt-6.2-astra` | `phone_stand` | 10 / 10 of 30 | 4 / 4 of 10 | 0.000004 / 0.000022 | -0.000005 / 0.000023 |
| `gpt-6.2-astra` | `venturi_tube` | 2 / 2 of 30 | 0 / 0 of 10 | 0.005861 / 0.005861 | — / — |

## Usage and cost

Parentheses show the number of tasks reporting each measure. Output tokens
include reasoning tokens. Cost uses the frozen 2026-11-29
Standard rates and excludes probes. The per-pair estimates divide the whole
arm's cost by its pair count and require cost telemetry for all 90 tasks.
[Frozen rates](../../tests/fixtures/benchcad-vision2code/expansion/rates.json)

| Model | Input tokens | Output tokens | Reasoning tokens | Estimated cost (records) | Cost / pair | Cost / useful pair |
|---|---:|---:|---:|---:|---:|---:|
| `gpt-6.1-terra` | 52,560 (90/90) | 84,581 (90/90) | 64,597 (90/90) | $0.475465 (90/90) | $0.009703 | $0.010806 |
| `gpt-6.2-astra` | 52,560 (90/90) | 26,600 (90/90) | 9,087 (90/90) | $1.484480 (90/90) | $0.039065 | $0.040121 |

## Offline reproduction

The comparison writes all 180 joined rows. A Gym replay uses four workers
and a per-score deadline of 60 s, with the frozen upstream grades.
[Replay commands](../../tools/benchcad/README.md#expanded-model-comparison)

| Model | Comparison digest | Gym digest |
|---|---|---|
| `gpt-6.1-terra` | `136886f45ad5a250595989a5d5014d3e931a3d8244783c254db533ca380f94e2` | `f9e386ba216e70ac20810f1f2cb56320bdfa59f28480aca72d62c6b611093035` |
| `gpt-6.2-astra` | `cb9668023e4d26ff878da2dd4466a818882c9c2746496972ea353ae59360ac75` | `d269fae0953c8abf72416210530032c6935f1638d4cabd9e1c91ee90e9e3e039` |
