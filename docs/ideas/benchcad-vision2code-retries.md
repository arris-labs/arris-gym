# Idea: benchcad-vision2code-retries

- Status: Open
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
| Matched Terra, Sol and Astra | 90 | 90 | 0 | 0 | 90 |
| Expansion Terra | 90 | 87 | 3 | 0 | 86 |
| Expansion Astra | 90 | 89 | 1 | 0 | 89 |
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

**Proposed glossary entry — Vision2Code retry.** One additional model
generation for the same official ID and model after a failed Gym program
execution, given the preceding program and its execution diagnostic.
The one-shot prediction is attempt 1. Replaying a grade or resending an
HTTP request does not count as a model repair.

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

Use fresh stateless requests with ADR-0033 controls, the original prompt
and PNG, and only the immediately preceding extracted program and Gym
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

**Later.** For the selected protocol, confirm the dated rates, input
allowance including diagnostics, probe count and combined USD ceiling
before any paid call. Reserve every dispatch including uncertain delivery
under ADR-0035. The previous approvals cover only the original captures.

## Decision
