# Idea: cadrecode-validation-model-rescoring

- Status: Accepted (A/A)
- Raised: 2026-12-13
- Prompt (verbatim from the human): "CAD-Recode validation model rescoring"

## Problem

How often can Gym score a specialist's reconstruction, and where does its
assessment differ from a mesh-based assessment of the same prediction?
[C3](../ROADMAP.md#c3--re-scored-benchmarks) calls for model outputs.
The [pinned reader](../../src/arris_gym/census/cadrecode.py) gives us 968
reference programs. Replaying those under `cq` measures fidelity. A model
needs a point cloud derived from each reference and must write its own program.

The [paper, §§4.3–5.1](https://arxiv.org/html/2412.14042v1) evaluates
DeepCAD, Fusion360 and CC3D. Its multiple predictions come from resampling
the input. Our original synthetic validation split supports a comparison
between graders on shared predictions. Subtracting a published test score
from our validation mean would confound split, sampling and grader.

## Constraints it runs into

Joining the [C2 oracle reports and fidelity rows](../../tests/fixtures/c2/cadrecode/)
by stem gives these counts on arris 0.14.0 (CC-BY-NC-4.0).

| Oracle solids | References | Agree | arris refusal | `occt_wrong` |
|---|---:|---:|---:|---:|
| One | 384 | 358 | 9 | 17 |
| Two to five | 584 | 560 | 19 | 5 |

A single-solid restriction loses most of the split. Even 918 agreements
cannot establish STEP readback. ADR-0030 freezes reports and hashes.
ADR-0011 needs actual STEP bytes and ADR-0048 checks every piece. A
reference refusal under `cq` says nothing conclusive about STEP import.
The 22 `occt_wrong` verdicts dispute
oracle measures. They alone cannot establish that the exported shapes
are wrong (ADRs 0005–0006).

[SEED.md §§6, 9](../../SEED.md) puts this in noncommercial research.
Carry attribution and CC-BY-NC-4.0 on every derived row and artefact,
including outputs from the [original checkpoint](https://huggingface.co/filapro/cad-recode).
Keep inference outside the library, CadQuery and OCP in `tools/oracle/`,
and programs in isolated workers (ADRs 0001, 0002, 0004). No training,
API spending, public API change or reward change is needed.

## Options

### A — One frozen prediction per validation stem

Pin the original model and tokenizer. Freeze one seeded input of 256
points with normals from the complete oracle mesh, its coordinate transform,
decoding settings, raw output and extracted program or failure. Verify
scale and placement with a known asymmetric part before interpreting
world-coordinate IoU. Freeze the matching STEP from the same export.
Keep input generation independent of Gym import so a failed import can
still yield a prediction and a mesh grade.

Use the same extracted bytes for both graders. Compare paper-defined
Chamfer distance, mesh IoU and invalidity with Gym execution, IoU route
and reward. Verify metric conventions against the paper and implementation
before calling them field metrics. Label approximations separately.
ADR-0010's BenchCAD metrics cannot stand in for these.

Keep all 968 stems in an outer report. For the 22 disputed rows,
check the imported body against the independent [verdict evidence](../../tests/fixtures/c2/cadrecode/verdicts.json)
at ADR-0005 tolerances. Flag these rows separately and count failed
checks as target failures. Count input, capture,
target, program and scoring failures separately, including overlaps.
[Rescore](../../src/arris_gym/rescore/_rescore.py) needs both program and
STEP text. Preserve missing inputs in the outer report without inventing
a program status. Report successful scores and zero-filled IoU over 968,
then conditional comparisons on common successes with their count.
Show distance distributions with failure counts since zero distance means
a perfect match. Replay frozen inputs and outputs on x86-64 and aarch64
and compare report digests (ADRs 0032–0034).

Estimated 14–18 plan steps across two milestones, reference coverage and
frozen inputs (6–8), then prediction capture and comparative replay (8–10).
This isolates grader differences but leaves candidate selection unmeasured.

### B — Multiple predictions per stem

Use ten samplings and freeze one selection by the paper's input-based
rule before either grader scores it. Keep every attempt. This measures
the benefit of selection if A is retained as a control, at up to ten
times the inference work. Budget A plus a selection milestone of 5–7
plan steps. It still cannot reproduce a different test split.

### C — Do nothing

Zero steps. Keep the C2 fidelity evidence and leave C3's specialist
comparison unanswered.

## Recommendation

Choose A. The biggest unknown is how many complete references survive
export and import. Measure that across all 968 before investing in repeated
inference. Reconsider B if candidate selection becomes the research question.

**The words.** [GLOSSARY.md](../../GLOSSARY.md) ties *captured prediction*
to a render. The point-cloud record is a *CAD-Recode prediction*.

## Decision for the human

### Round 1

❓ **Q1 — Comparison**. Choose A (one original-model prediction per usable
input), B (ten with selection), or C (defer)?
➡️ A gives both graders identical model outputs at the lowest inference cost.

❓ **Q2 — Reference policy**. For either run, keep all 968 rows and
admit disputed targets after independent checks (A), or withhold all 22
as unverified targets (B)?
➡️ A distinguishes an inaccurate measure from a faulty shape.

A new ADR should define reference admission, sampling, metric conventions
and failure accounting. The Vision2Code decisions remain specific to BenchCAD.

## Decision

Accepted 2026-12-13 (“yes” to both questions).

- **Q1 — A.** Freeze one prediction from the original CAD-Recode model
  per usable input. Both graders receive the same extracted program.
- **Q2 — A.** Keep all 968 rows. Admit each of the 22 disputed targets
  only if the imported body passes the independent verdict checks at
  ADR-0005 tolerances. Count failed checks as target failures.
