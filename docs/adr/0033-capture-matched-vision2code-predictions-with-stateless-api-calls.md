# ADR-0033: Capture matched Vision2Code predictions with stateless API calls

- Status: accepted
- Date: 2026-11-29

## Context

The Vision2Code model comparison holds the official record IDs, default
BenchCAD prompt, canonical PNG and both graders' inputs fixed across model
configurations. ADR-0032 defines the prompt, extractor and isolation used
for the frozen pilot. The comparison adds four API models and needs to
measure their usage even when a prediction yields no geometry.

## Decision

Send a synchronous Responses API call to `api.openai.com` for each
official record ID and API model. The `input` array contains the pinned
system text and a user message with the unchanged PNG data URL and pinned
user text. Send `tool_choice="none"` and `store=false`. Omit the tool list,
conversation IDs, previous response IDs and any carried context. Use
`service_tier="default"` for Standard processing, `detail="high"`,
`reasoning.effort="low"` and `max_output_tokens=4096`. The output limit
includes reasoning tokens. Use the provider's decoding defaults and record
echoed controls where exposed. The four model pages list the aliases below
without dated snapshots. Record both the requested and returned model IDs.

[Create a response](https://developers.openai.com/api/reference/resources/responses/methods/create) ·
[Luna](https://developers.openai.com/api/docs/models/gpt-6-luna) ·
[Terra](https://developers.openai.com/api/docs/models/gpt-6.1-terra) ·
[Sol](https://developers.openai.com/api/docs/models/gpt-6.2-sol) ·
[Astra](https://developers.openai.com/api/docs/models/gpt-6.2-astra)

Keep one record per attempt with the outbound body and render hashes, the call
controls, the provider's x-request-id header, HTTP status and exact response body. Use
base64 for the archived body so a non-UTF-8 HTTP error remains recoverable.
The captured prediction gets assistant output text in API order, including
partial text on an incomplete response. Keep refusal content, generation
status, incomplete reason and usage in the attempt record. Unavailable
telemetry stays null. The inference process receives the system text,
user text and PNG. Both graders consume the pinned extractor's program
and the frozen STEP after generation is complete.

The transport sends each call once. Connection failures, HTTP 408
and HTTP 5xx record uncertain delivery. The recorder test compares both
consecutive outbound bodies against the archived pilot inputs and controls
and checks preservation of incomplete output, usage and HTTP errors.
When `HTTPS_PROXY` is set, the client opens an HTTP CONNECT tunnel to
`api.openai.com:443` through that proxy and verifies OpenAI's TLS
certificate over the tunnel. A proxy failure produces a transport error.

## Budget and consequences

The frozen PNGs are 524 × 524 and the system and user texts are 676 and
93 UTF-8 bytes. For scale, the vision guide's GPT-6 Astra formula would
give 347 image tokens at this size. The guide does not give that formula
for the four selected models. Estimate 4,096 total input tokens per call
to allow for model-specific preprocessing, prompt text and framing. Use
the entire 4,096-token output cap in the budget. The four synthetic PNG
probes use the same reservation.
[Vision cost guide](https://developers.openai.com/api/docs/guides/images-vision#calculating-costs)

Published short-context Standard rates on 2026-11-29, in USD per million
tokens, and estimated spend in USD.

| Requested model | Input | Cached input | 30m cache write | Output | 30 calls at uncached rates | 31 calls with all input reserved at write rate |
|---|---:|---:|---:|---:|---:|---:|
| `gpt-6-luna` | 0.10 | 0.01 | 0.125 | 0.50 | 0.073728 | 0.079360 |
| `gpt-6.1-terra` | 1.00 | 0.05 | 1.25 | 5.00 | 0.737280 | 0.793600 |
| `gpt-6.2-sol` | 2.00 | 0.10 | 2.50 | 10.00 | 1.474560 | 1.587200 |
| `gpt-6.2-astra` | 8.00 | 0.40 | 10.00 | 40.00 | 5.898240 | 6.348800 |
| **Total** | | | | | **8.183808** | **8.808960** |

The four probes reserve $0.284160. The 120 official calls and four probes
cost an estimated $8.456602 at the uncached rates given these assumptions.
The reservation uses the higher default cache-write rates. The approved
spend limit for both together is $10.
[Pricing](https://developers.openai.com/api/docs/pricing) ·
[Default cache lifetime and rates](https://developers.openai.com/api/docs/guides/prompt-caching#cache-lifetime)

The initial four synthetic PNG probes all returned HTTP 403 with
`unsupported_country_region_territory`. No model ID or usage was returned.
The response records are in the local
`.scratch/benchcad-responses-probes/` directory.

The probes through Mihomo used `HTTPS_PROXY=http://127.0.0.1:7890`.
All four returned HTTP 200, completed, and identified the synthetic PNG as
red. The returned model IDs matched the requested aliases. Each response
echoed Standard processing, low reasoning effort, a 4,096-token output
cap, no tools and `store=false`. None was incomplete. The reserve for the
original unsuccessful probes and the successful probes together is
$0.568320, making the combined reservation with the 120 official calls
$9.093120.

| Model | Input | Cached | Cache write | Output | Reasoning | Total |
|---|---:|---:|---:|---:|---:|---:|
| `gpt-6-luna` | 31 | 0 | 0 | 25 | 18 | 56 |
| `gpt-6.1-terra` | 31 | 0 | 0 | 16 | 9 | 47 |
| `gpt-6.2-sol` | 31 | 0 | 0 | 5 | 0 | 36 |
| `gpt-6.2-astra` | 31 | 0 | 0 | 5 | 0 | 36 |

The successful probe response records are in the local
`.scratch/benchcad-responses-probes-mihomo/` directory.

## Alternatives considered

- Use a Codex agent for inference. Its CLI exposes images and JSONL.
  Direct API calls let the recorder verify that the sent body has only the
  intended inputs and controls and that no tool definitions are present.
- Regenerate outputs that fail to produce a program. A retry adds an
  inference opportunity and can bill again when delivery is uncertain.
  One-shot generation counts the original outcome for each ID.
