# ADR-0035: Expand the matched BenchCAD Vision2Code comparison

- Status: accepted
- Date: 2026-11-29

## Context

The first matched comparison has 30 tasks, with ten from each pilot
family. Terra has 14 paired scores and Astra has 12. A larger
disjoint selection lets the comparison measure how often each grader
produces a score and how the paired scores differ.
[First matched comparison](../reports/benchcad-vision2code-model-comparison.md) ·
[ADR-0032](0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md) ·
[ADR-0033](0033-capture-matched-vision2code-predictions-with-stateless-api-calls.md) ·
[ADR-0034](0034-aggregate-matched-vision2code-grades-over-frozen-inputs.md)

## Decision

Take ranks 11 through 40 in each pilot family, ordering UTF-8 official
record IDs by ascending SHA-256 and breaking ties by ID. Check
disjointness against the committed 30-task manifest. Join the 90 selected
tasks in official ID order, binding the pilot STEP and canonical PNG
hashes, reference program SHA-256, source and licence.

Use `gpt-6.1-terra` and `gpt-6.2-astra` with ADR-0033's stateless
request and pinned default prompt. Hold the canonical PNG, Standard tier,
high image detail, low reasoning effort and 4,096-token output cap fixed.
Record requested and returned model IDs, partial text and typed failures.
Each ID has at most one attempt per model. Both graders receive the pinned
extractor's program and the same frozen one-solid STEP under ADR-0011 and
ADR-0032. Retain both program and target hash checks and the graders'
outcomes and diagnostics. Use reward version 1 and start the Gym replay
at four workers with a 60 s score deadline.

One synthetic PNG probe and 90 official attempts per model share a
$22 USD cap. At the decision's Standard rates, 4,096 input tokens priced
at the 30-minute cache-write rate and the full output cap reserve $0.025600
for a Terra call and $0.204800 for an Astra call. The probes reserve
$0.230400 and the official attempts $20.736000, for a total of $20.966400.
Verify current rates before calling and archive the same dated rate
snapshot for probe and capture reservations. Record reservations before
dispatch and count each one, including probes and uncertain delivery.
Check the full remaining reservation and observed probe usage before
official capture. Pause if the remaining run cannot fit or observed
input usage exceeds the estimate.
[Terra pricing](https://developers.openai.com/api/docs/models/gpt-6.1-terra#pricing) ·
[Astra pricing](https://developers.openai.com/api/docs/models/gpt-6.2-astra#pricing)

Use ADR-0034's all-task and paired denominators across all 90 tasks per
model. Show paired scores and useful pairs overall and by family
alongside the 30-task comparison counts. Over paired scores, include
upstream scored zeros and report the mean signed gap (Gym
`voxel_iou_64` minus upstream voxel IoU) and the mean absolute gap.
Report original-coordinate IoU and Gym reward with the normalized
metrics. Paired gaps are unavailable at zero pairs. Report usage
coverage and estimate costs where the returned model, tier and
telemetry agree with the rate snapshot.

## Alternatives considered

The 30-task comparison also supports adding more model configurations
or adding retries. Additional tasks for the two selected models increase
the number of observations under the same one-shot conditions and allow
a disjoint comparison with the first run.
