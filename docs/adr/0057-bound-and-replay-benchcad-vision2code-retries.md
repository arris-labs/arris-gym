# ADR-0057. Bound and replay BenchCAD Vision2Code retries

- Status: accepted
- Date: 2026-12-16

## Context

The matched and expansion captures supply 300 frozen API predictions over
120 official IDs. On arris 0.14.0, 289 programs execute successfully.
Seven programs reach an arris refusal and four reach an unsupported call.
BenchCAD scores ten of those eleven failures. The comparison measures
how often a generation with Gym feedback repairs execution and how much
the replacement changes both graders' scores.
[Original capture and grading decisions](0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md) ·
[Pin replay](../reports/arris-0.14.0.md)

## Decision

Keep attempt 1 from the frozen matched and expansion arms. Verify its
provenance and hashes, and replay Gym execution before selecting official
IDs for retries. Only a non-ok Gym execution of an extracted program
enables another generation. Stop at successful program execution, attempt
4, a missing program, failed delivery or an interrupted reservation.
Upstream, target and scoring outcomes, IoU and reward have no role in
eligibility. Preserve separate attempt histories keyed by cohort, original
model, official ID and attempt. Retain every original and actual retry.
[Matched aggregation](0034-aggregate-matched-vision2code-grades-over-frozen-inputs.md) ·
[Expansion capture](0035-expand-the-matched-benchcad-vision2code-comparison.md)

Use the pinned prompt and PNG. Add the immediately preceding extracted
program and verbatim Gym execution status, message, refusal kind and
entities as quoted data. Keep targets, reference programs, grades,
earlier attempts and upstream diagnostics out of the call. Use a fresh
stateless call with the ADR-0033 controls, including Standard service, high
image detail, disabled tools and storage, and a 4,096-token output cap
that includes reasoning. Luna and Terra retain low reasoning effort.
The original Astra arm remains 6.2 low. New Astra calls use 6.3 medium,
so any Astra repair reflects a model and effort change as well as feedback.
Report that case separately. The Sol arm has no eligible original.
[Stateless calls](0033-capture-matched-vision2code-predictions-with-stateless-api-calls.md)

One synthetic probe per active retry model shares the approved USD 2
ceiling with the official retries. Validate the probes before official
dispatch. Bound each full input within 16,384 tokens, reserve at the
capture-date Standard 30-minute cache-write rate for the full input
allowance and reserve the full output cap. Refuse an unbounded input
without truncating it. Validate the full reservation schedule before the
first paid call and check the recorded schedule on resume. The Standard
rates checked on 2026-12-16 give a maximum reservation of USD 1.810432 for
3 probes and 33 retries. Check prices again at capture.
[Standard pricing](https://developers.openai.com/api/docs/pricing)

One process holds exclusive ownership of the capture directory from
journal recovery through dispatch. Sync each reservation to the journal
before transport. Send serially and persist each delivery outcome before
the next call. Only a fresh reservation permits a send. On resumption an
entry with no delivery outcome ends that official ID's retry trajectory.
Count all reservations at full cost, including uncertain deliveries and
probes. When observed usage exceeds either token
allowance, stop all paid dispatch. Check for overage after the reservation
write and again at transport entry. Recover that stop from recorded usage
on resume.

Run the pinned extractor and both graders with their existing isolation
and frozen targets. For each retry budget from zero to three, retain all
300 tasks and carry the latest outcome of stopped tasks forward. Apply
ADR-0034's all-task and paired denominators. Show the execution changes,
zero-filled upstream voxel IoU, Gym reward, paired and useful counts and
paired metrics by original arm and family. Show each eligible ID's
trajectory and any upstream losses. Preserve exact request bodies, raw
responses, usage, reservations, model IDs, controls and failures. Both
architectures reproduce the attempt history and comparison tables offline.

## Consequences

The comparison describes observed repair and the two graders' changes
on these frozen tasks. The design combines feedback with another
generation opportunity, so the measured change covers both.

## Alternatives considered

Retrying after a scoring failure or weak overlap would make the experiment
select outcomes against the graders. Parallel calls would let work already
queued for transport proceed before a previous response establishes usage.
