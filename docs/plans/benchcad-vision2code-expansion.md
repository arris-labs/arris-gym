# Plan for the BenchCAD Vision2Code expansion

- Started 2026-11-29
- Milestone C3, [re-scored benchmarks](../ROADMAP.md#c3--re-scored-benchmarks).
- Idea: `docs/ideas/benchcad-vision2code-expansion.md` (absorbed, option A).
- CI ref `plan/benchcad-vision2code-expansion`. Request authorization during
  `/work` for the ref, the x86-64 and aarch64 replay matrix, a targeted timing
  run on the same ref if needed, and reruns after a diagnosed failure.

## Goal

Run Terra and Astra on the same 90 held-out BenchCAD Vision2Code tasks, 30
per pilot family, under the approved $22 USD total API cap. Reproduce all 180
comparison rows from frozen evidence on x86-64 and aarch64. Report how often
both graders score the same program and how the score gaps compare with the
original 30-task run.

## Non-goals

Separate work includes the Qwen prompt experiment, feedback retries,
additional configurations, compound STEP targets, CAD-Recode, and changes to
the CadQuery-compatible subset or scoring.

## Design deltas

- Record the selection, capture budget and reporting contract in ADR-0035,
  building on ADR-0032 through ADR-0034. Select ranks 11–40 in each pilot
  family's ascending SHA-256 order over UTF-8 official record IDs, breaking
  ties by ID. Join in official record ID order. Verify disjointness from the
  committed 30-task manifest and bind each selected row to its pilot target,
  canonical PNG, reference program SHA-256, source and licence.
- In `tools/benchcad/`, add `--cohort expansion` to `prepare-matched`,
  `capture-matched`, `grade-matched` and `compare-matched`. The default is
  the original 30-task comparison. Reuse the pilot archive for target and
  render bytes and freeze expansion evidence in
  `tests/fixtures/benchcad-vision2code/expansion/`. Use the current `replay`
  interface for either arm. Scope covers the repository CLI and its fixtures.
  The tools use the public Python API and module boundaries documented in
  Architecture §The re-scored table. ADR-0011's one-solid target rule and
  reward version 1 apply.
- Reuse the ADR-0033 stateless request with the pinned default prompt,
  canonical PNG, Standard processing, high image detail, low reasoning
  effort and a 4,096-token output cap. Request `gpt-6.1-terra` and
  `gpt-6.2-astra` and archive requested and returned IDs. One synthetic PNG
  probe per arm and 90 official attempts per arm share the approved $22 cap.
  The approved estimate reserves 4,096 input tokens at the 30-minute
  cache-write rate and the full output cap, totaling $20.9664 at decision
  rates. Verify live rates before any paid call and give both commands the
  same dated rate snapshot through `--rate-snapshot`. The expansion
  `capture-matched` uses `--probes` to read the probe reservations and
  attempt records. Count existing reservations
  for this run, including probes and uncertain delivery, against the cap
  before dispatch. Recheck the full remaining reservation after the probes
  and check observed usage against the input estimate. Use one attempt per
  ID and retain typed failures, partial text and budget skips. Pause before
  dispatch if the remaining run cannot fit or the estimate fails.
  [Terra pricing](https://developers.openai.com/api/docs/models/gpt-6.1-terra#pricing) ·
  [Astra pricing](https://developers.openai.com/api/docs/models/gpt-6.2-astra#pricing)
- Both graders receive the pinned extractor's program and the same frozen
  STEP under ADR-0032. Retain upstream grades and both target hashes,
  program hashes, statuses and diagnostics. Begin with the matched replay
  settings of four workers and a 60 s Gym score deadline. Use the existing
  upstream isolation and job deadline.
- Report all 90 tasks per arm with ADR-0034 denominators for upstream IoU
  and Gym reward. Report paired scores and useful pairs overall and per
  family, with the original 30-task counts as context. For all paired
  scores, including upstream scored zeros, report the mean signed gap
  (Gym `voxel_iou_64` minus upstream voxel IoU) and mean absolute gap
  alongside original-coordinate IoU and reward. Gaps are unavailable at
  zero pairs. Retain usage coverage and estimate cost from the frozen rate
  snapshot where the model, tier and telemetry support it.

## Steps

**[1]** routine with mechanical tests. **[2]** careful numerical or semantic
work within a design. **[3]** unproven behavior or a design rule established
here. Each grade is its execution tier under `.agents/tiers.md`.

- [x] Step 1 **[2]** — Record ADR-0035 and its index entry. Add the expansion
  budget preflight and two-model selection to `probe_responses.py`. Test
  the approved rates, a higher-rate snapshot, probe charges and an
  interrupted attempt offline.
- [x] Step 2 **[2]** — Freeze the expansion manifest via `prepare-matched`
  and thread the cohort through capture. Test ranks, ordering, disjointness,
  hash rejection and the two arm IDs using the pilot archive and a recording
  transport. Check that the original selection and payloads reproduce.
- [x] Step 3 **[2]** **[conductor-run]** — Verify live rates, then use
  `probe_responses.py` for one probe per arm and `capture-matched --cohort
  expansion` on the selected bundle. Archive the rate snapshot, reservations,
  responses and predictions with hashes. Validate both 90-row archives and
  record probe outcomes before committing the frozen capture.
- [ ] Step 4 **[2]** **[conductor-run]** — Enable `grade-matched --cohort
  expansion`. Run it with four workers, the pinned upstream checkout and frozen
  captures, then replay both bundles with `replay --workers 4
  --score-timeout 60`. Freeze `upstream.jsonl` and `rescore.json.gz`
  for each arm. Check the joins, inspect surprising scores and reduce
  measured defects to regression fixtures.
- [ ] Step 5 **[2]** — Generate the expansion report with `compare-matched
  --cohort expansion`. Check signed and absolute gaps against hand-computed
  fixtures with positive, negative and zero values, and test an arm with
  zero pairs or partial telemetry. Verify the original report still
  regenerates byte for byte.
- [ ] Step 6 **[2]** **[CI]** — Add and run the two-arm replay matrix from the
  frozen expansion bundles and upstream grades. If a known row approaches the
  deadline, time it first on both runners with four workers. Archive run
  links, runner settings, timeout counts and both arms' Gym and comparison
  digests. Regenerate and compare the reports from each runner's artifacts.

## Acceptance

From the repository root use `uv run --locked --offline python
tools/benchcad/vision2code.py` with the following subcommands and fresh
output paths.

1. `prepare-matched --cohort expansion --include-api-arms --out BUNDLES`.
2. `replay --bundle BUNDLES/ARM --out REPLAYS/ARM --workers 4
   --score-timeout 60` for both model IDs on each architecture.
3. `compare-matched --cohort expansion --replays REPLAYS --out REPORT`.

Verify 180 joined rows, 90 per arm and 30 per family per arm, with the same
90 IDs in both arms. Verify their input hashes, each arm's Gym and
comparison digests, byte-identical comparison JSON and Markdown, and
explicit outcome totals, pair denominators, score gaps and usage coverage.
Compare against the frozen-only invocation by omitting `--replays`. Run
`uv run --locked pytest tests/test_benchcad_*.py` for the offline checks.

## Docs to update on completion

- ADR index and ADR-0035 for the selection, budget and reporting decisions.
- `tools/benchcad/README.md` and the expansion fixture README for capture,
  attribution, evidence paths and offline replay.
- Generate `docs/reports/benchcad-vision2code-expansion.md`. Link it from
  Architecture §The re-scored table, the C3 roadmap and AGENTS.md Current state.

## Open questions

- ⚠ OPEN: The agent verifies access, the returned model IDs and the
  reservation at live rates in step 3. If more than $22 or a different model
  is needed, the human decides whether to change the approved run.
