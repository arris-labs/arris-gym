# Idea: BenchCAD Vision2Code one-shot generation

- Status: Accepted (A)
- Raised: 2026-11-28
- Prompt (verbatim from the human): “improve BenchCAD Vision2Code one-shot generation”

## Problem

C3 needs model-written programs that both graders can score on the same frozen
targets. Gym gave 264 of the 300 pilot programs status `syntax`. Removing
the opening fence still left 247 of 248 affected programs unparsable. The
pilot recorded a ceiling of 2,048 new tokens, so the role of that ceiling
remains unknown without token counts and stop reasons. The only two
upstream-scored programs were copies of one plain cylinder and both stopped
at `Workplane.translate` in Gym. The other 298 failed upstream export.
[Pilot report](../reports/benchcad-vision2code-baseline.md)

A hash count of the frozen predictions gives 66 distinct raw responses across
the 300 tasks. One response covers 79 of 100 phone stands. A better execution
rate could still leave us with repeated generic solids. Scoreable pairs give
us material for the grader comparison. Shape scores and duplicate candidate
counts tell us whether generation improved.
[Frozen predictions](../../tests/fixtures/benchcad-vision2code/baseline/README.md)

## Constraints it runs into

- C3 evaluates model outputs and reserves model API spending for the human.
  Training and a new benchmark belong to later cycles. The charter makes
  verification the product and scopes CadQuery compatibility to a subset.
  Keep `Workplane.translate` under its separate backlog decision. Prompting
  specifically for Gym's subset would change which programs the model
  proposes and could hide where Gym and upstream differ.
  [C3 roadmap](../ROADMAP.md#c3--re-scored-benchmarks) · [SEED §4 and §6](../../SEED.md)
  · [ADR-0012](../adr/0012-reach-is-decided-statically-from-the-subsets-declarations.md)
- ADR-0032 fixes the pilot inputs, extractor and grading contract. Keep each
  variant in its own capture with the same official record IDs, frozen renders
  and STEP targets. Give both isolated graders the same extracted program,
  including malformed text. A custom prompt is a named variant of the pilot's
  pinned default prompt. Keep the model environment and diagnostics in
  `tools/benchcad/` and count all tasks in each experiment arm.
  [ADR-0032](../adr/0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md)
  · [Gym rules](../../.agents/rules/gym.md)
- The prompt's four views encode normalized shape and orientation. Absolute
  target scale and position are unavailable to the model. Use upstream voxel
  IoU across all tasks to select for better reconstruction. On paired rows,
  compare it with Gym's normalized `voxel_iou_64` and report Gym's geometry IoU
  in original coordinates alongside it. Reward version 1 and the caller-facing
  API can carry the experiment as they stand. Apply the cross-architecture
  digest check to replay of the chosen frozen bundle.
  [BenchCAD paper, Appendix L](https://arxiv.org/html/2605.10865v2#A12)
  · [ADR-0010](../adr/0010-the-field-metrics-agree-with-benchcads-scorer-within-a-floor-and-a-tenth.md)
  · [Architecture](../ARCHITECTURE.md#the-re-scored-table)

The [glossary](../../GLOSSARY.md#corpora-and-fidelity) defines *one-shot
generation* per official record ID and configuration. Each response is
finalized before grading or execution feedback.

## Options

### A — Same-model prompt comparison

Test the pinned Qwen checkpoint with greedy decoding and the 2,048-token
ceiling on 30 fixed IDs, 10 per family, selected by a reproducible rule
independent of per-ID outcomes. Rerun the default as the control. The variant
keeps the camera and normalization hints and asks for compact plain Python
with short intermediate assignments and a final `result` assignment. The
pinned extractor already accepts unfenced CadQuery text. Record generated
token counts and stop reasons before decoding strips special tokens. Compare
parse counts, upstream outcomes, Gym statuses, paired scores and repeated
program hashes and candidate body digests by family. Cost is about 5–7 plan
steps, including a larger capture and offline replay if the signal holds.
Prompting may yield valid Python with little improvement in reconstruction.
[Pinned extractor](https://github.com/BenchCAD/BenchCAD-main/blob/77fd16a80a4e5fc39964ee23b6cc3225beefac8f/benchcad_core/scoring/exec_cq.py#L20-L27)

### B — Higher token ceiling with the default prompt

Use the same instrumented control and raise the cap on the same IDs. This
isolates the output budget and preserves the default prompt. A higher cap
could let unfinished programs close, or spend more inference on the repeated
chains seen in the pilot. Cost is about 4–6 plan steps. This becomes the
better first intervention if the control frequently hits the cap on otherwise
coherent incomplete programs.

### C — A different vision model with the default prompt

Use a pinned image-capable checkpoint that fits the local workstation, or a
frontier API with an approved budget. This can improve visual inference and
Python generation together. It adds runtime and licence work, and a gain
would give little evidence about which part of the original setup failed.
Cost is about 6–9 plan steps once a model is chosen. A checkpoint switch is
the better investment if short, executable programs still reconstruct the
same generic bodies across different renders.

### D — Keep the pilot as the current result

Cost is zero plan steps. The frozen pilot already answers whether the replay
works. C3 still has zero paired scores for a numerical grader comparison.

## Recommendation

Choose A. It tests the dominant failure at the current token budget and
shows whether a separate budget test is worth running. Reserve the other 270
IDs for confirmation with a frozen configuration if the probe meets the
agreed threshold. If upstream shape scores rise and Gym still stops on an
upstream-supported form, the evidence can inform a
separate subset decision. If repeated candidates dominate among executable
programs, test a different checkpoint.

## Decision for the human

Round 1

❓ **Q1 — First intervention** — Start with A, the instrumented same-model prompt comparison? B tests the token ceiling first, C changes the model first, and D parks the idea.
➡️ **A.** It measures whether compact output improves execution and shape scores under the existing grading contract.

Round 2

❓ **Q2 — Expansion threshold** — Adopt A and expand to the other 270 IDs
only if the compact prompt raises mean upstream voxel IoU by at least 0.05
over the control on all 30 tasks, and yields paired scores with positive
upstream IoU on at least six distinct Gym candidate body digests, with at
least one qualifying pair from each family? B expands on any positive
all-task mean gain plus one qualifying pair per family.

➡️ **A.** Six distinct candidates give the grader comparison more to work
with than one success per family. A gain of 0.05 on 30 tasks requires 1.5
total IoU points of improvement, so a single task cannot clear the mean
threshold on its own. This is a threshold for spending another run on the
chosen configuration. The remaining 270 tasks provide confirmation.

A new ADR should record the adopted capture protocol beside ADR-0032.

## Decision

- Q1 — “yes” (A). Compare the compact prompt with the instrumented default
  using the pinned Qwen checkpoint and the same 2,048-token ceiling.
- Q2 — “yes” (A). Expand to the remaining 270 IDs if the compact prompt
  gains at least 0.05 mean upstream voxel IoU over the control across all 30
  probe tasks and produces positive upstream IoU paired with Gym scores on
  at least six distinct Gym candidate body digests, with at least one
  qualifying pair per family.
