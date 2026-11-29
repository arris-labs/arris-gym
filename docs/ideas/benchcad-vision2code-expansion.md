# Idea: Matched BenchCAD Vision2Code expansion

- Status: Accepted (A)
- Raised: 2026-11-29
- Prompt (verbatim from the human): “expand the matched BenchCAD Vision2Code comparison”

## Problem

C3 needs to know how often both graders can score the same model-written
program and how far their normalized voxel IoUs differ when they do. The
30-task comparison yielded 39 paired scores and 31 useful pairs across six
configurations. Terra yielded 13 useful pairs, including one `venturi_tube`.
Astra yielded 11, all from the other two families, and had the highest
all-task upstream mean IoU of the six configurations. Terra and Astra both
had a useful pair on nine of the same official record IDs. Those counts
leave little evidence about `venturi_tube` and about whether the observed
score gaps recur on new IDs.
[Matched report](../reports/benchcad-vision2code-model-comparison.md) ·
[Frozen grades and Gym rows](../../tests/fixtures/benchcad-vision2code/matched/README.md)

## Constraints it runs into

- C3 reserves API spending for the human. The pilot has 90 remaining IDs
  per family with frozen STEP and PNG bytes. Here, *held-out tasks* are
  pilot IDs excluded from the 30-task matched comparison and unused by the
  API configurations being extended. The pilot already includes Qwen
  predictions for those IDs. Going outside the 300-program slice would
  bring in the roadmap's compound STEP decision and ADR-0011's one-solid
  target rule. The existing subset, public API and reward version 1 suffice
  for a comparison within the slice.
  [SEED §4 and §6](../../SEED.md) · [C3 roadmap](../ROADMAP.md#c3--re-scored-benchmarks) ·
  [Glossary](../../GLOSSARY.md#corpora-and-fidelity) ·
  [ADR-0011](../adr/0011-a-target-is-the-oracles-step-read-in-a-step-worker-and-committed.md)
- ADR-0032 fixes the pinned prompt and extractor, frozen inputs and
  process isolation. ADR-0033 fixes stateless one-shot API capture and
  records the model ID returned by the service. The API models are aliases,
  so a new capture can differ even with the same requested IDs and settings.
  ADR-0034 specifies the original 30-task selection, all-task and paired
  denominators, and cost telemetry. The current tooling binds preparation
  to those IDs, capture to four API arms, and comparison to six arms.
  A new selection and arm set need an ADR and work in `tools/benchcad/`,
  under the existing import boundaries.
  [ADR-0032](../adr/0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md) ·
  [ADR-0033](../adr/0033-capture-matched-vision2code-predictions-with-stateless-api-calls.md) ·
  [ADR-0034](../adr/0034-aggregate-matched-vision2code-grades-over-frozen-inputs.md) ·
  [Matched tools](../../tools/benchcad/README.md#matched-model-comparison)

## Options

### A — Compare Terra and Astra on 90 held-out tasks

Use the next 30 IDs per family in the existing SHA-256 order, with the same
inputs and one-shot settings for both models. Report the 90-task results
for each arm on their own. Count every failure and give paired-score and
useful-pair counts per family. Summarize the signed and absolute normalized
IoU gaps on all paired scores, including upstream scored zeros, alongside
original-coordinate IoU and reward. Sparse pairs in any family would still
leave that family's geometry comparison uncertain. Keep the frozen upstream
grades and verify the fresh Gym and comparison digests on x86-64 and aarch64.
About 5–7 plan steps. The original measured usage projects to about $2.17
for 180 generations. The ADR-0033 reservation formula at capture-date rates
gives $20.97 including one probe per model. A live budget decision would
use the rates and probe needs at capture time.
[Matched cost report](../reports/benchcad-vision2code-model-comparison.md#usage-and-cost) ·
[Replay evidence](../../tests/fixtures/benchcad-vision2code/matched/README.md#replay-verification)

### B — Diagnose the frozen programs first

Review the first `unsupported_api` reported on each frozen program and
measure how many upstream-scored rows could benefit from admitting common
API forms. Among Terra's 16 stops, seven name `cq.Solid` and six name
`box(..., centered=tuple)`. Among Astra's 18, thirteen name `translate`.
Later calls may still stop those programs. This costs 2–3 plan steps and
zero API spend. Any lift would need its own design and corpus replay under
ADR-0012. This option would explain where the current paired denominator
shrinks while leaving the held-out comparison unanswered.
[Frozen Gym rows](../../tests/fixtures/benchcad-vision2code/matched/README.md#grading-evidence) ·
[ADR-0012](../adr/0012-reach-is-decided-statically-from-the-subsets-declarations.md)

### C — Extend all six configurations to the remaining 270 tasks

This preserves the original model comparison across all three families
and gives each configuration 90 new tasks per family. It can reveal how
often the local controls and lower-yield API arms contribute useful pairs.
The four API arms alone require 1,080 calls and about $77 of reservation at
capture-date rates with one probe per arm. Qwen has frozen predictions and
grades for the full pilot. Bonsai needs new capture and grading unless a
matching extended capture is available. About 8–10 plan steps, with more
capture, grading and replay work than A.
[Matched fixture provenance](../../tests/fixtures/benchcad-vision2code/matched/README.md) ·
[ADR-0033 budget](../adr/0033-capture-matched-vision2code-predictions-with-stateless-api-calls.md#budget-and-consequences)

### D — Keep the 30-task result

Spend zero plan steps or API calls on expansion and move C3 toward
CAD-Recode validation. The existing evidence stays limited to ten IDs per
BenchCAD family, with one useful `venturi_tube` pair across Terra and Astra.
[C3 roadmap](../ROADMAP.md#c3--re-scored-benchmarks)

## Recommendation

Choose A. Terra produced the most useful pairs and Astra had the highest
all-task upstream mean IoU, so the same held-out IDs test two configurations
with different strengths. Keep the group of tasks within the existing three
families and judge the result by the paired counts and score gaps it yields.
Choose B if the priority is getting more existing programs through Gym or
if the API budget cannot be approved.

## Decision for the human

Round 1

❓ **Q1 — Expansion scope** — Use A, a matched comparison of Terra and Astra
on 90 held-out tasks? B diagnoses the frozen outputs first, C extends all
six configurations, and D keeps the current result.

➡️ **A.** Confirm whether useful pairs and score gaps recur with the current
graders on new IDs from the same three families.

Round 2

❓ **Q2 — API spend cap** — Approve a $22 USD cap for the 180 official
generations and the probes for Terra and Astra? You can specify a different
cap or park the paid capture.

➡️ **$22 USD.** At the verified Standard rates, reserving 4,096 input tokens
at the 30-minute cache-write rate and 4,096 output tokens per call gives
$2.3296 for Terra and $18.6368 for Astra. Each amount covers 90 official calls
and one probe. The $20.9664 total leaves $1.0336 under the proposed cap.
[Terra pricing](https://developers.openai.com/api/docs/models/gpt-6.1-terra#pricing) ·
[Astra pricing](https://developers.openai.com/api/docs/models/gpt-6.2-astra#pricing)

The plan records the selection and reporting contract in an ADR alongside
ADR-0034.

## Decision

- Q1 — “yes” (A). Compare Terra and Astra on the next 30 official record IDs
  per family in the original SHA-256 order, for 90 held-out tasks per model.
- Q2 — “I approve”. The API spend cap is $22 USD total for both models,
  covering 180 official generations and the probes.
