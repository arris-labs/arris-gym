# Idea: cadrecode-validation-model-rescoring

- Status: Accepted (A/A). [Reference coverage and frozen inputs](../reports/cadrecode-validation-references.md) complete.
- Raised: 2026-12-13
- Prompt (verbatim from the human): "CAD-Recode validation model rescoring"

## Decision

Accepted 2026-12-13 (“yes” to both questions).

- **Q1 — A.** Freeze one prediction from the original CAD-Recode model
  per usable input. Both graders receive the same extracted program.
- **Q2 — A.** Keep all 968 rows. Admit each of the 22 disputed targets
  only if the imported body passes the independent verdict checks at
  ADR-0005 tolerances. Count failed checks as target failures.

## Remaining milestone — prediction capture and comparative replay

Use the frozen reference bundle and admission outcomes from milestone 1.
How often can Gym score the specialist's reconstruction, and where does
it differ from a mesh assessment of that same prediction?

Pin the [original checkpoint](https://huggingface.co/filapro/cad-recode)
and tokenizer. Freeze one [CAD-Recode prediction](../../GLOSSARY.md)
per usable cloud, including its hash, decoding settings, raw output
and extracted program or failure. Preserve the coordinate transform.
A failed Gym target can still have a prediction and mesh grade.
Keep inference outside the library, CadQuery and OCP in `tools/oracle/`
and programs in isolated workers. Retain attribution and CC-BY-NC-4.0
on every derived row and artefact. No training, API spending, public API
or reward change.

Verify Chamfer distance, mesh IoU and invalidity against the
[paper, §§4.3–5.1](https://arxiv.org/html/2412.14042v1) and implementation.
Label approximations separately. ADR-0010's BenchCAD metrics cannot
stand in for these. Compare with Gym execution, IoU route and reward.
The paper evaluates DeepCAD, Fusion360 and CC3D with resampling.
This validation comparison measures grader differences on shared
predictions. Exclude candidate selection and published test-score deltas.

Record metric conventions and failure accounting in a new ADR.
Keep an outer report for 968 stems. Count input, capture, target,
program and scoring failures independently, including overlaps.
[Rescore](../../src/arris_gym/rescore/_rescore.py) needs both program and
STEP text. Preserve missing inputs without inventing a program status.
Flag the 22 disputes. Report successful scores and zero-filled IoU over
968, then conditional comparisons on common successes with their count.
Show distance distributions with failure counts since zero distance
means a perfect match. Replay frozen inputs and outputs on x86-64 and
aarch64 and compare report digests (ADRs 0032–0034). Estimate 8–10 steps.
