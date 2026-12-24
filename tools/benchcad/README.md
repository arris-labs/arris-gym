# BenchCAD Vision2Code pilot

[ADR-0032](../../docs/adr/0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md)
records the upstream revision, target contract and isolation. The smoke
checks all 300 C1 IDs and reference program hashes, then captures the first
part by stem in each family. It writes reference exports, the candidate
exports from the extracted reference responses, canonical four-view PNGs,
Gym inspection dumps and a hash and parity record to a new output directory.

Run from the arris-gym root on Linux with unprivileged user namespaces,
bubblewrap, util-linux, system CPython 3.12 and software Mesa EGL.

```sh
git clone https://github.com/BenchCAD/BenchCAD-main.git .scratch/benchcad-upstream
uv sync --locked --project tools/oracle --python /usr/bin/python3.12
uv run --locked python tools/benchcad/vision2code.py smoke \
  --upstream .scratch/benchcad-upstream --out .scratch/benchcad-smoke
BENCHCAD_CHECKOUT=.scratch/benchcad-upstream \
  uv run --locked pytest tests/test_benchcad_vision2code.py -m 'oracle or not oracle'
```

The driver reads the upstream sources from the pinned Git object. It fetches
the pinned BenchCAD corpus through the usual Hugging Face cache. Set
`HF_HUB_OFFLINE=1` for a populated cache. The oracle-marked tests run
without the corpus or network after the upstream checkout and oracle venv
are present.

The [smoke fixtures](../../tests/fixtures/benchcad-vision2code/smoke/README.md)
are the frozen captured bytes and the upstream IoU record. Fresh capture
generates fresh STEP headers. Use the frozen files when checking the
recorded full-file hashes.

## Vision2Code retry capture

Run `prepare-retries` to verify the 300 original API records and write the
eligible Gym execution failures. The capture needs the pinned upstream
checkout, a Standard rate snapshot verified on the capture date and
`OPENAI_API_KEY`. It validates each model's synthetic probe before sending
official retries under the combined USD 2 ceiling.
[ADR-0057](../../docs/adr/0057-bound-and-replay-benchcad-vision2code-retries.md)

```sh
uv run --locked --offline python tools/benchcad/vision2code.py prepare-retries \
  --out .scratch/vision2code-retries/base
uv run --locked python tools/benchcad/vision2code.py capture-retries \
  --upstream .scratch/benchcad-upstream --base .scratch/vision2code-retries/base \
  --rates .scratch/vision2code-retries/rates.json --out .scratch/vision2code-retries/live
```

The dispatch journal retains each reservation with its exact API payload
and any response or transport outcome. The capture extracts response text
in the pinned BenchCAD worker and executes each extracted program in a
fresh Gym sandbox. A resumed capture retains every reservation. An
interrupted official reservation ends that ID's trajectory. An interrupted
probe stops the capture. Numeric token overage stops all dispatch even
when other response fields fail validation. Resume uses the existing
capture directory and its original evidence.

Each retry request uses the frozen prompt and render. A separate input text
item quotes the immediately preceding extracted program and Gym execution
diagnostic as JSON. Luna and Terra use low reasoning effort. Astra retries
use 6.3 medium, while its frozen originals are 6.2 low. All calls use the
same Standard, tool-free and storage-disabled controls as the original capture.

The capture-date rate snapshot records `as_of` as an ISO date, `service_tier`
as `"default"` and `cache_write_minutes` as `30`. Its `models` object keys are
the three requested retry models. Each rate has decimal strings for
`input`, `cached_input`, `cache_write` and `output` in USD per million
tokens. The schedule charges the full allowance for each call and probe.
The payload check counts the escaped UTF-8 text bytes plus allowances
for one frozen-size PNG and message framing. Probe validation checks
echoed controls and reconciles usage, including reasoning within the
output cap.

`grade-retries` uses the pinned local BenchCAD checkout and the locked
x86-64 oracle environment to check extraction and
grade delivered retries. `replay-retries` runs offline with the frozen
capture and both grade files. It writes one attempt history and comparison
tables for budgets zero through three.
[Commands, frozen inputs and CC BY 4.0 attribution](../../tests/fixtures/benchcad-vision2code/retries/README.md) ·
[Retry report](../../docs/reports/benchcad-vision2code-retries.md)

## Compound STEP controls

Capture the six controls from their pinned program bytes using the same
isolated export, render and grade jobs. Use a new destination. The
evidence records per-piece triangle attribution in the actual render and
grade mesh inputs, along with world bounds before normalization.
[Control provenance and results](../../tests/fixtures/benchcad-compound-targets/controls/README.md)

```sh
uv run --locked --offline python tools/benchcad/compound_targets.py controls \
  --upstream .scratch/benchcad-upstream --out .scratch/compound-targets/controls
BENCHCAD_CHECKOUT=.scratch/benchcad-upstream \
  uv run --locked --offline pytest tests/test_benchcad_compound_targets.py \
  -m 'oracle or not oracle'
```

The live tests compare the new exports' STEP data-section hashes and
replay both mesh input paths on the frozen exports. Full-file STEP hashes
include their captured headers. The capture records PNG hashes for its
software EGL environment.

Replay the frozen geometry controls offline with the pinned arris wheel.
The geometry worker records world placement and pairwise interference.
The body worker checks and measures the serialized body for each
combination of separated controls.
[Geometry evidence and reproduction](../../tests/fixtures/benchcad-compound-targets/README.md)

```sh
uv run --locked --offline python tools/benchcad/compound_targets.py geometry \
  --out .scratch/compound-geometry.json
uv run --locked --offline pytest tests/test_benchcad_compound_geometry.py
```

Capture the full C2 compound cohort using the pinned corpus and a new
destination. The command verifies the program index, oracle reports and
fidelity table, then joins every corpus program by stem and program hash.
An oracle success with more than one solid enters the capture. Repeat
`--stem ID` to exercise a subset after checking the whole join.

```sh
HF_HUB_OFFLINE=1 uv run --locked --offline --extra corpus python tools/benchcad/compound_targets.py capture \
  --upstream .scratch/benchcad-upstream --out .scratch/compound-targets
```

`manifest.json` holds one row per selected ID in stem order. Each row
records the oracle measures and data-section hash, the fidelity outcome
and the upstream export, render and grade observations or typed failures.
`exports/ID.step.gz` holds the original upstream STEP bytes. The command
checks the decompressed bytes against both recorded hashes before passing
them to the render and grade jobs. The grade trace reads both mesh inputs
from the same frozen bytes. `renders/ID.png` holds the captured renders.
`diagnostics.json` holds host details, elapsed times and worker messages.
Capture defaults to four workers and accepts up to eight, with each job
bound to a single CPU under ADR-0032's original limits.

For the committed capture, run the focused audit on the same frozen
exports to recheck seven incomplete traces and two piece attribution
discrepancies. The audit uses the ordinary helpers for the incomplete
traces, and reads the whole-shape face triangulations to recheck the
two worm screws without remeshing their pieces.
The audit expects both the ordinary render and the grade trace to fail
on the same seven IDs. An unexpected success stops the audit. Preflight
checks all three mesh records for identical piece bounds, volumes and
triangle counts, with every triangle attributed. These checks assume
the pinned helpers use the same tessellation settings.

```sh
uv run --locked --offline python tools/benchcad/compound_targets.py audit \
  --upstream .scratch/benchcad-upstream --bundle tests/fixtures/benchcad-compound-targets \
  --out .scratch/compound-capture-audit.json
cmp .scratch/compound-capture-audit.json tests/fixtures/benchcad-compound-targets/capture-audit.json
```

Replay Gym admission from the frozen STEP bytes and use the recorded
upstream render, mesh and self-grade checks for preflight. Use a new output
directory. The replay verifies the pinned program identity and both STEP
hashes. It counts every selected ID and lists the IDs eligible for model
dispatch in `replay.json` under `summary.eligible`. The replay runs without
model predictions, so its paired model means are unavailable. Use the
calibrated 1,800 s deadline for the full frozen replay.
[Admission and preflight rules](../../docs/adr/0048-admit-verified-compound-step-targets.md) ·
[Replay calibration](../../docs/adr/0049-calibrate-the-benchcad-compound-target-replay-deadline.md)

```sh
uv run --locked --offline python tools/benchcad/compound_targets.py replay \
  --bundle tests/fixtures/benchcad-compound-targets --out .scratch/compound-targets/replay \
  --target-timeout 1800
```

`diagnostics.json` holds the machine, target deadline, elapsed seconds per
ID and worker messages. Repeat `--stem ID` to time selected IDs with one
replay worker. `--target-timeout SECONDS` sets the positive, finite deadline
shared by the step and body workers for each target. It defaults to 5 s.

Compare a fresh full replay against the pin. The comparison checks each
row, the canonical digest and the complete file bytes.
[Frozen replay and timing cases](../../tests/fixtures/benchcad-compound-targets/README.md#frozen-gym-replay) ·
[Local and CI verification](../../docs/reports/benchcad-compound-step-targets.md#calibrated-replay-verification)

```sh
BENCHCAD_COMPOUND_REPLAY=.scratch/compound-targets/replay \
  uv run --locked --offline pytest tests/test_benchcad_compound_replay.py -k fresh_replay
```

## One-shot generation

Use a bundle with the frozen manifest and `targets/ID.step` and
`renders/ID.png` for every official record ID. The generation command checks
every target and render hash, including for a smoke that selects a few IDs.
It runs the pinned upstream prompt builder with the default four camera
hints and its cached canonical render. The model gets the system and user
text and one four-view PNG. The pinned extractor converts the raw response
to the UTF-8 program stored for both graders. Generation runs neither grader.

The local worker uses Qwen/Qwen3-VL-4B-Instruct in BF16 on CUDA, with greedy
decoding and up to 2,048 generated tokens per image. Install the worker in
a separate Python 3.12 environment and cache the pinned Apache-2.0 model
once before running offline. [Model snapshot](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct/tree/ebb281ec70b05090aa6165b016eac8ec08e71b17)

```sh
uv venv --python 3.12 .scratch/benchcad-vlm
uv pip install --python .scratch/benchcad-vlm/bin/python \
  --index-url https://download.pytorch.org/whl/cu128 \
  'torch==2.10.0+cu128' 'torchvision==0.25.0+cu128'
uv pip install --python .scratch/benchcad-vlm/bin/python \
  'transformers==4.57.6' 'pillow==12.1.1' 'safetensors==0.8.0' 'huggingface_hub==0.36.2'
.scratch/benchcad-vlm/bin/hf download Qwen/Qwen3-VL-4B-Instruct \
  --revision ebb281ec70b05090aa6165b016eac8ec08e71b17
uv run --locked python tools/benchcad/vision2code.py generate \
  --upstream .scratch/benchcad-upstream --bundle BUNDLE \
  --model-python .scratch/benchcad-vlm/bin/python --out BUNDLE/predictions.jsonl
```

The destination must be new. For a smoke, pass `--record-id ID` once per
selected ID and use a separate destination. The command writes one row per
attempted ID in official record ID order, keeping blank responses and
generation or extraction failures. If the worker process or its protocol
fails during generation, the command writes a `generation_failed` row for
the current ID before exiting with the worker error. Replay counts any
remaining unattempted IDs as missing.

### Qwen prompt comparison inputs

The frozen 30-task probe compares fresh default and compact captures. The
compact prompt increases successful parses from 2 to 26 and reduces
token-cap stops from 26 to nine. Both graders return zero scores for both
arms. The failed gate skips the 270-task confirmation. Offline CI at four
workers and a 60 s score deadline reproduces both Gym tables and all
comparison outputs on x86-64 and aarch64.
[Report](../../docs/reports/benchcad-vision2code-qwen-prompt.md) ·
[Capture and replay hashes, timing and CI evidence](../../tests/fixtures/benchcad-vision2code/qwen-prompt/README.md)

Prepare the probe's 30 matched tasks or the 270-task confirmation cohort
offline from the committed pilot archive. The command verifies the
canonical manifest and each selected STEP and PNG before writing the output
directory with `manifest.json`, `targets/` and `renders/`.

```sh
uv run --locked python tools/benchcad/vision2code.py prepare-qwen \
  --cohort probe --out .scratch/benchcad-qwen-probe
uv run --locked python tools/benchcad/vision2code.py prepare-qwen \
  --cohort confirmation --out .scratch/benchcad-qwen-confirmation
```

The exact default and compact prompts use the same model and runtime pins
listed above. The compact prompt retains the four camera views and
normalization hints and asks for plain Python.
[Frozen prompts and input hashes](../../tests/fixtures/benchcad-vision2code/qwen-prompt/README.md)

Use a prepared probe bundle and the pinned model environment to capture an
arm. Each arm needs a new output directory.

```sh
uv run --locked --offline python tools/benchcad/vision2code.py capture-qwen \
  --upstream .scratch/benchcad-v2c-upstream --bundle .scratch/benchcad-qwen-probe \
  --model-python .scratch/benchcad-vlm/bin/python --arm default \
  --out .scratch/benchcad-qwen-capture/default
```

Run the compact arm with `--arm compact` and its own output directory.
Both arms send the frozen system and user texts and the canonical PNG
for each task. The pinned extractor supplies the program bytes recorded
with the raw response. The capture runs without grading.

Each output directory holds the frozen `manifest.json`, `predictions.jsonl`,
`telemetry.jsonl` and `capture.json`. The metadata binds both JSONL files,
the manifest, the prompt, the model and its runtime. The JSONL files have
one row per attempted ID in official record ID order. A worker exit
ends dispatch and preserves the attempted rows with `complete: false`.
Keep that directory with the run evidence. Confirmation requires the
compact arm and verified passing probe evidence supplied with `--decision`.

Grade a complete arm and replay the resulting bundle.

```sh
uv run --locked --offline python tools/benchcad/vision2code.py grade-qwen \
  --upstream .scratch/benchcad-v2c-upstream --bundle .scratch/benchcad-qwen-probe \
  --capture .scratch/benchcad-qwen-capture/default --out .scratch/benchcad-qwen-grade/default \
  --workers 4
uv run --locked --offline python tools/benchcad/vision2code.py replay \
  --bundle .scratch/benchcad-qwen-grade/default --out .scratch/benchcad-qwen-replay/default \
  --workers 4 --score-timeout 60
```

Grading validates the full capture and every target before opening the
upstream worker. It binds `upstream.jsonl` and `parse.jsonl` to the capture
in `grade.json`. The compile check receives the exact UTF-8 program in an
isolated worker. Grade workers use distinct CPUs when the caller's CPU mask
allows it.

For offline replay, replace `--upstream` with `--frozen ARM_DIR`. The
frozen directory supplies `grade.json`, `upstream.jsonl` and `parse.jsonl`.
Both forms of grading support `--record-id ID` to validate full inputs and
materialize a one-task bundle suitable for `timing.py`. Alternatively, pass
`--record-id ID` to `replay` to score one task from a full bundle.

Freeze an arm by putting its four capture files, `grade.json`,
`parse.jsonl`, `upstream.jsonl` and `rescore.json.gz` in one directory named
`default` or `compact`. Create `rescore.json.gz` with
`gzip -n -c REPLAY_ARM/rescore.json`. The probe has both arm directories
under the same root. The confirmation has only `compact`.

```sh
uv run --locked --offline python tools/benchcad/vision2code.py compare-qwen \
  --frozen FROZEN_PROBE --replays REPLAY_ROOT --out NEW_COMPARISON_DIR
```

The comparison reconstructs the targets from the pilot and reads the
frozen arm evidence offline. Omit `--replays` to regenerate from only the
frozen inputs. With `--replays`, each arm directory under that root also
supplies a fresh `rescore.json` and `comparison.json` for verification.
Both forms write the same `comparison.json`, `comparison.md` and
`decision.json`.

Put the generated comparison files alongside the probe arm directories
before supplying `--decision FROZEN_PROBE/decision.json` to capture the
compact confirmation arm. Capture recomputes the probe report and verifies
its decision from the frozen arms before opening the model worker. Use
`compare-qwen` on the confirmation root to report its separate 270 tasks.

### Responses API probes

After approval for paid API calls, supply `OPENAI_API_KEY` in the
environment and run the four synthetic PNG probes in a new directory.
For a local Mihomo HTTP listener, set
`HTTPS_PROXY=http://127.0.0.1:7890` in the same environment.
Pass the approved probe budget in USD. The command requires an estimated
$0.284160 reservation for the four calls.

```sh
uv run --locked python tools/benchcad/probe_responses.py \
  .scratch/benchcad-responses-probe --budget-usd APPROVED_PROBE_BUDGET
```

The directory contains the synthetic PNG and one response record per
requested model. Each record keeps the request and render hashes, returned
model ID and available usage, and the exact HTTP response body as base64.
Inspect the returned controls, status and answer before official capture.
The wire checks run offline with `uv run --locked pytest
tests/test_benchcad_responses.py`.
[ADR-0033](../../docs/adr/0033-capture-matched-vision2code-predictions-with-stateless-api-calls.md)

For the 90-task expansion, the probes and official calls share the
approved $22 USD cap. After verifying the live prices, save a JSON rate
snapshot with an ISO date in `as_of` and `models` keyed by
`gpt-6.1-terra` and `gpt-6.2-astra`. Each model has `input`,
`cached_input`, `cache_write` and `output` in USD per million Standard
short-context tokens. Use the 30-minute cache-write rate.

```sh
uv run --locked python tools/benchcad/probe_responses.py \
  .scratch/benchcad-expansion-probes --cohort expansion \
  --rate-snapshot .scratch/benchcad-expansion-rates.json --budget-usd 22
```

The expansion command checks the reservation for both probes and all 180
official attempts before sending a probe. The probe directory retains the
exact rates and the reservation journal, with each entry persisted before
dispatch. An interrupted attempt still consumes its reservation. Preserve the
directory as evidence if a probe is interrupted.
[ADR-0035](../../docs/adr/0035-expand-the-matched-benchcad-vision2code-comparison.md)

### Matched Responses API capture

Prepare the matched bundle before starting the paid run. Supply the
approved total budget, including any probe reservations. Set
`OPENAI_API_KEY` and the approved proxy in the environment before launch.
The capture requires a new output directory.

```sh
uv run --locked python tools/benchcad/vision2code.py prepare-matched \
  --out .scratch/benchcad-matched
uv run --locked python tools/benchcad/vision2code.py capture-matched \
  --upstream .scratch/benchcad-upstream --bundle .scratch/benchcad-matched \
  --out .scratch/benchcad-matched-responses --workers 8 \
  --budget-usd APPROVED_TOTAL_BUDGET --prior-reserved-usd PROBE_RESERVATIONS
```

The command checks the committed manifest, both asset hashes for every
task, and the pinned default prompt before dispatch. It reserves the
estimated maximum per call before dispatch and keeps each reservation
through HTTP and transport failures. At the first call that would
exceed the limit, it finishes outstanding calls and records the remaining
IDs as budget skips. Each sent call has one attempt. The live
`reservations.jsonl` journal records each reservation, and
`MODEL/attempts/ID.json` holds each received outcome as it arrives. A
reservation without an attempt file in an interrupted run has uncertain
delivery.

The completed output contains `capture.json` with manifest, prompt,
reservation, response archive and prediction hashes. Each arm has
`responses.jsonl.gz` and `predictions.jsonl` in official record ID
order. The archive retains the original response body and available
telemetry, typed transport and HTTP outcomes, and budget skips. The
pinned extractor receives any returned assistant text, including partial
text. Predictions use the requested model for `model` and the returned
model for `model_revision`, with `unavailable` when no model ID was
returned. Both files contain every task in the selected cohort. The
archive distinguishes budget skips from attempted generation failures. [OpenAI API terms](https://openai.com/policies/services-agreement/)

For the expansion, prepare the 90-task selection offline, then pass the
probe directory and the same rate snapshot to capture. The capture counts
both probe reservations and verifies that the two probes returned the
requested models, Standard processing and input usage within the estimate.
It checks that the full remaining run fits before dispatch and stops
admitting calls if an attempt exceeds the input estimate. Use the original
probe directory for this run. Once it admits a capture, it records that
fact to prevent a second capture after interruption.

```sh
uv run --locked --offline python tools/benchcad/vision2code.py prepare-matched \
  --cohort expansion --out .scratch/benchcad-expansion
uv run --locked python tools/benchcad/vision2code.py capture-matched \
  --cohort expansion --upstream .scratch/benchcad-upstream \
  --bundle .scratch/benchcad-expansion --out .scratch/benchcad-expansion-capture \
  --rate-snapshot .scratch/benchcad-expansion-rates.json \
  --probes .scratch/benchcad-expansion-probes --budget-usd 22
```

For expansion capture, `capture.json` also records the hashes of
`rates.json` and the files archived under `probes/`. If observed input
usage exceeds the estimate, in-flight calls finish and reserved calls
still awaiting dispatch become budget skips. Both arms retain every row.
Every journaled reservation counts toward the cap, and `capture.json`
records why admissions stopped.

## Offline replay

From the repository root, unpack the [frozen 300-record bundle](../../tests/fixtures/benchcad-vision2code/baseline/README.md)
and replay using the locked Gym environment.

```sh
bundle=$(mktemp -d)
tar -xzf tests/fixtures/benchcad-vision2code/baseline/bundle.tar.gz -C "$bundle"
uv run --locked python tools/benchcad/vision2code.py replay \
  --bundle "$bundle" --out OUT --workers 4 --score-timeout 60
```

Replay uses the main environment and a frozen bundle. It checks the entire
bundle before any scoring, including when `--record-id ID` selects a single
task. Use a new output directory. The score deadline defaults to Gym's 30 s.

- `manifest.json` is an object with `version` (1), `pins` and a nonempty
  `tasks` array. The pins are `code_gen_revision`, `upstream_commit` and
  `oracle_lock_sha256`. Each task records `record_id`, `stem`, `family`,
  `source`, `licence`, `reference_sha256`, `target_sha256`, `step_sha256`
  and `render_sha256`. An official record ID equals its stem.
- `targets/ID.step` holds the exact UTF-8 bytes used by both graders.
  `target_sha256` hashes the whole file and `step_sha256` hashes the data
  section. It is null if the STEP has no data section.
- `predictions.jsonl` contains one object per captured prediction. Each has
  `record_id`, `model`, `model_revision`, `licence`, `prompt`,
  `prompt_sha256`, `render_sha256`, `decoding` (an object), `raw_response`,
  `raw_response_sha256`, `program` and `program_sha256`. The `licence` field
  records the terms of the model snapshot. Text hashes cover
  the recorded UTF-8 bytes, including whitespace. A `generation_failed`
  record has null response and program. An `extraction_failed` record
  keeps the response and has null program. Both use the optional `failure`
  field and null hashes for absent text. A missing prediction row or an
  extracted blank program is counted, with Gym running an empty program.
- `upstream.jsonl` contains one object per manifest ID with `record_id`,
  `target_sha256`, `program_sha256` (null if absent) and `grade`. The grade
  has `outcome`, `iou` and an optional `message`. A `timeout` or `crash`
  also records `stage` as `export` or `scoring`. The hashes link the grade
  to the frozen inputs. A `scored` grade confirms export and a metric
  return. A reported zero can also come from the metric catching a
  failure, so these outcomes alone cannot establish upstream invalidity.

Replay writes `rescore.json` and `rescore.md` for Gym and
`comparison.json` and `comparison.md` for the join. The comparison uses
official record ID order, names timeout stages, counts all tasks, and
shows denominators for paired and survivor means. The digest is the
SHA-256 of sorted-key, compact JSON with ASCII escapes, excluding the
digest field and trailing newline. The comparison omits diagnostic
messages and timings. The Gym JSON and frozen upstream rows retain
diagnostic messages, and run timing belongs with the run evidence.

### Matched local controls

From the repository root, prepare the [matched selection](../../tests/fixtures/benchcad-vision2code/matched/README.md)
in a new directory. The command verifies the selected manifest, copies its
STEP targets and PNGs from the frozen pilot, and checks each control's
prediction and grade hashes. The root holds the shared manifest, targets
and renders. The `qwen` and `bonsai` subdirectories each hold a ready-to-replay
bundle.

```sh
bundle=.scratch/benchcad-matched
uv run --locked python tools/benchcad/vision2code.py prepare-matched --out "$bundle"
uv run --locked python tools/benchcad/vision2code.py replay \
  --bundle "$bundle/qwen" --out "${bundle}-qwen-replay" --workers 4 --score-timeout 60
uv run --locked python tools/benchcad/vision2code.py replay \
  --bundle "$bundle/bonsai" --out "${bundle}-bonsai-replay" --workers 4 --score-timeout 60
```

### Matched API grades

`grade-matched` grades the four API arms using the captures committed under
`tests/fixtures/benchcad-vision2code/matched/` and the targets from
`--bundle`. Each `capture-matched --out` directory is a separate capture
that must be deliberately frozen into those fixtures before the grader
will use it. The grader checks the frozen capture manifest, prediction
file and per-record text hashes before dispatch. Each upstream export and
voxel measurement runs in its own isolated job with a 60 s deadline.
The generated bundles retain the controls' historical upstream grades
alongside the fresh API grades. Use a new output directory.

Before a full fresh grading run, time a known slow row in a diagnostic
batch at the planned worker count. Use `with open_upstream(checkout) as
upstream:` from `tools/benchcad/vision2code.py` and pass the frozen target
and program bytes to `upstream.grade(target, program)` to exercise the
same isolated export and score. The expansion row
`lobed_knob_004155_s20260505` is a starting point. While the jobs overlap,
use `taskset -pc PID` on each isolated grader to check its effective CPU
placement. Jobs that share a CPU can cross the scoring deadline. Account
for that contention when choosing the worker count, and record the worker
count and CPU placement with the frozen grades.
[Expansion grading evidence](../../tests/fixtures/benchcad-vision2code/expansion/README.md#grading-evidence)

```sh
uv run --locked python tools/benchcad/vision2code.py grade-matched \
  --upstream .scratch/benchcad-upstream --bundle .scratch/benchcad-matched \
  --out .scratch/benchcad-matched-graded --workers 4
```

Use `--cohort expansion` to grade the frozen 90-task Terra and Astra
captures. Prepare the shared input bundle with the same cohort. The two
output bundles contain fresh upstream grades for those captures.

```sh
uv run --locked --offline python tools/benchcad/vision2code.py prepare-matched \
  --cohort expansion --out .scratch/benchcad-expansion/bundles
uv run --locked --offline python tools/benchcad/vision2code.py grade-matched \
  --cohort expansion --upstream .scratch/benchcad-upstream \
  --bundle .scratch/benchcad-expansion/bundles \
  --out .scratch/benchcad-expansion/graded --workers 4
```

Each API arm's `upstream.jsonl` binds the outcome, IoU and any
diagnostic to the captured program and target SHA-256. The frozen
matched fixtures keep those rows beside the API predictions. To
reassemble and replay all six arms using the frozen grades, run the
following commands in the main environment. Check free space before
preparing the bundle. This run creates the bundle and a sibling replay
directory under `.scratch/`. If using a separate CI worktree, include its
checkout, environment and downloaded replay artifacts in the space estimate.

```sh
mkdir -p .scratch
df -h . .scratch
bundle=.scratch/benchcad-matched-frozen
uv run --locked python tools/benchcad/vision2code.py prepare-matched \
  --include-api-arms --out "$bundle"
for arm in qwen bonsai gpt-6-luna gpt-6.1-terra gpt-6.2-sol gpt-6.2-astra; do
  uv run --locked python tools/benchcad/vision2code.py replay \
    --bundle "$bundle/$arm" --out "${bundle}-replay/$arm" --workers 4 --score-timeout 60
done
```

### Matched model comparison

Aggregate the six arms with the frozen upstream grades, capture telemetry
and committed Gym tables. This command reads the recorded evidence
offline and writes a new directory with `comparison.json` and
`comparison.md`. The JSON contains 180 joined rows in configuration and
official record ID order, including outcomes, score fields, input hashes,
token telemetry and the arm digests. A pair requires an upstream `scored`
grade and a Gym score with geometry IoU and field metrics. A useful pair
also requires positive normalized voxel IoU from both graders.

```sh
uv run --locked --offline python tools/benchcad/vision2code.py compare-matched \
  --out .scratch/benchcad-matched-comparison
```

To check freshly re-scored tables, run the six offline replays above
and pass their parent directory as `--replays "${bundle}-replay"`. The
command verifies each Gym digest against the committed table and checks
each comparison against the joined inputs. The two modes produce identical
comparison files. The committed report is the generated Markdown.
[Comparison report](../../docs/reports/benchcad-vision2code-model-comparison.md)

### Expanded model comparison

Use the frozen expansion bundles to compare Terra and Astra on all 90 tasks
per model. The report shows paired and useful counts for each family, the
same counts from the first matched comparison, and mean signed and absolute
voxel IoU gaps across pairs. Cost estimates use the rate snapshot in the
expansion capture. The command produces JSON and Markdown from frozen evidence.

```sh
uv run --locked --offline python tools/benchcad/vision2code.py compare-matched \
  --cohort expansion --out .scratch/benchcad-expansion-report
```

To verify fresh Gym results against the frozen tables and regenerate the
same comparison files, prepare and replay both arms offline.

```sh
bundle=.scratch/benchcad-expansion-frozen
uv run --locked --offline python tools/benchcad/vision2code.py prepare-matched \
  --cohort expansion --include-api-arms --out "$bundle"
for arm in gpt-6.1-terra gpt-6.2-astra; do
  uv run --locked --offline python tools/benchcad/vision2code.py replay \
    --bundle "$bundle/$arm" --out "${bundle}-replay/$arm" --workers 4 --score-timeout 60
done
uv run --locked --offline python tools/benchcad/vision2code.py compare-matched \
  --cohort expansion --replays "${bundle}-replay" \
  --out .scratch/benchcad-expansion-replayed-report
```

[Expansion report](../../docs/reports/benchcad-vision2code-expansion.md)

### Translation replay

Replay all 720 frozen arm records with the added `Workplane.translate(tuple)`
form. The commands below use the commit with the lift for the post-lift
replay. Run the same block from pre-lift commit `e19de38` with a separate
output location to reproduce the controls. Use a fresh `root` for each
checkout and the locked Gym environment.

```bash
root=$(mktemp -d)
fixture=tests/fixtures/benchcad-vision2code
vision2code=(uv run --locked --offline python tools/benchcad/vision2code.py)
mkdir "$root/pilot"
tar -xzf "$fixture/baseline/bundle.tar.gz" -C "$root/pilot"

"${vision2code[@]}" prepare-matched --include-api-arms --out "$root/matched"
"${vision2code[@]}" prepare-matched --cohort expansion --include-api-arms --out "$root/expansion"
"${vision2code[@]}" prepare-qwen --cohort probe --out "$root/qwen-input"
for arm in default compact; do
  frozen="$fixture/qwen-prompt/probe/$arm"
  "${vision2code[@]}" grade-qwen --bundle "$root/qwen-input" --capture "$frozen" \
    --frozen "$frozen" --out "$root/qwen-$arm"
done

for arm in pilot qwen-default qwen-compact \
  matched/{qwen,bonsai,gpt-6-luna,gpt-6.1-terra,gpt-6.2-sol,gpt-6.2-astra} \
  expansion/{gpt-6.1-terra,gpt-6.2-astra}; do
  "${vision2code[@]}" replay --bundle "$root/$arm" --out "$root/replay/$arm" \
    --workers 4 --score-timeout 60
done
```

From the checkout containing the translation fixture, verify the new
`comparison.json` and `rescore.json` files against its input hashes,
digests, pair counts and changed statuses. Set `BENCHCAD_TRANSLATE_BEFORE`
to the pre-lift replay root to verify that run as well.

```sh
BENCHCAD_TRANSLATE_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_translate_replay.py
```

Use each arm's replay output for the translation comparison.
`compare-matched --replays` and `compare-qwen --replays` check their
historical digests.
[Translation report](../../docs/reports/benchcad-vision2code-translate.md)

### Box-centering replay

Run the same 11-arm [replay sequence](#translation-replay) on the checkout
with the box-centering lift. Use the translation CI output as the control,
or reproduce it with the same sequence at `0a5fb75`. The verification
test checks the compact record and re-scores the changed programs offline.
Supply both artifact roots to verify input identity, all arm digests and
the full row-by-row diff.
[Translation CI artifacts](../../tests/fixtures/benchcad-vision2code/translate/ci.md)

```sh
BENCHCAD_BOX_CENTERED_BEFORE="$control" \
  BENCHCAD_BOX_CENTERED_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_box_centered_replay.py
```

[Box-centering report](../../docs/reports/benchcad-vision2code-box-centered.md) ·
[Box-centering CI artifacts](../../tests/fixtures/benchcad-vision2code/box-centered/ci.md)

### Standalone cylinder replay

Run the 11-arm [replay sequence](#translation-replay) with support for
`cq.Solid.makeCylinder`. Use the box-centering CI artifacts from
`71cce02` as the control, or reproduce that control with the same
sequence on that commit. The tests verify the frozen inputs and re-score
all changed programs offline. Supply both artifact roots to also verify
every arm's Gym and comparison digests and the full row-by-row diff.
[Control CI artifacts](../../tests/fixtures/benchcad-vision2code/box-centered/ci.md#reviewed-revision)

```sh
BENCHCAD_CQ_SOLID_BEFORE="$control" \
  BENCHCAD_CQ_SOLID_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_cq_solid_replay.py
```

[Standalone cylinder report](../../docs/reports/benchcad-vision2code-cq-solid.md)

### Workplane cleanup replay

Run the 11-arm [replay sequence](#translation-replay) with support for
`Workplane.clean()`. Use the reviewed cylinder CI artifacts as the
control, or reproduce that control with the same sequence at `16d3102`.
The verification test checks the frozen inputs and re-scores all changed
programs offline. Supply both artifact roots to also verify every Gym and
comparison digest and compare all 720 Gym rows.
[Cylinder CI artifacts](../../tests/fixtures/benchcad-vision2code/cq-solid/ci.md#full-matrices)

```sh
BENCHCAD_WORKPLANE_CLEAN_BEFORE="$control" \
  BENCHCAD_WORKPLANE_CLEAN_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_workplane_clean_replay.py
```

[Workplane cleanup report](../../docs/reports/benchcad-vision2code-workplane-clean.md)

### Workplane val replay

Run the 11-arm [replay sequence](#translation-replay) with support for
`Workplane.val()` and `Solid.BoundingBox()`. Use the reviewed cleanup CI
artifacts as the control, or reproduce that control with the same sequence
at `3ba99b17`. The verification test checks the frozen inputs and
reproduces the two paired val scores offline. Supply both artifact roots
to verify every Gym and comparison digest and compare all 720 Gym rows,
including the 14 historical blocker outcomes.
[Cleanup CI artifacts](../../docs/reports/benchcad-vision2code-workplane-clean.md#artifacts)

```sh
BENCHCAD_WORKPLANE_VAL_BEFORE="$control" \
  BENCHCAD_WORKPLANE_VAL_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_workplane_val_replay.py
```

[Workplane val report](../../docs/reports/benchcad-vision2code-workplane-val.md)

### arris 0.13.0 replay

Run the 11-arm [replay sequence](#translation-replay) with the locked
arris 0.13.0 wheel. Use the val replay artifacts as the 0.12.0 control, or
reproduce them with the same sequence at `bdb8a5c4`. Verify all 11 Gym and
comparison digests, frozen inputs and first blockers with the new root.
Supply both roots to also compare all 720 Gym rows to the control.

```sh
BENCHCAD_ARRIS_0_13_0_BEFORE="$control" \
  BENCHCAD_ARRIS_0_13_0_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_arris_0_13_0_replay.py
```

[Pin replay report](../../docs/reports/arris-0.13.0.md#vision2code-replay)

### Solid scale and placement replay

Run the 11-arm [replay sequence](#translation-replay) with support for
`Solid.scale`, `Solid.translate` and `Workplane(obj=solid)`. Use the
arris 0.13.0 pin replay as the control. The verification test checks the
frozen inputs and reproduces all 14 changed scores offline. Supply both
artifact roots to verify the per-arm digests and compare all 720 Gym rows
with the same-pin control.

```sh
BENCHCAD_SOLID_SCALE_BEFORE="$same_pin_control" \
  BENCHCAD_SOLID_SCALE_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_solid_scale_replay.py
```

[Scale replay and CI artifacts](../../docs/reports/benchcad-vision2code-solid-scale.md#cross-architecture-verification)

### Workplane rotation replay

Run the 11-arm [replay sequence](#translation-replay) with support for
`Workplane.rotate`. Use the verified scale replay artifacts as the
control. The offline test verifies every arm's Gym and comparison digests,
pinned versions and frozen inputs. Supply both roots to compare all 720
Gym rows by arm, official record ID and program hash.
[Scale replay artifacts](../../docs/reports/benchcad-vision2code-solid-scale.md#cross-architecture-verification)

```sh
BENCHCAD_WORKPLANE_ROTATE_BEFORE="$control" \
  BENCHCAD_WORKPLANE_ROTATE_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_workplane_rotate_replay.py
```

[Rotation replay report](../../docs/reports/benchcad-vision2code-workplane-rotate.md)

### Workplane list translation replay

Run the 11-arm [replay sequence](#translation-replay) with support for
`Workplane.translate(list)` on a solid or compound. Use the rotation
replay artifacts as the control. Supply both roots to verify the Gym
and comparison digests and compare all 720 Gym rows by arm, official
record ID and program hash.
[Rotation replay artifacts](../../docs/reports/benchcad-vision2code-workplane-rotate.md#cross-architecture-verification)

```sh
BENCHCAD_WORKPLANE_TRANSLATE_LIST_BEFORE="$control" \
  BENCHCAD_WORKPLANE_TRANSLATE_LIST_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_workplane_translate_list_replay.py
```

[List translation replay and CI artifacts](../../docs/reports/benchcad-vision2code-workplane-translate-list.md#cross-architecture-verification)

### Workplane pending rectangle translation replay

Run the 11-arm [replay sequence](#translation-replay) with support for
translating the visible wire of one pending rectangle. Use the list
translation replay artifacts as the control. Supply both roots to
verify the Gym and comparison digests and compare all 720 Gym rows
by arm, official record ID and program hash.
[List translation artifacts](../../docs/reports/benchcad-vision2code-workplane-translate-list.md#cross-architecture-verification)

```sh
BENCHCAD_WORKPLANE_TRANSLATE_PENDING_RECTANGLES_BEFORE="$control" \
  BENCHCAD_WORKPLANE_TRANSLATE_PENDING_RECTANGLES_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_workplane_translate_pending_rectangles_replay.py
```

[Pending rectangle replay and CI artifacts](../../docs/reports/benchcad-vision2code-workplane-translate-pending-rectangles.md#cross-architecture-verification)

### Explicit plane replay

Run the 11-arm [replay sequence](#translation-replay) with support for
explicit `cq.Plane` construction. Use the pending rectangle artifacts
as the control. Supply both roots to verify the Gym and comparison
digests and compare all 720 Gym rows by arm, official record ID and
program hash.
[Pending rectangle artifacts](../../docs/reports/benchcad-vision2code-workplane-translate-pending-rectangles.md#cross-architecture-verification)

```sh
BENCHCAD_CQ_PLANE_BEFORE="$control" \
  BENCHCAD_CQ_PLANE_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_cq_plane_replay.py
```

[Explicit plane replay and CI artifacts](../../docs/reports/benchcad-vision2code-cq-plane.md#cross-architecture-verification)

### Solid cone and Boolean replay

Run the 11-arm [replay sequence](#translation-replay) with support for
the five-argument `Solid.makeCone`, binary and four-tool `Solid.fuse`
and two-tool `Solid.cut`. Supply the explicit-plane control and the
new replay to verify their digests, frozen inputs and changed Gym rows.

```sh
BENCHCAD_SOLID_FUSE_BEFORE="$control" \
  BENCHCAD_SOLID_FUSE_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_solid_fuse_replay.py
```

Time each changed row with `tools/benchcad/timing.py <bundle> --record-id <id>`.
Both CI architectures reproduce 292 paired scores, 274 useful pairs and zero
Gym timeouts. Two upstream-scored knobs reach the unsupported one-tool
`Solid.cut` form.
[Solid cone and Boolean replay report](../../docs/reports/benchcad-vision2code-solid-fuse.md#verification-after-retirement-review)

### Standalone cut and cleanup replay

Run the 11-arm [replay sequence](#translation-replay) with support for
one-tool `Solid.cut` and zero-argument `Solid.clean`. Use the solid-fuse
retirement replay as the control, reproduced by the same sequence at
`eafea0d` or taken from either Vision2Code rerun artifact. Set `control`
to the directory containing the control's eleven arm outputs. Supply both
roots to verify the Gym and comparison digests, frozen inputs and changed
rows.
[Solid-fuse control artifacts](../../docs/reports/benchcad-vision2code-solid-fuse.md#verification-after-retirement-review)

```sh
BENCHCAD_SOLID_CUT_BEFORE="$control" \
  BENCHCAD_SOLID_CUT_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_solid_cut_replay.py

arm=matched/gpt-6-luna
mkdir -p "$root/timing/$arm"
for id in lobed_knob_002911_s20260505 lobed_knob_008970_s20260505; do
  uv run --locked --offline python tools/benchcad/timing.py "$root/$arm" --record-id "$id" \
    > "$root/timing/$arm/$id.json"
done
```

The local replay and both CI architectures reproduce eleven Gym and
comparison digest pairs with 294 paired scores, 274 useful pairs and
zero Gym timeouts. Both knobs reach scoring with frozen upstream voxel
IoUs of zero. The first unsupported form on two remaining upstream-scored
records is `cq.Wire`. Compare the probe score digests with the fixture.
The time margins depend on the runner.
[Standalone cut and cleanup report](../../docs/reports/benchcad-vision2code-solid-cut.md) ·
[Replay fixture](../../tests/fixtures/benchcad-vision2code/solid-cut/replay.json)

### Positional Vector translation replay

Run the [eleven-arm replay sequence](#translation-replay) with support for
positional vectors in `Workplane.translate`. The standalone-cut CI
artifacts provide the control. Set
`BENCHCAD_WORKPLANE_TRANSLATE_VECTOR_BEFORE` to an extracted standalone-cut
replay root to check every changed and unchanged Gym row.

```bash
BENCHCAD_WORKPLANE_TRANSLATE_VECTOR_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_workplane_translate_vector_replay.py
uv run --locked --offline python tools/benchcad/timing.py "$root/matched/bonsai" \
  --record-id phone_stand_007980_s20260505
```

Both architectures reproduce 295 paired scores, 275 useful pairs and zero
Gym timeouts across 720 records and 310 upstream scores. The Matched Bonsai
phone stand is the sole changed row. Of the remaining unsupported forms,
`cq.Wire` is the first blocker on two upstream-scored records.
[Replay and CI artifacts](../../docs/reports/benchcad-vision2code-workplane-translate-vector.md) ·
[Replay fixture](../../tests/fixtures/benchcad-vision2code/workplane-translate-vector/replay.json)

### Standalone wire and placed box replay

Run the eleven-arm replay sequence from `3892ac5` to reproduce the
standalone wire and placed box results. From a checkout containing the
verification test, set `control` to an extracted positional Vector
replay artifact to compare every record with its control.
[Replay commands](#translation-replay) ·
[Control artifacts](../../docs/reports/benchcad-vision2code-workplane-translate-vector.md#cross-architecture-verification)

```bash
BENCHCAD_CQ_WIRE_BEFORE="$control" \
  BENCHCAD_CQ_WIRE_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_cq_wire_replay.py
uv run --locked --offline python tools/benchcad/timing.py "$root/matched/gpt-6.2-astra" \
  --record-id phone_stand_000985_s20260505
```

Both architectures reproduce 296 paired scores, 276 useful pairs and zero
Gym timeouts across 720 records and 310 upstream scores. Astra earns a
useful score. Luna advances to `Solid.rotate`. The other 718 Gym rows
match the control field for field.
[Replay and CI artifacts](../../docs/reports/benchcad-vision2code-cq-wire.md) ·
[Replay fixture](../../tests/fixtures/benchcad-vision2code/cq-wire/replay.json)

### Standalone solid rotation replay

Run the eleven-arm replay sequence with `Solid.rotate`. Set `control`
to an extracted standalone wire replay artifact to compare all 720
records.
[Replay commands](#translation-replay) ·
[Control artifacts](../../docs/reports/benchcad-vision2code-cq-wire.md#verification-after-retirement-review)

```bash
BENCHCAD_SOLID_ROTATE_BEFORE="$control" \
  BENCHCAD_SOLID_ROTATE_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_solid_rotate_replay.py
uv run --locked --offline python tools/benchcad/timing.py "$root/matched/gpt-6-luna" \
  --record-id phone_stand_007788_s20260505
```

Both architectures reproduce 297 paired scores, 276 useful pairs and
zero Gym timeouts across 720 records and 310 upstream scores. Luna earns
one paired score with zero normalized voxel IoU from both graders.
The other 719 Gym rows match the control field for field.
[Replay and CI artifacts](../../docs/reports/benchcad-vision2code-solid-rotate.md) ·
[Replay fixture](../../tests/fixtures/benchcad-vision2code/solid-rotate/replay.json)


### arris 0.14.0 replay

Run the eleven-arm [replay sequence](#translation-replay) with the locked
arris 0.14.0 wheel. Use the verified standalone rotation artifacts from
0.13.0 as the control. Supply both roots to compare every Gym row by arm,
official ID and program hash. The test verifies both sets of digests and
reconciles all changes against the frozen inputs.

```sh
BENCHCAD_ARRIS_0_14_0_BEFORE="$control" \
  BENCHCAD_ARRIS_0_14_0_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_arris_0_14_0_replay.py
```

[CI verification](../../docs/reports/arris-0.14.0.md#cross-architecture-verification) ·
[Pin replay report](../../docs/reports/arris-0.14.0.md#vision2code-replay)

### arris 0.15.0 replay

Run the [eleven arms](#translation-replay) with the locked wheel.
Use the 0.14.0 replay directory as `$control` and the fresh output
as `$root/replay`. The test checks both digest pairs for each arm and
compares changed rows by official ID against the frozen inputs.

```sh
BENCHCAD_ARRIS_0_15_0_BEFORE="$control" \
  BENCHCAD_ARRIS_0_15_0_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_arris_0_15_0_replay.py
```

[Native verification](../../docs/reports/arris-0.15.0.md#cross-architecture-verification) ·
[Frozen retry checks](../../tests/fixtures/benchcad-vision2code/retries/README.md#retry-grades-and-replay)
