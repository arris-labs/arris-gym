# Idea: workplane-translate-list

- Status: Accepted (A), awaiting plan
- Raised: 2026-12-04
- Prompt (verbatim from the human): "$idea workplane-translate-list"

## Problem

The C3 rotation replay leaves 36 of 310 upstream-scored records unpaired.
Nine first end at `Workplane.translate(list)`. All nine are in the matched
Bonsai arm, which has 10 upstream scores and zero Gym pairs over 30
records. The tenth first ends at `Workplane.translate(call)` and passes a
`cq.Vector`. [C3 roadmap](../ROADMAP.md#c3--re-scored-benchmarks) ·
[Rotation replay](../reports/benchcad-vision2code-workplane-rotate.md) ·
[Frozen rows](../../tests/fixtures/benchcad-vision2code/workplane-rotate/replay.json)

Local probes checked the frozen arm input and program hashes, then
reproduced the ten original statuses and messages. On arris 0.13.0 with
reward version 1, replacing only the three-component argument containers
with tuples in the nine list-blocked programs produced these outcomes.

| Receiver at the first blocker | Records | Outcome with tuple arguments |
|---|---:|---|
| Current solid | 2 | Two useful pairs on `phone_stand_007788_s20260505` and `venturi_tube_006562_s20260505`. Gym voxel IoU at 64 is 0.031622 and 0.142763, respectively. World-space exact IoU is 0.00003458 and 0. |
| Pending rectangle wire | 7 | All seven end `unsupported_api` at `Workplane.translate on a stack without a solid`. |

Each wire call is in a direct `rect(...).translate([...]).extrude(...)`
chain. In a sandboxed CadQuery 2.3.0 control on XZ, translating by
`[7, -5, 3]` moves the visible wire's centre to `(7, -5, 3)` while its
pending wire stays at the drawing origin. Extrusion uses that pending
wire and reproduces the untranslated control's STEP digest, volume 24
and centroid `(0, -1.5, 0)`. Omitting the wire translations in each of
the seven programs likewise reproduces its original oracle STEP digest.
All seven omission probes reach useful paired scoring in Gym, with
world-space exact IoU from 0 to 0.00001201. In a separate tuple probe,
replacing the three `cq.Vector` arguments also yields one useful pair,
with world-space exact IoU 0.00000165. These are probes on edited program
texts against frozen targets. [Pinned oracle source for stack and context](https://github.com/CadQuery/cadquery/blob/2.3.0/cadquery/cq.py) ·
[Paired and useful scores, ADR-0034](../adr/0034-aggregate-matched-vision2code-grades-over-frozen-inputs.md)

## Constraints it runs into

- [SEED.md §§4 and 9](../../SEED.md) limit compatibility to forms the
  corpora use. [ADR-0037](../adr/0037-cq-translate-moves-the-current-solid-in-world-coordinates.md)
  admits a positional tuple on the current solid, keeps the drawing
  plane, pending placement and parent link, and moves the compound and
  its selection metadata together. [ADR-0042](../adr/0042-cq-solid-scale-copies-about-the-world-origin.md)
  admits vectors for `Solid.translate` and explicitly retains the tuple
  form for `Workplane.translate`. Both decisions constrain a change to
  the caller-facing API.
- [ADR-0012](../adr/0012-reach-is-decided-statically-from-the-subsets-declarations.md)
  uses the same declaration for the worker and census. It sees the list
  kind, while arity, elements and stack context are checked at runtime.
  The oracle also accepts `[7, -5]`, treating Z as zero. A three-component
  limit follows the existing tuple contract and the observed demand.
  If a reference program reveals a disagreement inside an admitted
  form, ADR-0012 requires it be classed `cq_bug`. ADR-0037 records zero
  translation calls in the frozen C2 reference corpora.
- [ADR-0007](../adr/0007-a-cq-workplane-is-a-frozen-stack-over-arris-build.md)
  freezes each branch. [ADR-0026](../adr/0026-a-cq-loft-pairs-world-placed-sections-before-smoothing.md)
  gives pending sections branch-local placement and consumption. Wire
  translation would add a distinction between the moved stack wire and
  the pending wire consumed on that branch. CadQuery's shared mutable
  context would conflict with both decisions.
- The [layer rule](../ARCHITECTURE.md#modules) puts this behavior in `cq`
  over the pinned arris wheel. Existing `Solid.moved` handles solid
  displacement. All outcomes still use reward version 1 under
  [ADR-0021](../adr/0021-an-arris-bump-moves-the-recorded-arris-version-not-the-rewards.md).
- The [glossary](../../GLOSSARY.md#corpora-and-fidelity) already defines
  **API form** and **stack**. Here `list` names an argument kind. A
  translated stack wire and a pending wire describe existing CAD concepts.

## Options

### A — Three-number lists on solid stacks

Admit one positional list of three numbers on the current solid or
compound. The existing tuple path already normalizes lists through
`numbers_of`, so both forms can share the move and metadata rules of
ADR-0037. The local probes project 276 paired scores and 258 useful pairs
across 720 records, including two new Bonsai pairs. Seven records still
reach the unsupported wire context. Budget about four plan steps for the
decision, change, numeric controls and replay verification.

### B — Add single pending rectangle wires as well

Admit A and extend the stack contract for single pending rectangles,
for both argument containers. Model the translated visible wire and
the original pending placement on a frozen child. The probes project up
to 283 paired scores and 265 useful pairs. That gain would come from one
arm, with very small or zero exact overlap in the seven wire cases.
Budget six to eight plan steps. The additional cost is in verifying
placement and consumption across geometry operations and branches.

### C — Keep the current subset

Spend zero plan steps and keep the nine list blockers visible as such.
The two solid programs remain unpaired, and the wire programs retain
their first argument-form blocker.

## Recommendation

Choose A. The existing move and a narrow API addition recover two
unchanged predictions in the measured arm. The seven wire programs
justify a separate decision about visible and pending placement. The
one vector record has a measured path to scoring and can inform a later
decision on the `call` form.

## Decision for the human

❓ **Q1 — List displacement scope**. Admit positional three-number lists
for the current solid or compound (A), add single pending rectangle
wires as well (B), or keep the current subset (C)?

➡️ Yes selects A. It reuses ADR-0037's world-space move and limits the
change to the argument form.

Amend ADR-0037 if A or B is accepted. B also needs a decision on
branch-local placement and consumption in relation to ADR-0026.

## Decision

- **Q1** — "yes" (A). Accept a positional list of three numbers on a
  current solid or compound, using the existing world-space translation
  behavior. Amend ADR-0037 when the API form is added.
