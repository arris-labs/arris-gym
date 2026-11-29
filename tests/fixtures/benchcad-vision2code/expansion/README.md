# BenchCAD Vision2Code expansion

The expansion uses the BenchCAD Vision2Code corpus at
`5919f578ab09ec283603a082fab07c7639ab56eb`, published by the BenchCAD
authors under CC BY 4.0. The 90-task manifest carries each task's source
and licence and pins the reference program, STEP and canonical four-view
PNG from the [pilot archive](../baseline/README.md). The pinned BenchCAD
regrader is `77fd16a80a4e5fc39964ee23b6cc3225beefac8f`.
[BenchCAD corpus](https://huggingface.co/datasets/BenchCAD/BenchCAD/tree/5919f578ab09ec283603a082fab07c7639ab56eb) ·
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) ·
[ADR-0035](../../../../docs/adr/0035-expand-the-matched-benchcad-vision2code-comparison.md)

The manifest selects ranks 11–40 by ascending SHA-256 of UTF-8 official
record IDs in each pilot family, breaking ties by ID. It lists the 30
tasks per family in official ID order. The selection is disjoint from
the original 30-task manifest. The offline preparation command checks
the selection and hashes before materializing the targets and renders
from the pilot archive.

```sh
uv run --locked --offline python tools/benchcad/vision2code.py prepare-matched \
  --cohort expansion --out .scratch/benchcad-expansion
```

The tool verifies and materializes the canonical manifest byte for byte.
Both API models consume the same manifest and canonical PNGs through
[capture-matched](../../../../tools/benchcad/README.md#matched-responses-api-capture).

The manifest SHA-256 is `0d388fc9e8260fe62d44522c9545ab7e07817d36054b58200c17b950a455a204`.

## Frozen capture

The dated Standard rate snapshot is in `rates.json`. The `probes/` directory
holds the synthetic PNG, both response records and the probe reservation
journal. Both probes answered “Red” and returned the requested model ID,
Standard processing and 31 input tokens. The probe reservations were
$0.0256 for Terra and $0.2048 for Astra.

The official capture used eight workers. Both arms completed all 90
attempts, and the pinned extractor returned a program for every response.
The largest input was 584 tokens in each arm. `reservations.jsonl` records
all 180 official reservations. The total reservation including probes was
$20.9664 against the approved $22 cap. At the snapshot rates, the usage
reported by the API for the 182 requests corresponds to $1.960504.

`capture.json` binds the manifest, prompt, rate snapshot, journals, probe
files, response archives and predictions by SHA-256. Each arm contains
`responses.jsonl.gz` and `predictions.jsonl` in official record ID order.

## Grading evidence

Each arm's `upstream.jsonl` records an upstream grade for every official
ID with the extracted program and full-file target hashes.
`rescore.json.gz` holds the Gym table, including program and score
statuses, diagnostics, and the target STEP data-section hash. The local
x86-64 replay uses four workers and a 60 s per-score deadline. Both paths
read the captured program and the same frozen target bytes. Gym scored
50 Terra and 38 Astra programs, with zero timeouts in either arm.
[Grading command](../../../../tools/benchcad/README.md#matched-api-grades)

The frozen grades come from one complete `grade-matched --cohort
expansion --workers 4` run. Its worker threads initially shared CPU 0.
During Terra grading the threads were assigned separate CPU affinities
while keeping the upstream isolation and 60 s job deadline. Terra
recorded one scoring timeout on `lobed_knob_004155_s20260505`. A first,
interrupted run scored the Terra program at 0.8942, and the continuation
of that run timed out on Astra's program for the same ID. This was the
sole ID whose grades moved. The complete CLI run scored Astra at 0.7694.
A separate pinned check of Astra's export and score on CPU 31 returned
0.7694 in 11.6 s total.

Terra's `lobed_knob_007612_s20260505` has upstream voxel IoU 0.0000,
Gym `voxel_iou_64` 0.770722 and zero original-coordinate IoU. The
Gym candidate and isolated upstream export were inspected with the
frozen target. Both candidate bodies are about one unit wide, and the
target spans over 30 units. Diagnostic scoring under the upstream limits
traced the returned zero to a caught `MemoryError` on a 145 MiB
`float64` allocation in Trimesh voxelization. Astra's
`lobed_knob_003522_s20260505` scored 0.0000 upstream and 0.593290 on
Gym `voxel_iou_64`. Its diagnostic caught the same exception on a
144 MiB allocation. The existing strict regression exercises the same
failure in a reduced lobed cap.
[Voxelization regression](../../regression/benchcad-voxelization-lobed-cap/README.md)

Terra's three `OpProfileError` rows contain crossings in the predicted
profiles. In `phone_stand_005044_s20260505` segments 1 and 4 cross at
`(19/1500, 7/200)`. Upstream scored it 0.1789. In
`venturi_tube_000151_s20260505` and `venturi_tube_000559_s20260505`,
segments 2 and 7 cross at `(9/100, -26/125)` and
`(41/500, -259/1700)` respectively. Upstream returned zero on both.

Astra's `lobed_knob_000203_s20260507` joins two opposite lobes to a
common boss before adding the remaining lobes and bore. The two circles
have radius 0.25 and centers 0.50 apart. Above the boss, their tangent
line pinches the boundary of one connected lump. The first lobe alone
and a pair of adjacent lobes each build. The boss and two opposite
lobes reproduce the same `OpDegenerateError`.
[Tangent self-contact fixture](../../regression/cq-cotter-pin-self-contact/README.md)

## Replay verification

GitHub Actions replayed the frozen bundles at commit
`00bff742ace138631c5ae63b1fe7c469d19c8b60`. Each runner used four vCPUs,
four workers and a 60 s per-score deadline. The times below cover the
full replay of each 90-task arm.
[Replay run and artifacts](https://github.com/arris-labs/arris-gym/actions/runs/46265716871)

| Runner | Architecture | CPU | Terra wall time (s) | Astra wall time (s) |
|---|---|---|---:|---:|
| `ubuntu-latest` | x86-64 | AMD EPYC 7763 | 82.28 | 57.30 |
| `ubuntu-24.04-arm` | aarch64 | Neoverse-N2 | 47.64 | 32.55 |

Both runners verified the same 90 manifest tasks per arm, 30 per family,
with zero Gym timeouts. The upstream grades retain Terra's one frozen
scoring timeout on `lobed_knob_004155_s20260505` and zero Astra timeouts.
The per-arm digests match on both runners.

| Model | Gym digest | Comparison digest |
|---|---|---|
| `gpt-6.1-terra` | `f9e386ba216e70ac20810f1f2cb56320bdfa59f28480aca72d62c6b611093035` | `136886f45ad5a250595989a5d5014d3e931a3d8244783c254db533ca380f94e2` |
| `gpt-6.2-astra` | `d269fae0953c8abf72416210530032c6935f1638d4cabd9e1c91ee90e9e3e039` | `cb9668023e4d26ff878da2dd4466a818882c9c2746496972ea353ae59360ac75` |

The 180-row comparison digest is
`c7f02ac2d1e717f9e4b780df9d7818af2599b196fa3c6b1062e48bad9879ae04`.
Regenerating the report locally from each runner's artifacts produced JSON
and Markdown byte-identical to each other, to the reports in the artifacts
and to the local frozen-only report. The Markdown matches the committed
report.

[Expansion report](../../../../docs/reports/benchcad-vision2code-expansion.md) ·
[Offline replay](../../../../tools/benchcad/README.md#expanded-model-comparison)
