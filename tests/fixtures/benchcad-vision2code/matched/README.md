# Matched BenchCAD Vision2Code inputs

The 30 tasks are the ten smallest SHA-256 digests of UTF-8 official record
IDs per family in the [frozen pilot bundle](../baseline/README.md), with ties
broken by ID. The selected tasks are stored in official record ID order.
The pilot supplies each selected target STEP and canonical four-view PNG.
The BenchCAD authors' pinned `code_gen` corpus is CC-BY-4.0. See the pilot
for attribution, revision, and transformations.

The Qwen control reuses the frozen pilot's `Qwen/Qwen3-VL-4B-Instruct`
predictions and upstream grades for these IDs. Both selected JSONL files
match the recovered Qwen arm byte for byte. The Bonsai control keeps the
recovered `prism-ml/Ternary-Bonsai-2.5-27B-GGUF` capture under its recorded
Apache-2.0 model licence. Its model metadata names the served alias
`bonsai-2-27b`, the PTQ1_0 weights, the Q8_0 projector, and the hashes of
those two artifacts and the server binary. Its predictions used a
2,048-token cap, temperature 0, seed 42 and thinking disabled.

Bonsai's prediction and upstream JSONL, model metadata and generation
summary come from `.scratch/benchcad-bonsai.jENTaG/`. The response archive
contains the server response objects as recorded there. The summary
retains finish reasons and usage. The Qwen capture has no per-request
usage record. Both recovered manifests match the chosen tasks and both
sets of recovered STEP files match the pilot target hashes.

| File | SHA-256 |
|---|---|
| `manifest.json` | `036ecb199b2c4843920e949eff3f142ae3132dd00af94484917ee3a1e3efbd10` |
| `bonsai/generation.json` | `22501ba8e65a364e8a6691a2a04c194ee119da39852439385a307179d013c4dd` |
| `bonsai/model.json` | `e73b0f34bbdb54b1bab97d05c2dd1b9f1d5a5355a1d6d78f205c976ed0fdf549` |
| `bonsai/predictions.jsonl` | `aa6411484761fffb65ffae925b796844566bbc55a8dbeec61c8cedc77c638770` |
| `bonsai/responses.tar.gz` | `ab02c1d3ee976f9e931b46bd41b07a5778d50a5175a42059316d12c18e71a6d0` |
| `bonsai/upstream.jsonl` | `007d44b344224957522fe18bd344bc6b7bbca15af1351fe2e92253b025decf76` |

| Control | Upstream scored | Paired scores | Comparison digest |
|---|---:|---:|---|
| Qwen | 0/30 | 0/30 | `87ab1629714bbc3f7c8fbe2496103b9b7b406c3a04d972db291d78756cb7e4fe` |
| Bonsai | 10/30 | 0/30 | `c46ef574ff4f60f0f88f0986d1924de6a673e278ca0d812077dace5fe23c5afa` |

See the [offline replay commands](../../../../tools/benchcad/README.md#matched-local-controls).

## Responses API captures

Each of the four API models returned 30 completed responses. The pinned
extractor returned a program for every model and record ID.
The capture reserved $9.093120 against the approved $10 budget, including
$0.568320 for the probe batches. Every admitted call returned a recorded
outcome. The API models' output is recorded under the OpenAI API terms.
[Capture protocol](../../../../docs/adr/0033-capture-matched-vision2code-predictions-with-stateless-api-calls.md) ·
[OpenAI API terms](https://openai.com/policies/services-agreement/)

`capture.json` pins the manifest, prompt, reservations, and each
configuration's response archive and prediction hashes. `reservations.jsonl`
keeps the budget reservation for each model and official record ID in
dispatch order. Each model directory holds the captured predictions and
the original response body bytes in `responses.jsonl.gz` in official
record ID order. The archives keep the BenchCAD source and licence
alongside the target hash for every record.

## Grading evidence

Each API arm's `upstream.jsonl` records all 30 observed upstream grades
with hashes of the exact extracted programs and frozen STEP targets. The
controls reuse their recorded upstream grades. Every arm's
`rescore.json.gz` contains the typed Gym score rows from
`vision2code.py replay --workers 4 --score-timeout 60`, with verbatim
diagnostics, original-coordinate IoU, field metrics and reward. The archived
Gym program hashes identify the text run by Gym, including the empty
program used for missing or blank predictions.

Luna's candidate and the frozen target for `lobed_knob_001098_s20260505`
are each a single solid with six lobes and a bore. Their measured widths
are 0.96 and 80 respectively. The local diagnostic run is recorded in
`.scratch/inspect/benchcad-matched/gpt-6-luna/lobed_knob_001098_s20260505/`.
Its `diagnostic_worker.py` traces exceptions from the pinned upstream
scorer in the locked oracle environment under the grading limits of
2.5 GiB address space per process and 60 s per job.
[Isolation and pins](../../../../docs/adr/0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md#isolation-and-pins)

- `diagnostic-pair.txt` records 0.0000 for the captured program against the
  frozen target after a `MemoryError` while voxelizing the candidate. The
  frozen grade preserves that return as `scored`.
- `diagnostic-self.txt` records 1.0000 for the frozen target against itself
  with no exception.
- `diagnostic-reduced.txt` records 0.0000 for the reduced two-lobe solid
  against itself after a `MemoryError` during voxelization.

The oracle-only regression reproduces the reduced case from committed inputs.
[Voxelization regression](../../regression/benchcad-voxelization-lobed-cap/README.md)

Terra's `lobed_knob_006797_s20260505` has upstream voxel IoU 0.9833
and Gym `voxel_iou_64` 0.967308. The candidate is about 1 unit wide and
the target is about 100. Gym's original-coordinate IoU is zero.

For Sol's `venturi_tube_006884_s20260505`, the largest difference among
pairs with positive upstream IoU, upstream returned 0.2943 and Gym
`voxel_iou_64` was 0.485567. The inspected Gym and upstream candidates
both have a thin through-bore, one solid, genus one and volume
0.00705400648. The two field measurements differ even with matching
candidate bounds and face kinds.

Luna's three Gym `OpProfileError` rows have intersecting input
profiles. In the stand `phone_stand_009177_s20260505`, the positive
vertical lip crosses the base edge at its start. In
`venturi_tube_000123_s20260507` and `venturi_tube_001886_s20260505`, each
closing bore edge cuts through the waisted outer profile. The archived
rows retain the refusal and the upstream grade for each.

## Replay verification

A fresh local x86-64 replay of all six arms matched every comparison
and Gym digest in the report. Each arm used four workers, a 60 s score
deadline and the frozen upstream grades. Both graders recorded zero
timeouts in the 180 rows. The joined JSON digest is
`2df4c2839c70ead6e5d634b4059534a7cda0ea74cb7675d21886ca0af619ec96`.
[Report and arm digests](../../../../docs/reports/benchcad-vision2code-model-comparison.md#offline-reproduction)

GitHub Actions replayed the frozen bundles at diagnostic commit
`cfe794b02ea46b509959016a0470b1e1563e7054`. The `ubuntu-latest` job ran on
x86-64 and `ubuntu-24.04-arm` ran on aarch64. Each job verified all six
comparison and all six Gym digests with four workers and the 60 s score
deadline. The two artifacts' digest records matched byte for byte and
showed zero timeouts in both graders. Aggregating each artifact's replay
tables produced JSON and Markdown byte-identical to the local comparison.
[Replay run and artifacts](https://github.com/arris-labs/arris-gym/actions/runs/46206416666)
