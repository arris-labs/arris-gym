# ADR-0036: Compare two prompts on the pinned Qwen model

- Status: accepted
- Date: 2026-11-29

## Context

Gym assigned status `syntax` to 264 of the pilot's 300 predictions. Upstream
scored two predictions for the same cylindrical geometry, both of which Gym
marked `unsupported_api`. The pilot recorded the token ceiling but omitted
generated token counts and stop reasons. The comparison measures whether
a more compact output instruction improves the chance of obtaining a score
and improves shape reconstruction on the same tasks.
[Pilot report](../reports/benchcad-vision2code-baseline.md)

## Decision

Use the committed matched manifest as the 30-task probe. It selects ten
tasks per family by ascending SHA-256 of the UTF-8 official record ID,
breaking ties by ID. The confirmation cohort is the pilot's remaining 270
tasks, 90 per family. Validate the probe against a fresh selection from the
frozen pilot manifest, derive its exact complement, and pin the canonical
bytes of both manifests. Each task keeps its pilot source, licence, frozen
STEP and canonical PNG with their recorded hashes.
[ADR-0032](0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md) ·
[ADR-0034](0034-aggregate-matched-vision2code-grades-over-frozen-inputs.md)

Capture one fresh prediction per task per arm. Both arms run
`Qwen/Qwen3-VL-4B-Instruct` at revision
`ebb281ec70b05090aa6165b016eac8ec08e71b17` in the pinned pilot model runtime
with BF16 on CUDA, greedy decoding and at most 2,048 new tokens. Generation
receives the system text, user text and canonical PNG. The default uses
the pinned prompt builder's texts. The compact arm preserves its camera
and normalization hints and asks for plain Python with short intermediate
assignments and a final `result` assignment. The exact prompt texts and
their hashes are frozen before either capture.
[Frozen inputs and prompts](../../tests/fixtures/benchcad-vision2code/qwen-prompt/README.md)

Record each response and any capture failure. Count generated token IDs
after the input prefix and before decoding, including a terminal special
token. Classify the stop from the effective end-of-sequence IDs and token
ceiling. End-of-sequence wins when it occurs at the ceiling. Record an
unexpected stop explicitly and use null when telemetry is unavailable.
Keep telemetry when extraction fails. Bind the predictions and telemetry
to the manifest, prompt and model and runtime pins. Record wall times
and machine details with the run evidence.

Give both isolated graders the same extracted UTF-8 program and frozen
STEP, with reward version 1 for Gym. Record isolated compile-only
outcomes, token and stop counts, telemetry availability, upstream grades
and Gym statuses and stages. Report repeated program hashes and candidate
body digests overall and by family. Use ADR-0034's all-task and paired
denominators for upstream voxel IoU, Gym `voxel_iou_64`, original-coordinate
IoU and reward. Report useful pairs and timeout stages.

Dispatch confirmation with the frozen compact configuration only after
the probe decision and its evidence pass both conditions below.

- The compact arm gains at least 0.05 mean upstream voxel IoU against
  the default over all 30 tasks. Include zero for failures and compare
  the sum of per-task differences in IoU ten-thousandths to 15,000.
- Compact paired scores with positive upstream voxel IoU cover at least
  six distinct Gym candidate body digests and include at least one task
  from each family. Check family presence before deduplicating candidate
  bodies across families. A Gym voxel IoU of zero qualifies.

Report confirmation over its own 270 tasks if it runs.

## Consequences

Offline input preparation ties the fresh captures to the pilot's assets.
Both CI architectures can verify the Gym replays and comparison outputs
from the frozen predictions, telemetry and grades.

## Alternatives considered

Raising the token ceiling would test a different intervention. Changing the
model would change both output generation and visual inference. The prompt
comparison holds those settings fixed and records whether and where
generation reaches the pilot ceiling.
