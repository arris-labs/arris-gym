# Idea: solid-fuse

- Status: Parked
- Raised: 2026-12-04
- Prompt (verbatim from the human): "$idea Solid.fuse"

## Problem

The C3 explicit-plane replay has 289 paired scores and 271 useful pairs
across 720 frozen Vision2Code records. `Solid.fuse` is the first blocker
on three of the 21 unpaired records with upstream scores. All three are
Matched GPT-6 Luna knob predictions. They fuse one cylinder at a time,
add a boss and cut a bore. One also cleans the result. The frozen upstream
grades for all three have voxel IoU of zero.
[Plane replay](../reports/benchcad-vision2code-cq-plane.md#changed-records-and-first-blockers) ·
[Matched records and attribution](../../tests/fixtures/benchcad-vision2code/matched/README.md)

An x86-64 sandbox probe verified the program and target hashes against
the frozen grades. It replaced each `a.fuse(b)` with
`cq.Workplane(obj=a).union(cq.Workplane(obj=b)).val()` and printed the
next outcome. A second probe also routed the standalone cuts and cleanup
through their existing Workplane equivalents and scored the resulting
bodies against the frozen targets with arris 0.13.0 and reward version 1.

| Luna record | After substituting fuse | After substituting cut and cleanup too | Gym `voxel_iou_64` | Gym reward |
|---|---|---|---:|---:|
| `lobed_knob_002911_s20260505` | `unsupported_api` at `Solid.cut` | `ok` | 0.563077 | 0.191012 |
| `lobed_knob_008476_s20260505` | `arris_refusal` at the second lobe fuse | Same refusal | — | −0.5 |
| `lobed_knob_008970_s20260505` | `unsupported_api` at `Solid.cut` | `ok` after also substituting `Solid.clean` | 0.381235 | 0.206832 |

Both scored probes have original-coordinate IoU of zero. On
`008476`, the first fuse returned a compound of two tangent cylinders.
Fusing a third cylinder that overlaps both refused with
`OpInternalError`, “kernel bug: one curve entered twice on a face was not
found”. The probes exercised the pinned Boolean operations and approximate
the proposed API through Workplane calls. The table gives diagnostic
scores for the transformed programs.
[Pinned wheel API](../ARRIS_API.md#solid) ·
[Luna upstream grades](../../tests/fixtures/benchcad-vision2code/matched/gpt-6-luna/upstream.jsonl)

The pinned upstream scorer reproduced all three zeros after catching
`MemoryError` during candidate voxelization under its 2.5 GiB limit.
The two completed Gym probes agree with the corresponding CadQuery STEP
exports to within 5 × 10⁻¹⁴ in volume. Both exports and both
Gym results contain one solid. The frozen grades retain their original
zeros.
[Upstream scoring limits](../adr/0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md#isolation-and-pins) ·
[Existing voxelization regression](../../tests/fixtures/regression/benchcad-voxelization-lobed-cap/README.md)

## Constraints it runs into

- SEED.md §4 and §9 limit compatibility to forms the corpora use. The
  17,900 BenchCAD and 968 CAD-Recode C2 census records contain no fuse
  forms. ADR-0012 requires shared runtime and reach declarations for
  any admission. The case for this form comes from C3.
  [Seed](../../SEED.md) · [C2 census records](../../tests/fixtures/c2/) ·
  [ADR-0012](../adr/0012-reach-is-decided-statically-from-the-subsets-declarations.md)
- ADR-0016 represents disconnected material pieces in one compound.
  ADR-0015 and ADR-0042 already allow a frozen `cq.Solid` as a program
  result or as the input to `Workplane(obj=…)`. ADR-0039 keeps
  `Workplane.union`'s Workplane operand. A direct Boolean needs to
  preserve both operands, define seam bookkeeping for later selections
  under ADR-0020 and follow the bounds policy in ADR-0039.
  [Compound decision](../adr/0016-a-cq-compound-is-one-solid-whose-body-holds-a-shell-per-piece.md) ·
  [Cylinder and bounds decision](../adr/0039-cq-solid-cylinders-are-placed-in-world-coordinates.md)
- The pinned wheel supplies `arris.build.Solid.fuse` and `cut`, each
  dispatching one operand to the binary kernel operation and several to
  a separate kernel operation. The locked CadQuery 2.3.0 oracle exposes
  variadic fuse with `glue` and `tol`, and its shape cleanup can merge
  same-domain faces. The `Workplane.clean` subset unifies selection
  boundaries without changing the B-Rep. A standalone cleanup that uses
  the same rule would need explicit fidelity evidence under ADR-0040.
  The layer rule puts CadQuery and OCP in the oracle worker. A newly
  executable body is an input to reward version 1.
  [Wheel API](../ARRIS_API.md#solid) ·
  [Cleanup decision](../adr/0040-cq-workplane-clean-unifies-selection-on-the-current-solid.md)

## Options

### A — Defer the standalone lift

Keep the current replay at 289 paired scores and 271 useful pairs. This
costs zero implementation steps. The three records continue to count as
`unsupported_api`. The two diagnostic scores remain available as
evidence for the C3 comparison.

### B — Admit the standalone forms used by the knobs

Add binary `Solid.fuse(other)` and `Solid.cut(tool)` over the existing
kernel operations and evaluate no-argument `Solid.clean()` over the
cleanup path. A binary fuse by itself would add zero paired scores.
With cut and cleanup the probes indicate up to two additional paired
scores, both with zero upstream voxel IoU. This adds reproducible
comparison rows for the upstream failures and makes standalone results
chainable. About five to seven plan steps with oracle controls for
overlap, compounds, downstream cuts and cleanup, plus replay of the
720 frozen records and C1 and C2 on both CI architectures. A new ADR
would settle the admitted forms and cleanup semantics.

### C — Evaluate fuse with `Solid.makeCone`

Two upstream-positive venturi predictions already need both. Matched
Sol's `venturi_tube_009069_s20260505` (0.4924) uses binary fuse for
the cone and cylinder that form each cut tool. Expansion Terra's
`venturi_tube_005998_s20260505` (0.0658) fuses four tools in one call
and then cuts two bores with one call. The former already uses
`Workplane.cut`. The latter needs standalone multi-operand cut too.
These are opportunities to probe. A joint lift would cost about six to
nine plan steps if the cone construction and kernel Boolean controls
pass. The two forms use default Boolean settings, so they give no
corpus evidence for `glue` or `tol`.
[Frozen first blockers](../../tests/fixtures/benchcad-vision2code/cq-plane/replay.json) ·
[Matched Sol grades](../../tests/fixtures/benchcad-vision2code/matched/gpt-6.2-sol/upstream.jsonl) ·
[Expansion Terra grades](../../tests/fixtures/benchcad-vision2code/expansion/gpt-6.1-terra/upstream.jsonl)

## Recommendation

Choose A for the standalone lift. None of the three blocked records
reaches geometry scoring with fuse alone. Evaluate the complete
venturi programs when considering `Solid.makeCone`. A successful
end-to-end probe on an upstream-positive record would justify revisiting
the forms that particular program needs.

The glossary's **paired score** includes an upstream zero. A **useful
pair** requires positive normalized voxel IoU on both sides. The knob
probes therefore predict up to two paired scores and zero useful pairs.
**Compound** already covers the disconnected result of a fuse.
[Glossary](../../GLOSSARY.md)

## Decision for the human

❓ **Q1 — Standalone fuse**: Defer a standalone lift (A), admit the
knob forms now (B), or evaluate a joint lift with `Solid.makeCone` (C)?

➡️ Yes selects A. A deferral needs no ADR. Later scope decisions can
use evidence from the cone programs.

## Decision

- 2026-12-04, Q1 — “yes” selects A. Defer the standalone lift. Revisit
  the forms needed by the venturi predictions if an end-to-end cone
  probe reaches scoring on an upstream-positive record.
