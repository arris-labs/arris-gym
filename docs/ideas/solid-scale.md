# Idea: solid-scale

- Status: Accepted (A), awaiting a wheel with native uniform scale
- Raised: 2026-12-01
- Prompt (verbatim from the human): "$idea solid-scale"

## Problem

The C3 Vision2Code val replay has 250 paired scores and 232 useful pairs
across 720 frozen arm records. Ten upstream-scored records first stop at
`Solid.scale`. The four records that first stop at `Solid.translate` also
call `Solid.scale` later. All 14 use positive uniform factors and
world-space placement to fit and center their parts in a unit cube.
BenchCAD's recorded voxel IoU is positive on all 14, from 0.0983 to
0.9913. [Val replay](../reports/benchcad-vision2code-workplane-val.md) ·
[Affected arm records](../../tests/fixtures/workplane-val/vision2code.jsonl)

The following paths come from reading the 14 frozen programs after
matching arm, official record ID and program SHA-256 to the affected
records. The follow-ons have yet to run under Gym.

| First blocker | Placement after scaling | Arm records |
|---|---|---:|
| `Solid.scale` | `Solid.translate(tuple)` | 6 |
| `Solid.scale` | `Solid.translate(Vector)`, two after a fresh bounds query | 3 |
| `Solid.scale` | `cq.Workplane(obj=solid).translate(tuple)` | 1 |
| `Solid.translate` | `Solid.translate(tuple)` before and after scaling | 3 |
| `Solid.translate` | `Solid.translate(-bb.center)` before scaling, `Solid.translate(Vector)` after | 1 |

Scaling alone completes none of these call chains. Scale plus the two
standalone translation forms covers 12 as written. The solid-backed
constructor and unary vector negation cover one additional record each.
Fourteen is an upper bound on new paired scores from this group, since
geometry and scoring still need to succeed. Neither C2 reference census
writes these forms across its 17,900 BenchCAD and 968 CAD-Recode programs.
[C2 census records](../../tests/fixtures/c2)

## Constraints it runs into

- CadQuery 2.3.0 returns a transformed copy and maps world coordinates
  by `p → factor × p` about the world origin. For positive factors,
  centroid and bounds coordinates scale by the factor, area by its
  square and volume by its cube. A solid-backed `Workplane` starts with
  the supplied body on the default XY plane. [CadQuery shape operations](https://github.com/CadQuery/cadquery/blob/2.3.0/cadquery/occ_impl/shapes.py) ·
  [CadQuery workplane constructor](https://github.com/CadQuery/cadquery/blob/2.3.0/cadquery/cq.py#L167)
- The arris 0.12.0 wheel exposes rigid rotation and translation through
  `Model.transform` and `Solid.moved`. Its `scale` helper multiplies a
  point. A body operation must handle the geometry and its trim
  parameterization, tolerances and provenance. The arris request would
  describe a kernel capability. Gym owns the CadQuery call and argument
  behavior under the SEED.md §4 non-goals and the layer rule.
  [Pinned wheel API](../ARRIS_API.md#solid) ·
  [Layer rule](../ARCHITECTURE.md#modules)
- The copy must work for a solid or a compound held as one body
  (ADR-0016). Bounds queries, result selection and cut tools must use the
  transformed body and its applicable seam data (ADR-0015, ADR-0020,
  ADR-0039, ADR-0041). The optional solid-backed constructor extends the
  named-plane constructor at one observed form (ADR-0007). The two
  standalone translation forms can reuse rigid motion and the world-space
  displacement semantics of ADR-0037. Subset declarations and receiver
  tracking must agree with runtime on chained and assigned values
  (ADR-0012, ADR-0041). [Solid wrapper](../../src/arris_gym/cq/_solid.py) ·
  [Workplane implementation](../../src/arris_gym/cq/_workplane.py)
- Run the captured programs with their original placement calls and
  score the returned body through the existing pipeline. Normalized
  voxel IoU and original-coordinate IoU can differ substantially
  (ADR-0034). Reward version 1 applies to the newly built candidates.
  A new wheel has its own recorded pin and fidelity replay under
  ADR-0021 and ADR-0030. [Frozen replay policy](../adr/0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md)

## Options

### A — Request native uniform scale, then admit the observed chains

Ask arris for positive finite uniform scaling of a B-Rep about the
origin, exposed by the Python wheel with typed refusals. The source body
stays usable alongside the scaled result. Compound pieces, cavities,
analytic geometry and provenance belong to the kernel operation.
Orientation-reversing, nonuniform and arbitrary-center forms can wait
for demand. When the wheel is available, admit one positional factor,
standalone tuple and vector translation, the solid-backed default-XY
constructor and unary vector negation. The last two forms cost a small
surface expansion and each serves one record.

The cost spans an arris capability milestone whose size depends on the
supported geometry, a dedicated wheel-pin plan of roughly 3–4 Gym
steps, and roughly 5–7 Gym steps for the call forms, measured controls
and replays. The wait for a wheel leaves C3 free to evaluate other
blockers.

### B — Use STEP unit conversion on the pinned wheel

Export the body and reimport it with an adjusted length unit, using a
conversion-based unit in the STEP text for arbitrary positive factors.
This keeps the calculation on arris and avoids waiting for a wheel.
It would put STEP rewriting in the execution path for a modeling call.
The round trip would need evidence for analytic surfaces, trim
geometry, tolerances, shell counts, seams, reuse as a cut tool and
determinism. STEP import healing and loss of direct provenance links to
the original body are additional costs. ADR-0011 uses STEP import for
targets and gives no fidelity guarantee for this use.
Roughly 7–10 Gym steps if the round trip passes those checks, including
the same placement forms and replay.

### C — Defer scaling

Keep the current subset and spend C3 effort on another measured
blocker. `Workplane.rotate` also first blocks ten upstream-scored
records and has rigid motion available in the pinned wheel. Its
follow-ons need their own assessment. Deferral costs zero scale plan
steps and leaves all 14 scale-dependent records unpaired.
[Remaining blockers](../reports/benchcad-vision2code-workplane-val.md#changed-records)

## Recommendation

Choose A. The 14 records justify a kernel request and a scope tied to
the actual call chains. Two predictions query bounds immediately after
scaling, and the standalone solid API also allows reuse as a cut tool.
Revisit B if a native release is unlikely and
a disposable STEP probe can show equivalent geometry and usable
provenance on representative curved and compound bodies.

Judge the native path against closed forms for a placed box and a curved
solid, including source reuse, bounds after scaling, and scale followed
by placement. A compound and a cut using the scaled body check that the
operation reaches beyond result extraction. The locked oracle provides
fidelity comparisons under ADR-0005. The 720-record replay should report
the next outcome on all 14 records and both paired and useful counts,
with cross-architecture digests and C1/C2 regression evidence. A same-pin
control distinguishes the new call forms from changes introduced by a
wheel bump.

The glossary's **API form**, **compound**, **paired score** and **useful
pair** already describe this scope. “Uniform scale” is the standard
geometry operation and needs no new glossary entry.

## Decision for the human

Round 1

❓ **Q1 — Kernel capability and Gym scope**

Should we request native uniform scale in arris and, once a pinned wheel
supports it, admit the forms needed by the 14 frozen programs? Choose A
(native), B (investigate STEP conversion) or C (defer).

➡️ A. It gives the observed chains a reusable B-Rep and keeps the
CadQuery semantics in Gym.

An ADR is needed if Gym admits the new call forms. *Later* — settle
factor boundary outcomes and the wheel API once there is a concrete
kernel implementation and locked-oracle evidence.

## Decision

- Q1: “yes” (A). Request native uniform scale in arris. Once a pinned
  wheel supports it, admit the forms needed by the 14 frozen programs.
  The consumer request is filed at
  `../arris/docs/ideas/arris-gym-uniform-body-scale.md` relative to the
  Gym repository root. The next decision round depends on the wheel
  API and locked-oracle evidence.
