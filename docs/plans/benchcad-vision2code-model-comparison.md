# Plan for the BenchCAD Vision2Code model comparison

- Started 2026-11-29
- Milestone C3, [Re-scored benchmarks](../ROADMAP.md#c3--re-scored-benchmarks)
- Basis is the model-comparison handoff and the [frozen pilot](../reports/benchcad-vision2code-baseline.md).

## Goal

Compare GPT-6 Luna, GPT-6.1 Terra, GPT-6.2 Sol and GPT-6.2 Astra with the
frozen Qwen3-VL-4B-Instruct and Bonsai 2.5 27B captures on the same 30
BenchCAD tasks. Report which configurations produce paired geometry scores
in each family, how well they reconstruct shape, and the measured inference
usage and cost per pair where available.

## Non-goals

The [accepted Qwen prompt experiment](../ideas/benchcad-vision2code-one-shot.md)
is separate. Expansion beyond 30 tasks, feedback retries, and changes to the
CadQuery-compatible subset or reward are outside this plan.

## Design deltas

- Select the ten smallest SHA-256 digests of UTF-8 official record IDs per
  family from the committed pilot manifest. Freeze the selected manifest in
  official record ID order with ties broken by ID. Verify targets, renders,
  licence and provenance against the pilot bundle. Recover both local arms
  from `.scratch/benchcad-bonsai.jENTaG/`, including model metadata,
  predictions and upstream grades. Verify them against the selected manifest
  and these comparison digests.

  | Arm | Comparison digest |
  |---|---|
  | Qwen | `87ab1629714bbc3f7c8fbe2496103b9b7b406c3a04d972db291d78756cb7e4fe` |
  | Bonsai | `c46ef574ff4f60f0f88f0986d1924de6a673e278ca0d812077dace5fe23c5afa` |

- Use the model IDs `gpt-6-luna`, `gpt-6.1-terra`, `gpt-6.2-sol` and
  `gpt-6.2-astra` via direct Responses API calls. Each call supplies the
  pinned default system and user text and one inline PNG with common
  `high` image detail. Supply no tools and set `tool_choice="none"` and
  `store=false`. Omit conversation and previous response IDs. The capture
  process reads the prompt and render only for the model input. The local
  Codex CLI exposes images and JSONL but its agent path would need proof
  that it can suppress tool definitions and agent context.
  [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create)
  · [Model catalog](https://developers.openai.com/api/docs/models)
  · [Codex non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode)
- Propose common `low` reasoning effort and `max_output_tokens=4096`,
  including reasoning tokens, to leave room for the final program. Confirm
  account access, model resolution, image input, budget behavior and
  telemetry in step 1. Pin dated model IDs where offered and record the
  requested and returned IDs. Compare these as model configurations and
  record provider decoding defaults and the local greedy 2,048-token caps.
  Bonsai ran with thinking disabled. Include any alias and quantization
  details from the frozen capture. Exclude the interactive Codex smoke.
- Keep capture and aggregation in `tools/benchcad/`. Preserve response
  text verbatim for the pinned extractor and archive the response payload
  and safe request metadata. Record usage breakdown, completion status and
  incomplete reason where exposed, with nulls for unavailable fields.
  Freeze one outcome per ID per configuration before grading, including
  HTTP, transport, refusal, truncation and extraction failures. Preserve
  partial text and grade any extracted program under the existing contract.
  Disable automatic generation retries and record uncertain delivery.
- Extend [The re-scored table](../ARCHITECTURE.md#the-re-scored-table) with
  the matched protocol. Record the isolation and aggregation decisions in
  an ADR alongside ADR-0032. Reuse the pinned extractor, isolated upstream
  helper and Gym workers. Each grade binds to the same extracted program
  hash and frozen target hash. Public API and module boundaries stay as
  specified in the architecture.
- Add `vision2code.py compare-matched --out DIR` to regenerate the 180-row
  report from frozen grades, Gym tables and capture telemetry offline.
  `--replays DIR` checks fresh replay outputs against those inputs.

## Steps

**[1]** routine with mechanical checks. **[2]** careful numerical or
semantic work. **[3]** unproven behavior requiring verification.

- [x] Step 1 **[3]** — Verify outbound payloads against a recording local
  endpoint before sending live traffic. Test decoded PNG and prompt
  equality, absence of tools and carryover across consecutive calls, and
  preservation of usage and incomplete responses. Price 120 calls using
  the common cap, input estimates and current rates. With a human-approved
  budget, run one synthetic PNG check per model and record observed access,
  returned model, accepted controls and available telemetry. Set the
  approved spend limit including probes before official capture. Record
  the protocol in an ADR.
- [x] Step 2 **[2]** — Freeze and validate the matched manifest and local
  arms. Reproduce both local comparison digests and test rejection of
  changed IDs, program, render or target hashes.
- [x] Step 3 **[2]** **[conductor-run]** — Capture the four fresh arms
  against the selected manifest. Stop accepting new calls at the budget
  limit and account for any unattempted IDs. Freeze the captures and their
  hashes before grading. Exercise failure paths with offline responses.
- [x] Step 4 **[2]** **[conductor-run]** — Grade the captured programs with
  the pinned upstream helper and replay all six bundles with
  `vision2code.py replay --workers 4 --score-timeout 60`. Verify that
  completed grades bind to the exact frozen inputs. Preserve typed statuses
  and score rows. Inspect surprising scores and shrink execution regressions.
- [x] Step 5 **[2]** **[conductor-run]** — Generate the comparison report and
  verify offline replay digests on x86-64 and aarch64 with frozen upstream
  grades. Compare all-task upstream voxel IoU with zero for failures,
  paired counts by family, and upstream and Gym normalized `voxel_iou_64`
  on the paired rows. Preserve original-coordinate IoU and reward. Report
  input, output and reasoning tokens and known costs per pair with positive
  denominators and complete telemetry. Show telemetry coverage and identify
  the lowest-cost configuration that supplies useful pairs, if supported.

## Acceptance

An offline command regenerates a comparison of 180 rows, 30 per arm and 10
per family per arm, with matching IDs and hashes. Assert the local controls
have 0 and 10 upstream scores respectively and zero pairs each. Test
aggregation with missing predictions, partial outputs, zero pairs and
unavailable usage. Report both graders' outcome counts and explicit
denominators, paired score rows, and per-arm replay digests. Freeze inputs
and evidence with attribution and document how to replay without inference.

## Docs to update on completion

- `tools/benchcad/README.md` for capture and replay commands.
- `docs/reports/benchcad-vision2code-model-comparison.md` for the comparison.
- Architecture, C3 roadmap and AGENTS.md current state for the recorded milestone.

## Open questions

- Settled: Use the configured Mihomo proxy for OpenAI API calls. All four
  probes completed through the proxy with the requested model IDs and
  controls. The approved $10 limit includes both probe batches and the
  official capture. See [ADR-0033](../adr/0033-capture-matched-vision2code-predictions-with-stateless-api-calls.md).
- ⚠ OPEN: The human decides after the report whether to expand beyond 30 IDs.
