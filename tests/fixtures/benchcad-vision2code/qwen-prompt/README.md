# BenchCAD Vision2Code Qwen prompt comparison inputs

The probe reuses the 30-task matched manifest. The confirmation cohort is
the other 270 pilot tasks. `prepare-qwen` materializes either cohort offline
from the committed pilot archive, retaining the CC BY 4.0 STEP and PNG
bytes and the pilot manifests' source, licence and hash fields.
[Pilot archive and licence](../baseline/README.md) ·
[Protocol](../../../../docs/adr/0036-compare-two-prompts-on-the-pinned-qwen-model.md)

`default.json` and `compact.json` hold the exact system and user texts in
UTF-8 JSON, with sorted keys and no trailing newline. The default JSON
matches the serialized prompt from all 300 pilot predictions and the
pinned builder's system and user texts. The compact prompt retains the
default's camera and normalization hints and changes the output format
instructions.

| Input | SHA-256 |
|---|---|
| Probe `manifest.json` | `036ecb199b2c4843920e949eff3f142ae3132dd00af94484917ee3a1e3efbd10` |
| Confirmation `manifest.json` | `26c6dbe4f2185230d361691847b38cb79817c7dd10d7111703bf354d2320f05f` |
| `default.json` | `eb94505e1d3e73fa17a54abc4f84e7d3765e9b31dd194633d9cc2823c90391f0` |
| `compact.json` | `36d5882cb649734b8aa201755a97d90a775951b43055771387240ed53c6e2215` |

Each arm's `predictions.jsonl` keeps the raw response, extracted program
and any generation or extraction failure. Its `telemetry.jsonl` records
the corresponding `generated_tokens` and `stop_reason`. `eos` includes the
terminal token and takes precedence at the 2,048-token ceiling. `token_cap`
means the ceiling was reached without EOS. `unexpected` records other stop
conditions. Both fields are null when token telemetry is unavailable.
Extraction failures keep any observed token telemetry. `capture.json`
binds the two JSONL files to the manifest, prompt and pinned generation
configuration. A complete capture can include generation and extraction
failures.

## Frozen probe

`probe/default/` and `probe/compact/` each contain 30 fresh predictions,
their complete telemetry, the frozen upstream and compile-only grades,
and the compressed Gym rescore table. `grade.json` binds the capture and
both grade files. The raw responses and extracted programs of all 30
default predictions match the corresponding pilot bytes. The manifests
retain the CC BY 4.0 attribution for the BenchCAD inputs, and
`capture.json` records the model licence.

| Artifact | Default | Compact |
|---|---|---|
| Capture SHA-256 | `7593fcf03fe4f02fd8477af2ddc8abe76d820344c567bf5df367263dfb222e56` | `33fb4abd620a16ff92b646fe3dccbba4d9c7ec96fae7673e3bc1b2baab79ca14` |
| Gym digest | `ec74b7beaae1128f76ae1c520ed1f6893ddd0cabb74b6fc3937fadb8ad14e152` | `c6a98f4f229a4c248ce0992bb8cbefe2206435fcdae51d2b9fbdfe0a6bcef221` |

`probe/comparison.json` has digest
`880c1d3efae608b1fac3ee2792f00eafa5c9a5ce6a48be4bb639d88d5bab1bd7`.
`probe/decision.json` binds the comparison file by SHA-256
`476a8785502af9ddcb35096bf3e99e0c04692c7b207d48e10298b3da2c3824bd`.
[Replay and comparison commands](../../../../tools/benchcad/README.md)

### Local run evidence

Both captures ran on 2026-11-29 on Linux x86-64 with a Ryzen 9 7950X and
an RTX 5090 (32,607 MiB, driver 595.99.02). The preflight measured 66 GiB
free and loaded the cached checkpoint in the pinned runtime offline. The
synthetic white PNG smoke returned `white` with two generated tokens and
stop reason `eos`. The captures used BF16 on CUDA, greedy decoding and
the 2,048-token ceiling. The runtime pins are in each `capture.json`.

Grading used four workers under `taskset -c 28-31`, one logical CPU from
each of four separate cores. Four simultaneous isolated upstream runs of
the expansion's Astra prediction for `lobed_knob_004155_s20260505` all
scored 0.7694. The wall times on CPUs 28, 29, 30 and 31 were 13.065,
13.115, 13.215 and 13.114 s. Both Gym replays used four workers and a
60 s score deadline with the default 5 s program and target deadlines.
[Astra diagnostic input](../expansion/README.md)

| Arm | Capture wall time | Grading wall time | Replay wall time | Longest program in timing run | Longest target in timing run |
|---|---:|---:|---:|---:|---:|
| Default | 882.41 s | 3.81 s | 1.38 s | 0.224 s | 0.173 s |
| Compact | 448.51 s | 11.32 s | 1.28 s | 0.224 s | 0.164 s |

Each timing run loaded all 30 targets. All Gym rows stopped at the program
stage, with zero rows reaching scoring or nearing the score deadline.
The default arm had 28 `syntax` and two `unsupported_api` results. The
compact arm had four `syntax`, 25 `unsupported_api` and one `runtime`
result. Upstream recorded `export_error` on all 60 rows. Both graders
recorded zero timeouts.

### CI replay evidence

Run `46282022584` used commit `c3b6102`, four workers on four CPUs and a
60 s score deadline on each architecture. Each job rebuilt both verified
probe bundles and timed all 60 rows before replay. The longest program and
target steps took under 0.33 s on x86-64 and under 0.24 s on aarch64. All
targets loaded and every row ended at the program stage. The jobs reproduced
the local status counts and recorded zero upstream or Gym timeout rows.

| Architecture | Job ID | Timing wall time (default, compact) | Replay wall time (default, compact) |
|---|---:|---|---|
| x86-64 | `141406119547` | 2.67 s, 2.83 s | 2.70 s, 2.85 s |
| aarch64 | `141406119767` | 1.18 s, 1.20 s | 1.23 s, 1.27 s |

Both jobs matched the frozen Gym tables, comparison JSON, decision and
report byte for byte. The probe gained zero mean upstream IoU and had zero
qualifying candidate digests across zero families. The decision skipped
the 270-task confirmation.
[CI run and artifacts](https://github.com/arris-labs/arris-gym/actions/runs/46282022584) ·
[Generated report](../../../../docs/reports/benchcad-vision2code-qwen-prompt.md)
