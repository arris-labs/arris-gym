# BenchCAD Vision2Code model comparison

Six one-shot configurations each saw the same 30 official record IDs, with 10 tasks
per family. The tasks are the ten smallest SHA-256 digests of official record IDs
within each family in the frozen pilot. Each configuration used the pinned default
BenchCAD prompt and one canonical four-view PNG. Both graders received the same
extracted program and frozen STEP for each task.
[Matched fixtures and attribution](../../tests/fixtures/benchcad-vision2code/matched/README.md)

The API arms used Standard processing, high image detail, low reasoning effort and
a 4,096-token output cap that includes reasoning. They used the provider's decoding
defaults. All 120 API calls completed with the requested model IDs and yielded
extracted programs. The Qwen control ran Qwen3-VL-4B-Instruct in BF16 with greedy
decoding. The Bonsai control ran Ternary-Bonsai-2.5-27B-GGUF (PTQ1_0 weights, Q8_0
projector, server alias `bonsai-2-27b`) with temperature 0, seed 42 and thinking
disabled. Each local configuration capped output at 2,048 tokens.
[Capture protocol](../adr/0033-capture-matched-vision2code-predictions-with-stateless-api-calls.md)

## All 30 tasks per configuration

Upstream mean voxel IoU includes zero for each failure. The Gym mean reward
includes the reward assigned to every outcome. Outcome counts omit zero-count
labels. The machine-readable comparison includes every label and each row.

| Configuration | Upstream outcomes | Upstream scored zeros | Upstream mean voxel IoU | Gym program statuses | Gym score statuses | Gym mean reward |
|---|---|---:|---:|---|---|---:|
| `qwen` | `export_error` 30 | 0 | 0.000000 | `syntax` 28, `unsupported_api` 2 | `syntax` 28, `unsupported_api` 2 | -1.000000 |
| `bonsai` | `export_error` 20, `scored` 10 | 0 | 0.015220 | `syntax` 5, `runtime` 1, `unsupported_api` 24 | `runtime` 1, `syntax` 5, `unsupported_api` 24 | -1.000000 |
| `gpt-6-luna` | `export_error` 1, `scored` 29 | 14 | 0.023310 | `ok` 9, `unsupported_api` 18, `arris_refusal` 3 | `arris_refusal` 3, `ok` 9, `unsupported_api` 18 | -0.590807 |
| `gpt-6.1-terra` | `scored` 30 | 1 | 0.377373 | `ok` 14, `unsupported_api` 16 | `ok` 14, `unsupported_api` 16 | -0.417592 |
| `gpt-6.2-sol` | `scored` 30 | 1 | 0.611763 | `ok` 4, `unsupported_api` 26 | `ok` 4, `unsupported_api` 26 | -0.839366 |
| `gpt-6.2-astra` | `scored` 30 | 1 | 0.688363 | `ok` 12, `unsupported_api` 18 | `ok` 12, `unsupported_api` 18 | -0.517901 |

An upstream `scored` outcome records a metric return, including zero. In an
isolated diagnostic replay of Luna's `lobed_knob_001098_s20260505`, BenchCAD
caught a `MemoryError` while voxelizing the candidate and returned zero. It
returned 1.0000 on the frozen target against itself at the same memory limit.
The recorded grades alone give no cause for other scored zeros.
[Grading evidence](../../tests/fixtures/benchcad-vision2code/matched/README.md#grading-evidence)

## Paired geometry

A pair requires an upstream `scored` outcome and a Gym score with geometry
IoU and field metrics. Paired means include scored zeros and use the pair count
in the same row. A useful pair has positive normalized voxel IoU from both
graders. Useful pairs indicate measurable overlap after normalization.

Both voxel metrics center and scale each body independently. BenchCAD
voxelizes tessellated meshes at pitch 1/64 with padding on a 68³ grid.
Gym's `voxel_iou_64` measures occupancy on a 64³ grid using the B-Rep.
Gym's geometry IoU and reward use the
original-coordinate geometry. In Terra's `lobed_knob_006797_s20260505`,
a candidate about 1 unit wide and a target about 100 units wide have
upstream voxel IoU 0.9833 and Gym `voxel_iou_64` 0.967308, with zero
original-coordinate IoU.
[Grading evidence](../../tests/fixtures/benchcad-vision2code/matched/README.md#grading-evidence)

| Configuration | Pairs / 30 | Useful / 30 | Upstream normalized voxel IoU | Gym normalized voxel IoU | Gym original-coordinate IoU | Gym reward |
|---|---:|---:|---:|---:|---:|---:|
| `qwen` | 0 | 0 | — | — | — | — |
| `bonsai` | 0 | 0 | — | — | — | — |
| `gpt-6-luna` | 9 | 3 | 0.008989 | 0.363945 | 0 | 0.197310 |
| `gpt-6.1-terra` | 14 | 13 | 0.566214 | 0.620502 | 0.0745655 | 0.248017 |
| `gpt-6.2-sol` | 4 | 4 | 0.708900 | 0.723530 | 3.28653e-07 | 0.204757 |
| `gpt-6.2-astra` | 12 | 11 | 0.822800 | 0.856368 | 0.00943877 | 0.205248 |

Each family cell gives pairs and useful pairs, each out of 10 tasks.

| Configuration | `lobed_knob` pairs / useful | `phone_stand` pairs / useful | `venturi_tube` pairs / useful |
|---|---:|---:|---:|
| `qwen` | 0 / 0 | 0 / 0 | 0 / 0 |
| `bonsai` | 0 / 0 | 0 / 0 | 0 / 0 |
| `gpt-6-luna` | 5 / 0 | 0 / 0 | 4 / 3 |
| `gpt-6.1-terra` | 9 / 8 | 4 / 4 | 1 / 1 |
| `gpt-6.2-sol` | 1 / 1 | 1 / 1 | 2 / 2 |
| `gpt-6.2-astra` | 8 / 7 | 4 / 4 | 0 / 0 |

<details>
<summary>Paired score rows</summary>

| Configuration | Official record ID | Upstream voxel IoU | Gym normalized voxel IoU | Gym original-coordinate IoU | Gym reward |
|---|---|---:|---:|---:|---:|
| `gpt-6-luna` | `lobed_knob_001098_s20260505` | 0.0000 | 0.705993 | 0 | 0.186821 |
| `gpt-6-luna` | `lobed_knob_005851_s20260505` | 0.0000 | 0.656762 | 0 | 0.188565 |
| `gpt-6-luna` | `lobed_knob_006797_s20260505` | 0.0000 | 0.624891 | 0 | 0.189491 |
| `gpt-6-luna` | `lobed_knob_009650_s20260505` | 0.0000 | 0.665849 | 0 | 0.187357 |
| `gpt-6-luna` | `lobed_knob_011510_s20260505` | 0.0000 | 0.514773 | 0 | 0.206162 |
| `gpt-6-luna` | `venturi_tube_000887_s20260505` | 0.0246 | 0.024972 | 0 | 0.208254 |
| `gpt-6-luna` | `venturi_tube_002456_s20260505` | 0.0268 | 0.027120 | 0 | 0.207875 |
| `gpt-6-luna` | `venturi_tube_006810_s20260505` | 0.0000 | 0.024767 | 0 | 0.193117 |
| `gpt-6-luna` | `venturi_tube_006884_s20260505` | 0.0295 | 0.030375 | 0 | 0.208143 |
| `gpt-6.1-terra` | `lobed_knob_001098_s20260505` | 0.9575 | 0.938975 | 0 | 0.184450 |
| `gpt-6.1-terra` | `lobed_knob_002911_s20260505` | 0.8976 | 0.888307 | 0 | 0.184990 |
| `gpt-6.1-terra` | `lobed_knob_005851_s20260505` | 0.0000 | 0.876232 | 0.206302 | 0.327263 |
| `gpt-6.1-terra` | `lobed_knob_006797_s20260505` | 0.9833 | 0.967308 | 0 | 0.183586 |
| `gpt-6.1-terra` | `lobed_knob_007888_s20260505` | 0.9326 | 0.937573 | 0 | 0.184721 |
| `gpt-6.1-terra` | `lobed_knob_008476_s20260505` | 0.7795 | 0.780254 | 0.326524 | 0.424996 |
| `gpt-6.1-terra` | `lobed_knob_008970_s20260505` | 0.7454 | 0.744230 | 0.445695 | 0.540243 |
| `gpt-6.1-terra` | `lobed_knob_009650_s20260505` | 0.9852 | 0.910235 | 0 | 0.185821 |
| `gpt-6.1-terra` | `lobed_knob_011510_s20260505` | 0.7077 | 0.706712 | 0.0638525 | 0.229926 |
| `gpt-6.1-terra` | `phone_stand_003541_s20260505` | 0.4324 | 0.432413 | 2.25819e-06 | 0.217194 |
| `gpt-6.1-terra` | `phone_stand_004217_s20260505` | 0.0399 | 0.039923 | 7.2348e-07 | 0.210783 |
| `gpt-6.1-terra` | `phone_stand_004478_s20260505` | 0.0131 | 0.013080 | 1.53742e-06 | 0.213746 |
| `gpt-6.1-terra` | `phone_stand_007788_s20260505` | 0.4283 | 0.428315 | 7.86744e-07 | 0.213305 |
| `gpt-6.1-terra` | `venturi_tube_001886_s20260505` | 0.0245 | 0.023477 | 0.00153676 | 0.171215 |
| `gpt-6.2-sol` | `lobed_knob_006797_s20260505` | 0.9976 | 0.960381 | 0 | 0.184524 |
| `gpt-6.2-sol` | `phone_stand_003541_s20260505` | 0.7220 | 0.722039 | 1.31461e-06 | 0.217332 |
| `gpt-6.2-sol` | `venturi_tube_006562_s20260505` | 0.8217 | 0.726134 | 0 | 0.208965 |
| `gpt-6.2-sol` | `venturi_tube_006884_s20260505` | 0.2943 | 0.485567 | 0 | 0.208207 |
| `gpt-6.2-astra` | `lobed_knob_002911_s20260505` | 0.9980 | 0.971119 | 0 | 0.187006 |
| `gpt-6.2-astra` | `lobed_knob_005851_s20260505` | 0.9967 | 0.996378 | 0.113259 | 0.282509 |
| `gpt-6.2-astra` | `lobed_knob_006797_s20260505` | 0.9976 | 0.950833 | 0 | 0.186122 |
| `gpt-6.2-astra` | `lobed_knob_007888_s20260505` | 0.9646 | 0.940964 | 0 | 0.186170 |
| `gpt-6.2-astra` | `lobed_knob_008148_s20260505` | 0.9971 | 0.952024 | 0 | 0.191965 |
| `gpt-6.2-astra` | `lobed_knob_008476_s20260505` | 0.9974 | 0.950552 | 0 | 0.190299 |
| `gpt-6.2-astra` | `lobed_knob_009650_s20260505` | 0.9942 | 0.967540 | 0 | 0.185596 |
| `gpt-6.2-astra` | `lobed_knob_011510_s20260505` | 0.0000 | 0.619025 | 0 | 0.192714 |
| `gpt-6.2-astra` | `phone_stand_003541_s20260505` | 0.8583 | 0.858300 | 1.54406e-06 | 0.217343 |
| `gpt-6.2-astra` | `phone_stand_004217_s20260505` | 0.8451 | 0.845093 | 7.98601e-07 | 0.211013 |
| `gpt-6.2-astra` | `phone_stand_004478_s20260505` | 0.5580 | 0.557952 | 2.40221e-06 | 0.218865 |
| `gpt-6.2-astra` | `phone_stand_007788_s20260505` | 0.6666 | 0.666636 | 1.11913e-06 | 0.213377 |

</details>

## Usage and cost

Token totals show telemetry records out of 30 tasks in parentheses. Output
tokens include reported reasoning tokens. Bonsai reports prompt and completion
tokens and reasoning characters. The local arms have no recorded dollar cost.

Dollar figures are estimates from recorded input, cache and output token
counts at the capture-date Standard rates. Probe calls and replay are outside
these estimates. A cost per pair divides the estimated cost of the whole arm
by its corresponding pair count and requires complete cost telemetry and a
positive denominator. Invoice amounts are unavailable.
[Capture rates](../adr/0033-capture-matched-vision2code-predictions-with-stateless-api-calls.md#budget-and-consequences)

| Configuration | Input tokens | Output tokens | Reasoning tokens | Estimated cost (records) | Cost / pair | Cost / useful pair |
|---|---:|---:|---:|---:|---:|---:|
| `qwen` | — (0/30) | — (0/30) | — (0/30) | — (0/30) | — | — |
| `bonsai` | 15,360 (30/30) | 24,642 (30/30) | — (0/30) | — (0/30) | — | — |
| `gpt-6-luna` | 17,520 (30/30) | 29,922 (30/30) | 21,756 (30/30) | $0.016713 (30/30) | $0.001857 | $0.005571 |
| `gpt-6.1-terra` | 17,520 (30/30) | 27,506 (30/30) | 20,434 (30/30) | $0.155050 (30/30) | $0.011075 | $0.011927 |
| `gpt-6.2-sol` | 17,520 (30/30) | 18,916 (30/30) | 9,645 (30/30) | $0.224200 (30/30) | $0.056050 | $0.056050 |
| `gpt-6.2-astra` | 17,520 (30/30) | 10,744 (30/30) | 4,339 (30/30) | $0.569920 (30/30) | $0.047493 | $0.051811 |

The 120 official API calls cost an estimated $0.965883 in total.

`gpt-6-luna` has the lowest known estimated cost per useful pair
at $0.005571.
Among configurations with useful pairs in all three families, `gpt-6.1-terra` has the lowest known estimate at $0.011927 per useful pair.

## Offline reproduction

The comparison command writes all 180 joined rows with sources, licences,
target and prediction hashes, grader outcomes, paired scores and telemetry.
Replaying the six bundles uses frozen upstream grades and runs the captured
programs through Gym with four workers and a per-score deadline of 60 s.
[Commands](../../tools/benchcad/README.md#matched-model-comparison) · [Two-architecture run evidence](../../tests/fixtures/benchcad-vision2code/matched/README.md#replay-verification)

| Configuration | Comparison digest | Gym digest |
|---|---|---|
| `qwen` | `87ab1629714bbc3f7c8fbe2496103b9b7b406c3a04d972db291d78756cb7e4fe` | `ec74b7beaae1128f76ae1c520ed1f6893ddd0cabb74b6fc3937fadb8ad14e152` |
| `bonsai` | `c46ef574ff4f60f0f88f0986d1924de6a673e278ca0d812077dace5fe23c5afa` | `6660ce0f007d9c2183846e4b99b03d1c4b35664c3155d016ccfe7464c53c64cf` |
| `gpt-6-luna` | `b8ad88dec2003aa8fa1783f14bfafb2e04e599e0dacac51fb63173571b015c9d` | `9f69620d80b01fb72bcc802d5bdce67e5d8ba22d169f4a6a3de9355ef41570cb` |
| `gpt-6.1-terra` | `32928b6003827aaa5de71d655ed23763679ec661f8f436dd9a015caf06ac644e` | `cb78c323e0d208e7be10c595c8a38eb9da53fe8e6314737f9bd91c339405ee3d` |
| `gpt-6.2-sol` | `16a805204c9f903a857c078da43dd8518b9f7d1b240b8213d8cff6b762dfbf46` | `f22bda566e74a9d974c0eedc2e1a97970b581f5fbd4bc75e3dd901ee08e2c075` |
| `gpt-6.2-astra` | `0dae0d44244649a4ae4c52c4de51a078f416a58bbcd08000459b3f77bfba9a22` | `abc6e6e95bbee219fceb2a991d4873bd3ec90d4e042542ba1f8bbf14a5e04402` |
