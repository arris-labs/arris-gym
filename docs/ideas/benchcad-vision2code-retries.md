# Idea: benchcad-vision2code-retries

- Status: Accepted (A)
- Raised: 2026-12-16
- Prompt (verbatim from the human): "$idea benchcad-vision2code-retries"

## Problem

Can a model repair a program after seeing Gym's error, and does the
replacement still resemble the target? The [C3 roadmap](../ROADMAP.md#c3--re-scored-benchmarks)
and SEED.md §6 call for up to three retries. The original expansion
report predates several changes to the subset. The
[arris 0.14.0 replay](../../tests/fixtures/benchcad-vision2code/arris-0.14.0/replay.json)
gives a much smaller opportunity for repair.

| Frozen API arm | Records | Gym ok | arris_refusal | unsupported_api | Paired scores |
|---|---:|---:|---:|---:|---:|
| Matched Luna | 30 | 23 | 3 | 4 | 23 |
| Matched Terra, Sol and Astra 6.2 | 90 | 90 | 0 | 0 | 90 |
| Expansion Terra | 90 | 87 | 3 | 0 | 86 |
| Expansion Astra 6.2 | 90 | 89 | 1 | 0 | 89 |
| Total | 300 | 289 | 7 | 4 | 288 |

These are model-task records over 120 distinct IDs. Upstream already
scores ten of the eleven Gym failures. A repair can lose upstream overlap
even as Gym starts scoring. Conversely, Terra's one upstream-only failure
has no Gym execution error to send back.

## Constraints it runs into

- Preserve the one-shot captures and their original budgets under ADR-0033
  and ADR-0035. The single-attempt paths in `tools/benchcad/_capture.py`
  cannot identify successive repairs. A new ADR should define a separate
  experiment linked to the frozen inputs by ID, model and hashes.
- Keep the ADR-0032 extractor, isolation and frozen targets. Only workers
  execute programs (ADR-0001). Keep orchestration in `tools/benchcad/`
  under [Architecture](../ARCHITECTURE.md#the-re-scored-table).
  No training, subset expansion, public API change or change to reward
  version 1 (ADR-0021).
- Preserve the verbatim `ExecResult` diagnostics from
  `src/arris_gym/sandbox/outcome.py` under [Gym rules](../../.agents/rules/gym.md).
  Verify eligibility from program outcomes before capture. Score statuses
  alone cannot establish the failure stage.

See [Vision2Code retry](../../GLOSSARY.md#benchcad-vision2code).

## Options

### A — All frozen API arms

Keep all 300 records. At most 33 additional official requests across eleven
failures, including both kernel refusals and unsupported calls. The matched
and expansion cohorts remain separate. Seven opportunities belong to Luna,
so a pooled repair rate would say little about Terra or Astra. About 7–9
plan steps including offline replay and cross-architecture verification.

### B — Terra and Astra only

Keep 240 records and at most 12 additional requests. Both models cover
the same 120 IDs, but only four refusals qualify and no unsupported call
does. About 6–8 steps since the capture and grading rules are unchanged.

### C — Add a control without diagnostics to A

From each eligible original, also ask for revisions with the same program,
render and opportunity limit but omit the diagnostic. Apply the same stop
rule independently. Up to 66 additional requests. This better separates
the value of the diagnostic from another chance to generate, though eleven
starts still limit inference. About 9–10 steps.

### D — Do nothing

Zero steps and no spending. The one-shot results stand and C3's retry
question remains open.

## Recommendation

Choose A for descriptive evidence. Choose C if the question is how much
the diagnostic itself helps. A cannot distinguish feedback from extra
attempts or changes behind a provider alias.

Keep the frozen `gpt-6.2-astra` one-shot predictions. Use
[`gpt-6.3-astra`](https://developers.openai.com/api/docs/models/gpt-6.3-astra)
with `reasoning.effort="medium"` for the Astra probe and every Astra
retry. This overrides ADR-0033's low effort for new Astra calls only.
Report the single eligible expansion record as a cross-model repair.
The model, reasoning effort and feedback all change together, so the
result cannot isolate their effects. Luna and Terra retain their original
models and low effort.

Keep the remaining ADR-0033 controls, including the 4,096-token output
cap covering reasoning and answer tokens. Use fresh stateless requests
with the original prompt and PNG, and only the immediately preceding
extracted program and Gym
status, message, refusal kind and entities where present. Treat these as
quoted data. Exclude target geometry, reference code, grades and reward.
Stop at the first program `ok` or after three retries. A low IoU, upstream
failure or scoring failure never triggers a retry. End and record a missing
program, failed delivery or interrupted reservation without automatic resend.

At budgets of zero through three retries, use the latest outcome, carrying
stopped rows forward. Keep each actual attempt and its failures separately.
Report changes from attempt 1 by model and cohort over all IDs, including
Gym execution, mean reward, zero-filled upstream voxel IoU, paired scores
and useful pairs (ADR-0034). Show each eligible ID's trajectory and any
upstream losses. Freeze requests, returned model IDs, usage, predictions
and grades so both architectures can reproduce the tables offline.

## Decision for the human

### Round 1

❓ **Q1 — Comparison.** Use A (all API arms), B (Terra and Astra),
C (all plus a control) or D (defer)?

➡️ A covers both observed failure types at modest additional volume.

❓ **Q2 — Stopping rule.** For any run, use A (first Gym program success)
or B (continue until both graders score, disclosing upstream failure too)?

➡️ A keeps feedback tied to Gym execution and avoids selecting by grades.

❓ **Q3 — Vocabulary.** Adopt A (the proposed Vision2Code retry entry)
or B (keep the definition local to the experiment)?

➡️ A distinguishes a model repair from a transport retry across reports.

### Round 2

The [Standard short-context rates](https://developers.openai.com/api/docs/pricing)
checked 2026-12-16 give these reservations in USD. Use the 30-minute
cache-write rate for all input as in ADR-0035. Reserve 16,384 input tokens
and cap output at 4,096 per call. The longest extracted program among the
three affected arms is 1,881 UTF-8 bytes. The larger input estimate leaves
room for the original image, prompt, a longer replacement and diagnostics.

| Model | Input write / million | Output / million | Probes | Max retries | Reserve |
|---|---:|---:|---:|---:|---:|
| Luna | 0.125 | 0.50 | 1 | 21 | 0.090112 |
| Terra | 1.25 | 5 | 1 | 9 | 0.409600 |
| Astra 6.3 | 10 | 40 | 1 | 3 | 1.310720 |
| Total | | | 3 | 33 | 1.810432 |

Sol has no eligible failures. Keep all 30 rows without a new call.
Recheck rates at capture, verify input size before dispatch and reserve
every call including uncertain delivery. Pause if the allowance or total
would be exceeded. Preserve diagnostics in full.

❓ **Q4 — Spend.** Approve A (a combined $2 USD ceiling for these probes
and retries during future capture) or B (defer paid capture)?

➡️ A covers the full reservation even if all eleven programs need three retries.

## Decision

Round 1 — “yes” on 2026-12-16.

- Q1 A. Include all four frozen API models without a control arm.
- Q2 A. Stop at the first successful Gym program execution.
- Q3 A. Add Vision2Code retry to the glossary.

Round 2 — “yes” on 2026-12-16.

- Q4 A. Approved a combined $2 USD ceiling for future capture, covering
  three probes and up to 33 retries. Count uncertain deliveries against
  the same ceiling.

Model amendment on 2026-12-16 — “I mean 6.3, not 6.33”.

- Use `gpt-6.3-astra` for new Astra calls. The frozen baseline stays on
  `gpt-6.2-astra`. The reservation and combined $2 ceiling are unchanged.

Effort amendment on 2026-12-16 — “with medium effort”.

- Use medium reasoning effort for the Astra 6.3 probe and all Astra
  retries. The output cap and combined $2 ceiling stay unchanged.
