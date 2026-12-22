# Idea — bump-arris-0-15

- Status: Accepted (A)
- Raised: 2026-12-22
- Prompt (verbatim from the human): "bump-arris-0-15"

## Problem

The [C4 diagnostic replay](../ROADMAP.md#c4--editability-and-b-rep-reconstruction)
on arris 0.14.0 credits 0/5. Four comparisons are undecided and one
candidate fails with syntax. The [0.15.0 release](https://github.com/arris-labs/arris/blob/v0.15.0/CHANGELOG.md)
adds Python `Model.world_trim_images` for both deferred families. We can
now test whether the wheel supplies the missing evidence on Gym's own
bodies after checked readback.

[Arris ADR-0152](../../../arris/docs/adr/0152-decode-cardinal-cylinder-trims.md)
defines exact turns for supported cylinder encodings and retains both
uses of a seam. [Arris ADR-0153](../../../arris/docs/adr/0153-certify-cardinal-plate-trims.md)
takes a plate hole's center from the spatial rim and checks the rounded
forward projection. This matters at x = 4.001 mm, where inverting the cap
chart moved the center by one binary64 value. Even with complete evidence
for each body, Gym must prove that the oriented regions cover the same
boundary across seams and subdivisions.

## Constraints it runs into

- [SEED §9](../../SEED.md#9-decisions-taken-in-this-seed) and
  [ADR-0021](../adr/0021-an-arris-bump-moves-the-recorded-arris-version-not-the-rewards.md)
  identify the bump by `versions.arris`. Keep NumPy, reward version 1,
  the public API and the `cq` subset fixed. The exact pin, lock, generated
  [wheel reference](../ARRIS_API.md) and fidelity replay belong together
  under [the gym rules](../../.agents/rules/gym.md).
- The release changes compound mass properties, boolean refusals and
  blend validation. Compare rows beyond version fields, including native
  diagnostics, measures, classes and scores. The strict
  [volume](../BACKLOG.md#step-compound-volume) and
  [omission IoU](../BACKLOG.md#compound-omission-iou) regressions are
  early controls. A corrected volume could change target eligibility.
  [ADR-0048](../adr/0048-admit-verified-compound-step-targets.md) still
  requires every admission check.
- [ADRs 0060–0062](../ARCHITECTURE.md#reconstruction-grading) separate
  description, proof and credit. The [comparison worker](../../src/arris_gym/sandbox/_comparison.py)
  returns undecided on successful readback under grading version 2.
  Incomplete trim evidence supplies no proof of difference.

**The words.** Keep [boundary agreement](../../GLOSSARY.md#programs-and-outcomes)
for equality of the whole oriented boundary. Proposed glossary entry —
**World trim image** means the exact geometry of a trim in world coordinates
under the kernel's certified interpretation, including the direction and
extent of each use.

## Options

### A — Upgrade and measure both families, keep grading version 2

About 5–7 plan steps. Extend the [0.14.0 replay precedent](../reports/arris-0.14.0.md)
to today's frozen inputs. Require matching digests on x86-64 and aarch64
for C1, C2 with [committed oracle reports](../adr/0030-c2-fidelity-replays-committed-oracle-reports.md),
all C3 replays including retries, compounds, CAD-Recode and Cadrille,
and C4 descriptions and grades. Count every input and explain changed
rows against 0.14.0. No new model calls.

A separate evidence test inside an isolated job can report completeness,
directed uses and any entity and reason for turned seams, angular and
axial splits, the original plate and split bore. This gives a concrete
basis for choosing which family to admit first. It earns no new credit
and pays the full replay cost even if a fixture remains uncertified.

### B — Include cylinder admission in the upgrade

About 9–10 steps if the controls certify. Earlier credit is possible, but
the upgrade now depends on proving exact coverage in angle and height,
passing ADR-0061's admission controls and reproducing a new grading
version. A new ADR would amend ADR-0062. Plate admission remains separate.

### C — Do nothing

Zero steps. Keep the reproduced 0.14.0 results and avoid replay cost.
Both families remain deferred and possible compound fixes go unmeasured.

## Recommendation

Choose A. A stable version 2 comparison isolates kernel effects and lets
the evidence guide the next proof. No new ADR is needed for the bump.
Stay on 0.14.0 if either architecture cannot reproduce the candidate
results or material changes remain unexplained.

## Decision for the human

### Round 1

❓ **Q1 — Scope** Should we take A, upgrade and measure both families
with grading unchanged, over B, include cylinder admission, or C, stay put?
➡️ **A** gives both families a measured starting point.

❓ **Q2 — Terminology** Should we A, add “world trim image” as defined
above, or B, keep the wording local to the evidence report?
➡️ **A** distinguishes evidence about a trim from a grade for two bodies.

*Later* — None. Family admission depends on measurements in a future plan.

## Decision

2026-12-22 — “yes” to both recommendations.

- **Q1 — A.** Upgrade to arris 0.15.0 and measure cylinder and two-bore
  plate evidence. Keep grading version 2 unchanged. Decide admission
  separately using the replay and evidence results.
- **Q2 — A.** Add [world trim image](../../GLOSSARY.md#programs-and-outcomes)
  to the glossary.
