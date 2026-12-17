# Idea: cadrille-validation-rescoring

- Status: Accepted (Q1 A, Q2 A)
- Raised: 2026-12-17
- Prompt (verbatim from the human): "cadrille-validation-rescoring"

## Problem

The [original CAD-Recode replay](../reports/cadrecode-validation-model-rescoring.md)
gives us only 25 stems with both IoUs out of 968. Mesh IoU succeeded on
139 and Gym admitted 740 targets. Does the gap in coverage persist with
another specialist? Cadrille also offers a controlled comparison between
two checkpoints on identical inputs. Neither question requires a new
benchmark or training ([SEED.md](../../SEED.md) §§4, 6, 9 and
[ROADMAP.md](../ROADMAP.md) C3).

## Constraints it runs into

**Which validation set?** Cadrille's [data instructions](https://github.com/col14m/cadrille/blob/07f396735f8a225f3a0ecae27caab0791f5244c0/data/README.md)
point to CAD-Recode **v1.5**. Its [training script](https://github.com/col14m/cadrille/blob/07f396735f8a225f3a0ecae27caab0791f5244c0/train.py)
uses validation for evaluation. Gym froze **v1**. Matching filenames
establish neither geometric identity nor independence from model selection.
Describe this as a validation replay. Make no held-out or paper reproduction
claim.

**A factor of two matters.** The [v1.5 changelog](https://github.com/filaPro/cad-recode/blob/main/CHANGELOG.md)
doubles the coordinate range. Cadrille's [loader](https://github.com/col14m/cadrille/blob/07f396735f8a225f3a0ecae27caab0791f5244c0/dataset.py)
and [inference script](https://github.com/col14m/cadrille/blob/07f396735f8a225f3a0ecae27caab0791f5244c0/test.py)
use 256 XYZ points selected by farthest-point sampling from 8,192
surface draws and divide validation coordinates by 100. ADR-0051 freezes
256 sorted positions with normals. Dropping normals alone misses the
sampling change. Both `tools/_cadrecode_metrics.py` and
`tools/cadrecode_model.py` derive alignment from the 50 in
`tools/_cadrecode_sampling.py`. Applying that to Cadrille would double
lengths in both graders, so agreement alone could hide the error.

**Boundaries.** The [SFT](https://huggingface.co/maksimko123/cadrille/tree/2f422d1169e4362e2288b0e0f54bb3a2b504e0f9)
and [RL](https://huggingface.co/maksimko123/cadrille-rl/tree/712489b5890a0ce81b18cf441e14b2ed2eadc02a)
weights and validation data carry CC BY-NC 4.0. Keep attribution and
terms on every derived row and artefact. Keep inference dependencies
in isolated tooling. Only program workers run generated code, with
identical bytes for Gym and the oracle (ADRs 0001, 0002, 0004 and
[Architecture](../ARCHITECTURE.md) §Modules). No caller API, reward
version or `cq` expansion is needed.

**Words.** [GLOSSARY.md](../../GLOSSARY.md) defines *CAD-Recode prediction*
by stem, sampling and model identity. It already covers either checkpoint.
*Cadrille validation cloud* names the frozen input shared by both checkpoints.

## Options

### A — Same 968 references, Cadrille inputs

Reuse the full ADR-0051 meshes, target outcomes and cloud frame
`q = (p − c) × s`. Freeze fresh Cadrille clouds in that frame with
per-stem PCG64 draws and fixed farthest-point start, ties and order.
For generated coordinate `g`, use `g / 100 / s + c` in world mm and
`g / 200 + 0.5` in mesh metric coordinates. A displaced asymmetric box
with known extents must recover its placement in both frames. Keep the
original replay and its digests intact. This compares systems on shared
geometry. Only the two Cadrille checkpoints see identical cloud bytes.

Use one point-cloud generation per stem per checkpoint. Freeze processor,
prompt, model and decoding pins, raw response, extracted program or
failure before grading. Preserve ADR-0053 accounting and ADR-0054 mesh
volume reduction. Report both graders' successes and zero-filled IoU
means over 968 per checkpoint, Chamfer availability and distances,
and gaps on common successes with counts. Separate target loss from
execution and scoring loss. Show paired gains and losses by stem for
the checkpoints. Recheck deadlines against the new workload (ADRs
0052, 0055). Require matching offline rows and summary digests on
x86-64 and aarch64. GPU generation happens once.

About 7 steps for one checkpoint or 9 for both. The second doubles
capture and grading volume while sharing cloud and replay machinery.

### B — Use Cadrille's v1.5 validation source

Closer to its training evaluation. Requires independent corpus identity,
complete reference evidence and target admission. Count every source
stem even when mesh export fails. The old 968 denominator and 740
admissions cannot be assumed. About 6 steps for a reference milestone
and 7–9 for a model comparison milestone. Prefer this if v1.5 itself
is the research question.

### C — Do nothing

Zero steps. The existing replay stands and we cannot tell how much the
small overlap depends on the specialist.

## Recommendation

Choose A with both checkpoints. Shared references hold target failures
fixed, and identical Cadrille clouds let us measure how often switching
checkpoints changes which stems both graders can score. A new ADR should
define the cloud and coordinate conventions alongside ADRs 0051 and 0053.
Independent prediction normalization in the [upstream evaluator](https://github.com/col14m/cadrille/blob/07f396735f8a225f3a0ecae27caab0791f5244c0/evaluate.py)
would erase placement and scale errors.

## Decision for the human

### Round 1

❓ **Q1 — Validation source**<br>
Use A, Gym's 968 original references, B, a fresh v1.5 cohort, or C, stop?<br>
➡️ A keeps the existing grader comparison interpretable.

❓ **Q2 — Checkpoints**<br>
For either source, capture A, both checkpoints, B, RL only, or C, SFT only?<br>
➡️ A gives a same-input comparison for about two extra steps.

*Later* — None.

## Decision

Round 1 accepted on 2026-12-17 (“yes”).

- **Q1 — A.** Reuse Gym's 968 original CAD-Recode validation references
  and their target outcomes. Derive Cadrille validation clouds from the
  frozen meshes.
- **Q2 — A.** Capture one prediction per stem from each of the SFT and RL
  checkpoints using identical cloud bytes for each pair.
