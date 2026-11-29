# Plan: benchcad-vision2code-one-shot

- Started: 2026-11-29
- Milestone: C3, re-scored benchmarks ([roadmap](../ROADMAP.md#c3--re-scored-benchmarks))
- Idea: `docs/ideas/benchcad-vision2code-one-shot.md` (absorbed, decision A in both rounds)
- CI ref: `plan/benchcad-vision2code-one-shot`. Arrange the ref push, the x86-64 and
  aarch64 timing and replay jobs, and verification reruns together at step 7.
  The workflow runs timing before replay on each architecture.

## Goal

Measure whether a compact prompt improves the pinned Qwen model's one-shot
generation on 30 shared BenchCAD Vision2Code tasks. Freeze fresh default and
compact captures, grade each program against the same target with both graders,
and publish the measured comparison in the repository. If the compact prompt
clears the accepted gate, capture and grade it on the remaining 270 pilot tasks.
Verify the frozen comparison offline on x86-64 and aarch64.

## Non-goals

The experiment uses one generation per task per configuration on the pinned
local checkpoint. Token-ceiling and model comparisons, retries with execution
feedback, paid APIs, training, broader target support and CadQuery subset work
such as `Workplane.translate` are separate work.

## Design deltas

- Record the protocol in ADR-0036 beside ADR-0032 and ADR-0034. Reuse the
  committed matched manifest for the probe. Its ten IDs per family are ranked
  by SHA-256 of the UTF-8 official record ID, with ties broken by ID. Derive
  confirmation from the exact pilot complement, 90 IDs per family. Verify the
  union against the 300-task pilot manifest. Both selections use the pilot's
  canonical PNGs and frozen STEPs, including their recorded hashes and licences.
- The control reruns the pinned default prompt. The compact prompt preserves
  the camera and normalization hints and asks for plain Python with short
  intermediate assignments and a final `result` assignment. Freeze the exact
  texts and hashes before the probe. Both use Qwen3-VL-4B-Instruct at the pilot
  revision, its pinned runtime, BF16 on CUDA, greedy decoding and a 2,048-token
  ceiling. Generation receives only the system text, user text and PNG.
- Keep `_Prediction` and the replay bundle format. Add per-ID Qwen telemetry
  alongside the prediction rows. Count generated token IDs, including a
  terminal special token, after the input prefix and before decoding. Classify
  the stop from the effective EOS IDs and budget. EOS wins if it lands at the
  ceiling. Record unexpected stops explicitly and use null when telemetry is
  unavailable. Preserve raw responses and capture failures, including telemetry
  when extraction fails. Bind the manifest, prompt, model and runtime pins,
  predictions and telemetry in each capture's metadata. Wall times and machine
  details go in the run evidence.
- Add `prepare-qwen`, `capture-qwen`, `grade-qwen` and `compare-qwen` to
  `tools/benchcad/vision2code.py`. Use `--cohort probe|confirmation` for input
  preparation and the selected manifest for the remaining commands. Reuse pilot
  asset validation, `_qwen`, `_generation`, `Upstream.grade`, `_Grade`, and the
  existing `replay` and comparison joins. `grade-qwen --frozen DIR` restores
  hash-bound upstream and compile outcomes offline. `--record-id` validates the
  complete inputs before materializing a one-task replay bundle for timing.
  Live grading pins concurrent workers to distinct allowed CPUs when available.
  Both isolated graders get the same extracted UTF-8 bytes and frozen STEP.
  Reuse the existing `arris_gym` API and reward version 1. Keep the legacy
  `generate` and frozen replays usable. `compare-qwen` reads each arm's
  capture files, hash-bound grades and `rescore.json.gz` under its cohort
  root. Confirmation checks the frozen probe arms and canonical
  `comparison.json` beside the supplied `decision.json` before dispatch.
- Freeze per-ID parse outcomes from isolated compile-only checks. Report parse,
  token and stop counts, telemetry availability, upstream outcomes, Gym statuses
  and stages, and repeated program and candidate digests by family and overall.
  Use ADR-0034 denominators. Show paired upstream voxel IoU, Gym `voxel_iou_64`,
  original-coordinate IoU and reward, along with useful pairs and timeout stages.
- Expand only when the compact arm gains at least 0.05 mean upstream voxel IoU
  across all 30 IDs and has paired scores with positive upstream IoU covering
  six or more distinct Gym candidate body digests and all three families.
  Compare the sum of per-ID differences in upstream ten-thousandths to 15,000,
  including zero for failures. Check family presence on the qualifying rows
  before deduplicating digests across families. Gym voxel IoU of zero still
  qualifies under this gate. Confirmation uses the frozen compact configuration
  and reports its own 270-task denominator. Require the passing probe decision
  and its evidence for confirmation dispatch.

## Steps

Grades set the execution tier. **[1]** routine follows a specified design with
mechanical tests. **[2]** careful verifies a numeric, geometric or semantic
case. **[3]** unproven establishes a new algorithm, isolation guarantee or
CadQuery semantic. **[conductor-run]** marks a background run over 110 s.

- [x] Step 1 **[2]** — Record the ADR and freeze the inputs. Implement
  `prepare-qwen --cohort probe|confirmation --out DIR` from the committed pilot
  archive. Test the exact 30/270 split, canonical manifests, asset hashes, and
  rejection of altered inputs. Freeze both prompt texts and verify the default
  against the pinned builder and the pilot capture.
- [x] Step 2 **[3]** — Instrument the existing Qwen worker and add
  `capture-qwen --upstream CHECKOUT --bundle DIR --model-python PY --arm
  default|compact --out DIR`. Test with a recording worker and frozen inputs.
  Cover EOS at and below the cap, cap without EOS, missing telemetry, worker
  exit and extraction failure. Property-test exact UTF-8 capture and hand-off.
  Keep incomplete captures as evidence and preserve one attempt per ID per arm.
- [x] Step 3 **[2]** — Add `grade-qwen --upstream CHECKOUT --bundle DIR
  --capture DIR --out DIR --workers N`. Validate the complete capture before
  dispatch and write replay-ready bundles with one hash-bound upstream grade
  per ID. Property-test the isolated compile check with arbitrary UTF-8. Exercise
  `grade-qwen --record-id` and `replay --record-id` on full fixture inputs and
  check that each writes only the selected ID.
- [x] Step 4 **[2]** — Add offline `compare-qwen --frozen DIR [--replays DIR]
  --out DIR`, producing `comparison.json`, `comparison.md` and `decision.json`.
  Test byte-stable output, cross-arm hash rejection, failure denominators,
  duplicate bodies across families, zero paired scores and a zero Gym voxel IoU
  that qualifies. Exercise a gain of exactly 0.05, a sum one unit of upstream
  precision below the boundary, five versus six digests, and a missing family.
  Test that confirmation dispatch rejects missing, failing and altered evidence.
- [x] Step 5 **[2]** **[conductor-run]** — Capture both 30-task arms on the same
  host. Check free space, the cached model/runtime and a synthetic PNG smoke.
  Time isolated grading of a known slow lobed knob at the intended worker count.
  Record CPU placement. Run `grade-qwen`, `replay` at four workers and a 60 s score
  deadline for each arm, then `compare-qwen`.
  Freeze predictions, telemetry, upstream grades, Gym tables, digests and gate
  evidence under `tests/fixtures/benchcad-vision2code/qwen-prompt/probe/`.
- [x] Step 6 **[2]** **[conductor-run]** — Read the frozen `decision.json`.
  If it passes, run the step 5 capture, grade and replay commands on the
  prepared 270-task confirmation manifest with the compact prompt, passing
  `--decision` to capture. Freeze it under `qwen-prompt/confirmation/`.
  Run `compare-qwen` and record which gate conditions were met and whether the
  confirmation ran. The report closes this step on either outcome.
  The 270-task confirmation was skipped. Compact gained 0 upstream IoU
  ten-thousandths (minimum 15,000), with zero qualifying candidate body
  digests (minimum six) and zero of three required families covered.
  [Generated probe report](../reports/benchcad-vision2code-qwen-prompt.md)
- [x] Step 7 **[2]** **[CI]** — Rebuild the frozen bundles and run offline Gym
  replays at four workers and a 60 s score deadline on both architectures.
  First time any near-deadline captured rows there at four workers with
  `tools/benchcad/timing.py` on a verified diagnostic bundle. Match the Gym and
  comparison digests and report bytes, including confirmation if run. Record
  job IDs, worker settings, timing, statuses and timeout rows in the fixture README.

## Acceptance

- Run the offline BenchCAD tests for the new commands and prior frozen bundles.
  Tests use generated telemetry and fixed grades to exercise both gate outcomes.
- Run `prepare-qwen`, `replay` and `compare-qwen` offline in CI. The report has
  60 probe rows, 10 per family per arm, and either 270 confirmation rows, 90 per
  family, or a recorded failed gate. Check the official IDs and hashes against
  the frozen inputs and require identical Gym digests, comparison digest,
  decision and report bytes on both architectures. Report all observed failures.

## Docs to update on completion

- `tools/benchcad/README.md` and the `qwen-prompt` fixture README — commands,
  runtime pins, capture and replay hashes, timing and CI evidence.
- `docs/reports/benchcad-vision2code-qwen-prompt.md` — generated comparison,
  gate outcome and confirmation results when present.
- `docs/ARCHITECTURE.md` §The re-scored table, `docs/ROADMAP.md` C3 and `AGENTS.md`
  Current state — capture protocol and measured outcome. Add new measured
  defects to `docs/BACKLOG.md` with their regression fixtures.

## Open questions

- Settled in step 5: Grade with four workers on four separate cores, using
  logical CPUs 28–31. The four-way upstream diagnostic scored 0.7694 per
  worker within 13.3 s. See the [run evidence](../../tests/fixtures/benchcad-vision2code/qwen-prompt/README.md#local-run-evidence).
- Settled in step 7: Both architectures timed all 60 rows before replay. None
  reached scoring, so four workers and the 60 s score deadline stayed in use.
  Both replays reproduced the frozen digests, comparison, decision and report.
  [CI evidence](../../tests/fixtures/benchcad-vision2code/qwen-prompt/README.md#ci-replay-evidence)
