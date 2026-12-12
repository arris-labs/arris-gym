# Idea: Compound STEP targets for BenchCAD

- Status: Accepted (A)
- Raised: 2026-12-12
- Prompt (verbatim from the human): "compound STEP targets for BenchCAD"

## Problem

[C3](../ROADMAP.md#c3--re-scored-benchmarks) needs a target policy before
expanding beyond the 300-program slice. Of 17,900 BenchCAD programs, 17,568
have an `ok` oracle report. **827 across 13 families** report two to nine
solids. Ball knobs (231) and hinges (220) account for more than half.

Joining [oracle.jsonl.gz](../../tests/fixtures/c2/benchcad/oracle.jsonl.gz)
by stem to [fidelity.json.gz](../../tests/fixtures/c2/benchcad/fidelity.json.gz)
on arris 0.14.0 gives 674 agreements among those 827. Gym can already
build many of these parts. These counts describe program results. The
reports contain STEP hashes, so they cannot tell us how many frozen exports
will yield several valid, correctly placed bodies in arris.

## Constraints it runs into

- [The step worker](../../src/arris_gym/sandbox/_step.py) returns `runtime`
  for several solids before inspecting individual refusals (ADR-0011).
  [Rescore](../../src/arris_gym/rescore/_rescore.py) gives a failed target
  reward −1 if the program succeeded. Program failure takes precedence.
  Every row stays in the denominator (ADR-0034, `.agents/rules/gym.md`).
- Vision2Code requires one valid solid before inference (ADR-0032).
  Both graders and the render must use the same frozen upstream export.
  Preserve both hashes. Building a replacement from Gym's candidate would
  invalidate the comparison. Oracle self-comparisons retain their own
  source under ADR-0011.
- `SEED.md` explicitly excludes assemblies. A STEP product tree can
  place or reuse a solid. Counting entries in `StepRead.solids` alone
  cannot establish where the pieces belong ([wheel API](../ARRIS_API.md),
  `Occurrence`). Keep hostile STEP processing inside the step worker
  and independent validation in the body worker (ADR-0001, ADR-0011).

## The words

The [glossary](../../GLOSSARY.md) defines **compound** on the CadQuery
side. **Target** already means one body. Proposed addition to *Target* for A
or B — “A compound target is one checked body representing every separate
material piece of a single part in the frozen STEP, in its original position.
A sealed cavity adds an inner shell and no material piece.” This follows
ADR-0016. The *step worker* entry would describe one output body.

## Options

### A — Admit separated pieces as one target by default

Broaden `read_target` for one part with independently verified positions.
Keep the single-solid path intact. Require every piece to import, each
exactly once in the same coordinate system. Reject ambiguous placements,
contact, overlap and unknown separation. Preserve kernel refusals verbatim.
The duplicate boxes in [test_target.py](../../tests/test_target.py) must
still fail. Never take the first piece or silently merge touching pieces.

Use arris `interference` to establish separation and try `fuse_many` in
file order to produce one body. Require full validation, a known matching
material count and preservation of component measures and bounds. Check
cavities and placement against closed forms. ADR-0016 records a wrong
oracle compound centroid, so a raw oracle centroid alone cannot decide.
A failed check costs the whole target.

About **7–9 plan steps**. Existing callers can gain scores on formerly
failed inputs. The public signature and scoring calculation stay fixed
(ADR-0008, ADR-0009, ADR-0021). Document the admission change separately
from reward versioning. The risk is extending that behavior to arbitrary
STEP callers before we know which exports the kernel can handle.

### B — Opt in for expanded BenchCAD cohorts

Use A's geometry rules behind an explicit option on `read_target`,
`Sandbox.read_target` and `rescore`. Record the choice with the cohort
and use it for both preflight and replay. Existing calls stay strict.
This preserves historical behavior but creates two policies that must
remain consistent across capture, CLI and replay. About **9–10 plan steps**.

### C — Do nothing

**Zero steps** to keep the current slice. Expansion still faces failed
targets and the Vision2Code preflight constraint. Selecting only successful
imports would change the benchmark population. Reporting failures alone
would leave usable candidate geometry unscored.

## Recommendation

**A**, conditional on evidence from the actual exports. One target has the
same meaning across callers. Before broadening admission, measure the 827
by family and outcome, distinguishing export failure, placement ambiguity,
refusal, contact and successful checked imports. Verify that upstream
rendering and grading retain every piece. Require matching replay digests
on x86-64 and aarch64 and unchanged results for existing single-solid
inputs. Keep failed IDs visible before inference and in all-task reporting.
If correct placement depends on BenchCAD-specific metadata, prefer B.
If either grader cannot establish the intended geometry, keep C and report
the blocker. No inference spend is needed for this decision.

## Decision for the human

Round 1

❓ **Q1 — Scope**: Should Gym accept verified, separated pieces as one
target by default (A), only with explicit opt-in (B), or stay strict (C)?

➡️ **A** gives the same part the same score eligibility in every caller.

A or B needs an ADR amending ADR-0011 and ADR-0032, including how failed
preflight rows count under ADR-0034. No later questions.

## Decision

- **Q1 (2026-12-12)** “yes”. Accept A. Admit verified, separated pieces
  as one target by default across callers, subject to the export and
  replay checks above. The single-solid rule remains in effect until then.
