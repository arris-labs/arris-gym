# Plan: reconstruction-precision

- Started: 2026-12-19
- Milestone: [C4 reconstruction inputs](../ROADMAP.md#c4--editability-and-b-rep-reconstruction)
- Idea: docs/ideas/reconstruction-precision.md (absorbed)
- Decision: A, accepted 2026-12-19 (`ca0246b7`), recorded by ADR-0060 in step 1.
- Ref: `plan/reconstruction-precision`. Start CI on the step 3 commit,
  both native test jobs together. Rerun failed jobs on that revision for
  transient failures only. After fixes rerun both on the new revision.
  No diagnostic ref anticipated.

## Goal

Produce a deterministic reconstruction description from a checked target.
Every exposed finite arris binary64 parameter and measure survives decimal
serialisation and readback bit for bit. Demonstrate on constructed parts
that a reader can recover the dimensions and placements needed to rebuild
them and that both native architectures receive the same bytes.

## Non-goals

- Exact boundary grader, editability, held-out family freeze, model runs,
  training and publication. Keep the checked target private for grading.
- General recovery of trims or NURBS control nets from surface data.
  Description equality, body bytes and reward cannot certify agreement
  (ADR-0001, ADR-0008, ADR-0009).
- No public API changes. Leave `run`, `score`, `ExecResult`,
  `Measures`, statuses, reward version, dependencies and layer rule intact.

## Design deltas

- ADR-0060 closes SEED.md §10.8 and ROADMAP §C4 on precision. Record
  why a 0.01 mm grid hides distinct hole positions and why exact volume
  and height can reveal a rounded cylinder radius. Retain the existing
  GLOSSARY.md definition of **reconstruction description**.
- ARCHITECTURE §Modules, §The sandbox and new §Reconstruction description.
  Add an opt-in private body job under the existing limits. Read bytes on
  a fresh model, require the full check and collect measures there.
  Keep native calls in the body worker. Return frozen, validated records
  to private `src/arris_gym/describe/` for encoding. Keep ordinary body
  frames and cached outcomes unchanged. Preserve failures and verbatim
  kernel diagnostics separately from the model-visible bytes.
- Use `Model.surface` and every available geometric field of
  [SurfaceInfo](../ARRIS_API.md#surfaceinfo), including frame components.
  Specify absent fields by kind. Use world coordinates, mm, mm², mm³,
  radians and dimensionless directions. Include whole-body measures.
  Derive adjacency via `edges_of` and `faces_of`. Each unordered pair of
  distinct faces sharing an edge appears once. Exclude seam self-links.
- §Determinism. Version the compact UTF-8 JSON, fix key and array order,
  use local face indices and sorted pairs. Emit shortest round-tripping
  decimal floats preserving signed zero. Reject nonfinite data. Allow
  only description fields, excluding kernel IDs, body bytes, programs,
  provenance and private metadata. Require stability for the same frozen
  input across fresh workers, without assuming different build histories
  yield identical parameterisations.
- Record future family admission in ADR-0060. Rebuild constructed examples
  from descriptions alone and require zero collisions between known
  distinct boundaries across the proposed corpus. Enrich ambiguous trims
  or narrow the family before freezing. Count every frozen failure and
  compare description and graded table digests on both architectures.
  If a baseline exceeds 0.9, block release and test harder combinations.
  Revisit a lossless grid only if prompt length excludes families.

## Steps

**[1]** routine, mechanical tests. **[2]** careful, numeric or semantic
work within the design. **[3]** unproven, establish the rule or algorithm.
Grade sets tier. **[CI]** requires both native architectures.

- [x] Step 1 **[3]** — Prove extraction on the plate pair below in the
  isolated body job. Settle field availability and face ordering, including
  ties, in ADR-0060. Test incidence, exact axis offsets, repeated reads,
  invalid bytes and a rejected body. Verify failures expose no description.
- [x] Step 2 **[2]** — Implement the private encoder and reader. Check a
  hand-authored JSON fixture, field allowlist and reference integrity.
  Use Hypothesis over finite binary64 values comparing packed bits through
  the actual transport and JSON path. Include ±0, subnormals, adjacent
  floats, extremes, absent fields and rejection of NaN and infinities.
- [x] Step 3 **[2]** — Add a fixture-only reader that takes only description
  bytes and generates rebuild programs for the plates and cylinder. Run
  through `run`, with a Hypothesis property varying valid hole offsets.
  Check recovered construction parameters independently. Pin SHA-256 for
  ordered description bytes and separately for ordered fixture outcomes
  after the analytic assertions pass. Include the invalid program `if` in the latter.
- [x] Step 4 **[2]** **[CI]** — Verify both pinned digests through the
  existing CI gate on x86-64 and aarch64. Record revision, locked versions,
  commands, job links, counts and both digests in
  `tests/fixtures/reconstruction/README.md`. Investigate any divergence
  before accepting. Keep all digits.

## Acceptance

The idea gives analytic examples only. Fresh evidence is required.
Run `uv run pytest -q tests/describe` and `tools/gate.sh` with the locked
environment. Include the tests in the offline gate. Freeze the following
authored inputs with licence and source under `tests/fixtures/reconstruction/`.

- Two centred 20 × 20 × 2 mm plates, each with radius 1 mm vertical through
  holes at (±d, 0) mm for d = 4.001 and 4.002 mm. Each has six planes,
  two cylinders, genus two and 16 adjacent face pairs. Recover both signed
  offsets exactly from surface data alone. Both d round to 4.00 mm on the
  illustrative grid. Assert distinct descriptions without relying on
  computed measure differences.
- A solid cylinder along +Z from the origin, radius 2 mm, height 3 mm.
  Recover both dimensions, two planes, one cylinder and two adjacent pairs.
- Three distinct descriptions, three `ok` rebuilds matching the constructed
  dimensions and adjacency, one `syntax` failure retained in four outcome
  rows. Zero bit changes and both digests identical across architectures.
  These fixture outcomes make no claim about C4 grader scores.

## Docs to update on completion

- Verify ARCHITECTURE sections above and ADR-0060 against the fixtures.
- ROADMAP §C4 links the precision decision. Keep C4 open and point
  AGENTS.md Current state to the remaining grader and editability work.

## Open questions

- **Settled in step 1 (ADR-0060).** Order by surface kind and the packed
  parameter bits. Keep the fresh readback's face traversal order within an
  exact tie. The disjoint extrusions have bit-identical caps with distinct
  neighborhoods, and repeated workers preserve each cap's local incidence.
