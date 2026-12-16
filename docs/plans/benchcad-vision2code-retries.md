# Plan: benchcad-vision2code-retries

- Started: 2026-12-16
- Milestone: [C3 re-scored benchmarks](../ROADMAP.md#c3--re-scored-benchmarks)
- Idea: docs/ideas/benchcad-vision2code-retries.md (absorbed).
  [Accepted decisions and amendments at 2f8fe11c](https://github.com/arris-labs/arris-gym/blob/2f8fe11c/docs/ideas/benchcad-vision2code-retries.md#decision)
- **[CI]** Run on `plan/benchcad-vision2code-retries`. At /work request
  branch and push authorization together for the offline two-architecture
  replay, same-ref diagnostics, fixes and verification reruns. No other ref.

## Goal

Measure how often up to three Vision2Code retries repair a failed Gym
program and how both graders' scores change. Preserve all 300 one-shot API
records, show every attempt and reproduce the tables offline on both runners.

## Non-goals

No new one-shot generation, control arm, training, subset lift, Qwen or
Bonsai runs, changes to original captures, or causal claims about feedback.
Astra changes both model and effort. Report its repair separately.

## Baseline

At `2f8fe11c`, let `F=tests/fixtures/benchcad-vision2code` and
`R=$F/retries`. [Pin replay](../reports/arris-0.14.0.md#cross-architecture-verification)
at `b3d5724b` used locked arris 0.14.0 on Linux x86-64 and aarch64,
four workers, 5 s program and target deadlines and 60 s scoring.
Inspect the six arms with
`jq 'with_entries(select(.key|contains("gpt-")))' "$F/arris-0.14.0/replay.json"`
using `statuses.after`, `after` and `unpaired_upstream_rows`.

| Cohort and one-shot model | Rows | Gym ok | Refusal | Unsupported | Paired | Useful |
|---|---:|---:|---:|---:|---:|---:|
| Matched Luna | 30 | 23 | 3 | 4 | 23 | 11 |
| Matched Terra, Sol and Astra 6.2 | 90 | 90 | 0 | 0 | 90 | 87 |
| Expansion Terra | 90 | 87 | 3 | 0 | 86 | 80 |
| Expansion Astra 6.2 | 90 | 89 | 1 | 0 | 89 | 88 |
| Total | 300 | 289 | 7 | 4 | 288 | 266 |

120 distinct IDs. Upstream scores ten of the eleven failures. Step 2 must
reproduce these counts and verify program stages before any paid dispatch.

## Design deltas

- ADR-0057 extends ADR-0032–0035. In ARCHITECTURE §The re-scored table,
  add a separate attempt history in `tools/benchcad/` keyed by cohort,
  original model, official ID and attempt. Use the existing glossary entry
  *Vision2Code retry*. No library API, worker protocol or reward v1 change.
- Attempt 1 is frozen. Only a non-ok Gym execution of an extracted program
  enables another generation. Stop at program success, attempt 4, missing
  program, failed delivery or interrupted reservation. Never retry for an
  upstream, target or scoring failure, zero IoU or a better reward.
- Keep ADR-0033 stateless controls and original prompt and PNG. Quote only
  the preceding extracted program and verbatim ExecResult status, message,
  refusal kind and entities as data. Exclude target, reference, scores,
  other history and upstream diagnostics. No tools or automatic resend.
- Human-approved ceiling **$2 combined**. One synthetic probe per active
  retry model. Standard rates checked 2026-12-16, USD per million tokens
  at 30-minute cache-write/output rates. Reserve 16,384 input tokens and
  cap output at 4,096 including reasoning. Longest original program in
  these arms was 1,881 UTF-8 bytes (`jq -r '.program|utf8bytelength'`
  on their `predictions.jsonl`, take maximum). Recheck each new payload.

| Probe and retry model | Effort | Rates | Max retries | USD incl. probe |
|---|---|---|---:|---:|
| gpt-6-luna | low | 0.125 / 0.50 | 21 | 0.090112 |
| gpt-6.1-terra | low | 1.25 / 5 | 9 | 0.409600 |
| gpt-6.3-astra | medium | 10 / 40 | 3 | 1.310720 |

Total $1.810432. No Sol dispatch. Retain Astra 6.2 low as the original.
Recheck [rates](https://developers.openai.com/api/docs/pricing) at capture.
Stop before dispatch if full remaining reservations cannot fit, input size
cannot be bounded or observed usage exceeds the allowance. Never truncate.

## Steps

Grade sets the tier. **[1]** routine, **[2]** careful within a settled
design, **[3]** unproven algorithm, isolation or semantic guarantee.
Below, `V` stands for `uv run --locked python tools/benchcad/vision2code.py`.
Use `W=.scratch/vision2code-retries` for durable local evidence.

- [x] Step 1 **[3]** — Record ADR-0057 and prove serial paid dispatch with
  exclusive ownership and durable pre-send reservations. Recording transport
  tests inject overage during the next reservation write and while reserved
  but queued. Assert neither reaches transport. Race two owners, interrupt
  and resume without double spend. Count uncertain deliveries and probes.
- [x] Step 2 **[2]** **[conductor-run]** — `V prepare-retries --out "$W/base"`
  freshly replays matched and expansion API records from F. Verify pinned
  hashes, source, licence, counts above, exact eligible IDs and full diagnostics from workers.
  Freeze eligibility in R. Test stale input, wrong stage and upstream-only failure.
- [x] Step 3 **[2]** — Build stateless requests and validate dated rates,
  probes, payload bounds and telemetry. Assert exact bodies per model,
  $1.810432 reservation, wrong effort rejection and no Sol call. Hypothesis
  round-trips arbitrary program and diagnostic text without context leakage.
- [x] Step 4 **[3]** — Wire `capture-retries` to isolated extraction and
  fresh Gym workers (ADR-0001/0032). Exercise the outer command with fake
  transport, hostile output and interruption with live descendants. Verify
  cleanup, no resend, all stop paths, partial text and the three-retry cap.
  Repeat both step 1 overage injections through the wired command.
- [x] Step 5 **[2]** — Add isolated upstream grading and offline
  `replay-retries`. Hypothesis checks attempt order and program identity.
  Hand-computed fixtures cover lost upstream overlap, scored zero, missing
  output, scoring failure, carried rows and tampered history.
- [x] Step 6 **[2]** **[conductor-run]** — After green gates for steps 1–5,
  archive verified rates in `$W/rates.json` and run
  `V capture-retries --upstream CHECKOUT --base "$W/base" --rates "$W/rates.json" --out "$W/live"`
  once. Validate probes before official calls. Freeze
  exact request bodies without credentials, raw responses, usage, reservations, hashes,
  requested and returned model IDs, controls and failures in R. Reconcile spend and all attempts.
- [x] Step 7 **[2]** **[conductor-run]** — `V grade-retries --upstream CHECKOUT --capture "$R" --out "$W/grades"`
  on Linux x86-64 with the locked oracle. Freeze `upstream.jsonl` and
  `grades.json` in R.
  Run acceptance locally and commit canonical tables and digest expectations.
- [ ] Step 8 **[2]** **[CI]** **[conductor-run]** — Add a branch-only offline
  replay workflow on Ubuntu 24.04 x86-64 and aarch64. Upload tables, digests,
  revision, settings and timings. Verify downloaded artifacts against step 7.
- [ ] Step 9 **[1]** — Write the report in docs with verified run links,
  per-ID trajectories, losses and costs. Check every table against artifacts.

## Acceptance

Run `uv run --locked --offline pytest tests/test_benchcad_retries*.py`
and `V replay-retries --capture "$R" --out "$W/replay"` offline with the
baseline settings. Re-execute every program against its frozen target,
verify the pinned extractor output and upstream grade hashes, and compare
`attempts.jsonl`, `comparison.json` and `comparison.md` byte for byte
across local and both runners. Exclude timings from digests. Record timeouts.

Require 300 originals plus 0–33 actual retries, at most three probes and
no duplicate dispatch. For budgets 0–3 retain 300 rows each, carrying the
latest stopped outcome forward. By arm and family show all-task statuses,
zero-filled upstream voxel IoU, Gym mean reward, paired and useful counts,
paired metrics and changes from budget zero (ADR-0034). Count missing
predictions via the empty program convention. No minimum gain required.

## Docs to update on completion

- ARCHITECTURE §The re-scored table, tools/benchcad/README.md and R/README.md
  with commands, pins, CC-BY-4.0 attribution and replay guarantees.
- docs/reports/benchcad-vision2code-retries.md, ROADMAP C3 and AGENTS.md
  current state with measured outcomes and the Astra limitation.

## Open questions

None. The approved ceiling includes uncertain deliveries. Any increase
requires a new human decision before further spending.

## Capture handoff

The normal checkout on `main` is prepared through `60d5245c`. All five
step gates passed, and the offline retry test suite passed. The scratch
baseline in `.scratch/vision2code-retries/base` verifies 300 originals and
11 eligible IDs. Two local replays of a synthetic capture produced
byte-identical tables with 311 attempt rows, 300 selected tasks per budget,
one frozen upstream scoring timeout and zero Gym timeouts.

The approved ceiling is $2. The rate snapshot at
`.scratch/vision2code-retries/rates.json` was verified on 2026-12-16 and
reserves $1.810432 for the full schedule. Step 6 completed through Mihomo
on 2026-12-16 with three validated probes and 17 retries across 11 IDs.
The journal reserved $0.913408 and complete usage telemetry priced those
20 calls at $0.037058900.

## Resume at step 8

The normal checkout on `main` is prepared through `1e6e9f8a`. Step 7
passed its full gate and froze the local replay of 317 attempts and
300 tasks per budget in `R/replay`.
The workflow draft is
`.scratch/vision2code-retries/step8/vision2code-retries-replay.yml`.
Actionlint, Bash syntax, tracked input paths, and its metadata and
comparison scripts passed locally. This step awaits authorization to
create and push `plan/benchcad-vision2code-retries`, push same-ref fixes
and run diagnostics and verification reruns. Continue through retirement
after CI verifies the canonical artifacts on both architectures.
