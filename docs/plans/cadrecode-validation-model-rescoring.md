# Plan: cadrecode-validation-model-rescoring

- Started: 2026-12-13
- Milestone: 1 of 2, references and frozen inputs ([C3](../ROADMAP.md#c3--re-scored-benchmarks))
- Idea: docs/ideas/cadrecode-validation-model-rescoring.md (reference policy and inputs absorbed)
- [Accepted A/A](../ideas/cadrecode-validation-model-rescoring.md#decision), 2026-12-13
- CI on `plan/cadrecode-validation-model-rescoring`. Run both architectures
  together for timing, gated full replay and any affected reruns on that ref.
  Use the same ref for diagnostics. Branch and push await authorization.

## Goal

Measure how many of the 968 original validation stems yield a checked Gym
target and how many yield a usable input for the original CAD-Recode model.
Freeze one seeded cloud per usable stem and its complete reference mesh,
STEP where available and coordinate transform. Reproduce the reference
table from frozen artefacts on x86-64 and aarch64 before inference.

## Non-goals

- Milestone 2 covers one CAD-Recode prediction per usable input, both
  graders, metric verification and comparative replay.
- No candidate selection, training, paid calls, publication, new `cq` forms,
  reward changes, new library dependencies or changes to C2 pins.

## Design deltas

- `docs/ARCHITECTURE.md` §§Modules, The oracle, Determinism, The re-scored
  table. Tools only. All public types, signatures, statuses and deadlines
  in the library stay fixed. Use the existing glossary terms.
- ADR-0051 records CAD-Recode reference admission and sampling. Apply
  ADRs 0004, 0011, 0030 and 0048. Join the pinned `census.cadrecode` reader
  to `tests/fixtures/c2/cadrecode/` programs, oracle reports, fidelity rows
  and verdicts by stem. Reject duplicate, missing, extra or mismatched
  identities, revision, licence or program hashes before processing.
- Run reference text only in isolated oracle workers. Export STEP and
  triangulate every solid from the same world-space shape in one execution.
  Keep separate outcomes for export and mesh generation. Verify the full
  STEP hash against the frozen manifest and the DATA hash against C2.
  Quarantine hash discrepancies and resolve before pinning. Trace triangles to
  solids, preserving placement, winding and normals. A missing piece
  invalidates the mesh. Neither path depends on success of the other.
- Feed verified STEP to `Sandbox.read_target`. Require the oracle material
  count even for one piece. For all 22 `occt_wrong` stems additionally
  compare checked whole-body volume, area, centroid and bounds against
  `verdicts.json` evidence with ADR-0005 constants. Record deltas or the
  failed prerequisite. Withhold failed targets. Preserve native diagnostics.
  No filtering by `cq` outcome or BenchCAD dispatch rules.
- Freeze mesh and cloud hashes, sampling recipe, explicit PCG64 seed per
  stem, 256 points with normals, units, axes, forward and inverse transforms.
  Bind the recipe to a pinned original model input implementation. Keep
  world-space mesh bytes for later grading. Replay verifies frozen bytes
  offline without CadQuery, OCP, inference or downloads.
  Capture manifest version 2 records `CloudRecipe` and a cloud stage with
  `CapturedCloud`, including `CloudTransform` for coordinate conversion.
- Use frozen typed rows in stem order. Include attribution, CC-BY-NC-4.0,
  revision, versions and hashes on derived records and label all artefacts.
  Keep source programs out of git. Record export, mesh, cloud, target and
  dispute checks independently, including unavailable checks and overlaps.
  Hash canonical rows including body digests, measures, failures and totals.
  Keep elapsed times and machine diagnostics separate. The tool's `replay`
  joins the complete capture and C2 evidence before optional stem selection.

## Steps

**[1]** routine, mechanical tests. **[2]** careful, numeric or semantic
work within the design. **[3]** unproven, establish the rule or guarantee.
Grade sets the tier. **[CI]** needs a push. **[conductor-run]** runs in
the background. Each step is one commit. Below, `ref` abbreviates
`uv run --locked --extra corpus python tools/cadrecode_references.py`,
`F` is `tests/fixtures/cadrecode-references` and `C` is `tests/fixtures/c2/cadrecode`.

- [x] Step 1 **[3]** — Prove paired export in `tools/oracle/` and add
  `ref capture --c2 C --out F --stem STEM`. Probe 0, 152 and 166 for
  two, one and two solids and C2 STEP hashes. Test full inputs with one
  stem selected and unselected verdicts. Check separated translated boxes,
  dropped triangles, independent export failures and a Hypothesis property
  over arbitrary program text for one bounded worker outcome per job.
- [x] Step 2 **[3]** — Pin and cite original preprocessing. Derive the
  transform and sampling rule, measuring any mesh tolerances here. Test
  repeatable cloud bytes, finite unit normals and asymmetric translated
  boxes with known bounds before and after inversion. Detect axis swaps,
  omitted translation and scale errors. Record admission and sampling in ADR-0051 and index it.
- [x] Step 3 **[2]** — Implement target checks and `ref replay --bundle F
  --c2 C --out DIR [--stem STEM] [--target-timeout SECONDS]`. Test selection
  with both complete inputs, altered hashes, lost pieces, and passing and
  failing evidence for single and compound bodies at ADR-0005 boundaries.
- [x] Step 4 **[2]** — Write canonical `rows.jsonl` and `summary.json`.
  Test all four input/target success combinations once each, yielding
  2/4 inputs, 2/4 targets, 1/4 both and 1/4 neither. Require equal digests
  after input permutation and reject missing, duplicate or corrupt records.
- [x] Step 5 **[2]** **[conductor-run]** — Run `ref capture --c2 C --out F`
  with the locked oracle. Freeze `F/manifest.json` and hashed payloads.
  Verify 968 identities and all available STEP hashes. Profile full local
  replay at one worker. Save slow stems and reduce new failures to fixtures.
- [x] Step 6 **[3]** **[CI]** **[conductor-run]** — Measure the replay
  deadline here using step 5 and both CI architectures at one worker (ADR-0049
  method). In `cadrecode-references.yml` time slow and near-limit stems
  before full jobs. Pin local rows and summary in `F/replay/` at the chosen
  deadline. Record the choice in an indexed ADR. Repeat timing at the chosen
  deadline and require agreement with local rows before proceeding.
- [x] Step 7 **[2]** **[CI]** **[conductor-run]** — Compare both full
  offline replays with the local pin byte for byte. Commit the verified
  counts, digests, run links and reproduction commands in
  `docs/reports/cadrecode-validation-references.md` and `F/README.md`.

## Acceptance

- `tools/gate.sh` includes the offline controls and properties above.
- Run `ref replay --bundle F --c2 C --out DIR --target-timeout T` with
  step 6's T. Require identical rows, summary and SHA-256 on both CI architectures,
  zero unresolved hash discrepancies and zero replay timeouts.
- Account for 384 single and 584 multi-solid references, 918 agreements,
  28 arris refusals and 22 disputed rows (17 single, 5 multi-solid).
  Report actual input and target counts, their intersection, every failure
  over 968 and disputed admissions over 22. Every usable cloud has shape
  (256, 6). No minimum success count is assumed.

## Docs to update on completion

- `docs/ARCHITECTURE.md` sections above and `PROVENANCE.md` for sampling.
- `docs/ROADMAP.md` C3 and `AGENTS.md` current state link the measured report.
- `docs/adr/README.md` indexes decisions. Retain the remaining idea for milestone 2.

## Open questions

- **Settled in step 2.** Use v1's mesh bounds and oriented triangle
  normals, with deterministic per-stem sampling and the demo's factor
  of 50 from cloud to generated CAD coordinates.
  [ADR-0051](../adr/0051-freeze-complete-cad-recode-references-and-seeded-clouds.md)
- **Settled in step 6.** Use a 10 s target deadline with one worker for the
  frozen validation replay. Both CI timing jobs match the selected rows
  from the local pin at that deadline.
  [ADR-0052](../adr/0052-calibrate-the-cad-recode-reference-replay-deadline.md)
