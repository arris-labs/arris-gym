# Idea: Workplane.clean

- Status: Accepted → plans/workplane-clean
- Raised: 2026-12-01
- Prompt (verbatim from the human): "$idea Workplane.clean"

## Problem

The C3 cylinder replay has 242 paired scores and 225 useful pairs over
720 frozen Vision2Code arm records. Of the 68 records scored upstream
that remain unpaired, 11 reach `Workplane.clean()` first. They are
10 official `lobed_knob` IDs across expansion Terra (2 records), matched
Terra (1) and matched Sol (8). All 11 call it with zero arguments on
the solid produced by `cut`, which already cleans by default in CadQuery.
Six return the Workplane as the result. Five immediately need
`Workplane.val()`, followed by `BoundingBox()` and in three cases
standalone solid transforms. That gives a ceiling of six new paired
scores from this lift alone. `val()` independently blocks another
11 upstream-scored records in the cylinder replay.
[Cylinder replay](../reports/benchcad-vision2code-cq-solid.md)

For each of those 11 records, a local probe ran the program prefix twice
through the locked oracle (CadQuery 2.3.0, cadquery-ocp 7.9.3.0), once
returning the cut and once returning the explicit `clean()` result.
All 22 runs were `ok`. Each before/after pair returned identical
measures, face counts and STEP data-section hashes. The 11 pre-clean
prefixes also ran through the Gym sandbox on arris 0.12.0. All agreed
with the oracle under ADR-0005, though Gym had 22–76 faces per body
and the oracle had 8–12. The probe stopped at `clean()` and used
neither frozen targets nor reward scoring. The pinned C2 censuses
contain zero `Workplane.clean` calls. BenchCAD's 156 `Sketch.clean`
calls use a separate receiver.
[Oracle runner](../../tools/oracle_run.py) ·
[Frozen predictions and grades](../../tests/fixtures/benchcad-vision2code/) ·
[C2 censuses](../../tests/fixtures/c2/) ·
[ADR-0005](../adr/0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)

## Constraints it runs into

- CadQuery 2.3.0's `Workplane.clean` maps `Shape.clean()` over shape
  values on the current stack, passes other values through and derives a
  child. Its same-domain operation merges connected faces on a common
  surface and can join edges on a common curve. The pinned arris wheel
  exposes no equivalent body operation. Importing CadQuery/OCP into
  `cq` would violate the layer rule. Putting CadQuery's semantics into
  arris would violate the SEED non-goal. A genuine kernel capability
  would need its own case and wheel bump.
- ADR-0007 requires a frozen stack and a child on the caller's plane.
  The observed form needs only the current solid or compound, with the
  drawing plane, pending context and parent preserved. Parent stock
  lookup would clean a different value. ADR-0012 requires one shared
  declaration for runtime and census. The form the census sees carries
  the receiver and arguments, while the runtime has the stack.
- The glossary's **unified face** already describes the selector
  representation in ADR-0022. It groups connected faces of the same
  surface and sense, and hides interior edges when selecting from the
  groups. The underlying body still has those faces and edges. In
  particular, the direct `edges()` path uses unified edges only for
  the drafted-solid case today. The existing fragment guard can refuse
  selection that depends on joining a boundary edge. No glossary entry
  is needed for the CadQuery method name.
- Shape validation and typed outcomes stay in the normal worker path.
  Reward v1 reads the body's raw face-kind histogram and genus. A
  physical merge could move topology scores even with equal volume,
  area and bounds. An API lift with existing body bytes and scoring
  rules keeps v1 under ADR-0021. The frozen replay keeps every arm
  record and its original inputs under ADR-0032 and ADR-0034.

[SEED §4 and §7](../../SEED.md) · [Architecture](../ARCHITECTURE.md) ·
[Pinned arris API](../ARRIS_API.md) · [Glossary](../../GLOSSARY.md) ·
[Workplane implementation](../../src/arris_gym/cq/_workplane.py) ·
[Selector implementation](../../src/arris_gym/cq/_selector.py) ·
[Topology term](../../src/arris_gym/reward/_topology.py)

## Options

### A — Admit the solid-stack form with unified selectors

Derive a child holding the current solid and preserve its body bytes.
Use the existing unified faces and boundary-edge logic for selections
on the cleaned solid, including direct `edges()`. Keep the existing
refusal where selecting or blending would require joined boundary
edges that arris cannot supply. Document that the body retains its
kernel topology. The form is zero-argument `Workplane.clean()` with a
solid or compound on the current stack. Empty, point, wire and
selection stacks, plus other receiver types and `clean=False` on
other operations, stay outside this lift. This covers the 11 observed
calls without a kernel pin change and gives subsequent selector calls
a defined behavior. It also exposes a boundary callers can hit when a
blend needs a joined edge.

About 4–5 plan steps. Oracle controls should check both an already
cleaned solid and a split face with an observable boundary selection.
Gym controls should check the child branch, body digest, compound,
unadmitted receivers and the existing fragment refusal. Replay the
720 original records, report the actual pair gains and remaining
blockers, and reproduce the digests on x86-64 and aarch64. Use both C2
oracle replays as controls under ADR-0030.

### B — Require the body itself to be unified

Use a deterministic kernel operation that rebuilds face loops and
edge uses, preserves material and handles shells, cavities, seams,
provenance and refusals. This would serve callers that inspect the
cleaned body or operate on a joined edge. The pinned wheel lacks the
operation. Rebuilding topology in Python or using STEP healing as a
substitute would need a separate correctness case for validity,
provenance and repeatable bytes. ADR-0022 already rejected asking
arris for a CadQuery-specific face merge. A kernel-native use case
could justify revisiting that decision.

Likely more than ten steps across a kernel capability milestone and a
later wheel bump and Gym fidelity milestone. The current predictions
provide weak evidence for that investment since the oracle's explicit
call adds no observed change.

### C — Defer the lift

Keep the recorded `unsupported_api` outcomes and spend the C3 effort
on `val()` and its downstream calls, or the ten-record `rotate`
blocker. This costs zero clean-related plan steps. The six terminal
records remain blocked, and five other records still stop at
`clean()` even if `val()` lands.

## Recommendation

Choose A. The oracle confirms that the explicit call is redundant on
the observed inputs, and the existing selector machinery gives the
solid-stack form a defined meaning beyond terminal scoring. The six
terminal programs are the immediate opportunity. Revisit physical
unification if later evidence shows that a joined edge or rewritten
body materially increases paired scores or serves an independent arris
use case.

## Decision for the human

#### Round 1

❓ **Q1 — Solid-stack cleanup**

Should C3 admit zero-argument `Workplane.clean()` on the current solid
or compound using unified selectors and retaining the arris body (A),
wait for physical body unification (B), or defer the lift (C)?

➡️ Yes selects A. It addresses all observed calls and can recover up
to six paired scores before the other APIs land.

If accepted, an ADR should record the stack contract, selector scope
and retained body topology as an extension of ADR-0022.
*Later* — No dependent questions.

## Decision

- 2026-12-01, Q1: “yes” (A). Admit zero-argument `Workplane.clean()`
  on the current solid or compound, with unified selectors and the
  existing arris body.
