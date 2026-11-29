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
