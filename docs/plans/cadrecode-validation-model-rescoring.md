# Plan: cadrecode-validation-model-rescoring

- Started: 2026-12-14
- Milestone: 2 of 2, prediction capture and comparative replay ([C3](../ROADMAP.md#c3--re-scored-benchmarks))
- Idea: docs/ideas/cadrecode-validation-model-rescoring.md (absorbed)
- [Accepted A/A, 2026-12-13](https://github.com/arris-labs/arris-gym/blob/cd8aa49f23f00578c1336de24c30ea2337acd733/docs/ideas/cadrecode-validation-model-rescoring.md#decision)
- CI on `plan/cadrecode-validation-model-rescoring`. Seek branch and push
  authorization together for standard CI, timing probes, gated full replay
  and affected reruns on both architectures. Use this ref for diagnostics.

## Goal

Compare Gym and mesh grading on the same single prediction from the original
CAD-Recode model for each of the 968 [frozen validation inputs](../reports/cadrecode-validation-references.md).
Show where scoring rates or geometry differ, including all failed and disputed
targets. Reproduce the comparison offline on x86-64 and aarch64.

## Non-goals

No resampling, ranking, retries for quality, published test-score deltas,
training, paid calls, publication, new `cq` forms or changes to reference
admission, library dependencies, public types, signatures, statuses or reward.

## Design deltas

- `docs/ARCHITECTURE.md` §§Modules, The oracle, Determinism, The re-scored
  table. Add `tools/cadrecode_model.py` with separate capture, mesh and replay
  commands. Lock inference outside Gym. Keep CadQuery/OCP in `tools/oracle/`.
  Execute extracted text only in isolated program workers (ADRs 0001–0004).
- Pin the [original checkpoint](https://huggingface.co/filapro/cad-recode),
  tokenizer, model code, prompt, decoding, seed, dtype and environment.
  Bind each CAD-Recode prediction to stem, revision, cloud hash and ADR-0051
  transform. Freeze raw output, extracted UTF-8 bytes and hashes or explicit
  failure. Preserve attribution and CC-BY-NC-4.0 on every derived row and
  artefact. Keep weights and the source corpus out of git.
- ADR-0053 settles metric conventions and accounting. Check the
  [paper §§4.3–5.1](https://arxiv.org/html/2412.14042v1) against the
  [pinned demo](https://github.com/filaPro/cad-recode/blob/3d51f94d06fc602e155b332b162e31a93f678bab/demo.ipynb)
  and available scoring code. Record frames, units, sampling, distance powers
  and reductions, IoU algorithm, validity predicates and failure treatment.
  Label each approximation. Exclude ADR-0010 metrics from the mesh comparison.
- As in ADRs 0032–0034, verify identities before joining. Both graders get
  identical bytes. Freeze complete oracle meshes or failures and verify
  their hashes offline. Bind mesh grades to both meshes and the recipe.
  Compute against the complete reference even when Gym rejects its STEP.
- Reuse ADRs 0051–0052 reference replay, including piece counts and all 22
  ADR-0005 checks where possible. Match admission and checked body digests.
  Use Sandbox execution independently of target success. Map generated
  coordinates to world mm via `g / 50 / s + c` in an isolated body worker
  using `scale_body` then `transform`. Validate before calling `score`.
  Preserve native diagnostics, execution status, IoU route and reward.
- Wrap outcomes by stem outside `rescore`, which requires program and STEP.
  Distinguish missing, failed and successful stages. Never invent execution
  statuses or rewards. Count input, capture, target, program, alignment,
  mesh and scoring failures independently and show overlaps. Keep genuine
  zero IoUs distinct from failures. Record versions and hashes in canonical
  stem order, with timing outside digests (ADR-0011).

## Steps

One commit each. Grade sets tier. **[1]** routine, mechanical checks.
**[2]** careful numerical or semantic work. **[3]** unproven rule or algorithm.
Use `F=tests/fixtures`, `R=$F/cadrecode-references`, `P=$F/cadrecode-model`,
`O=.scratch/cadrecode-model`. Commands below use the locked environments
and `tools/cadrecode_model.py` with `--bundle "$R" --c2 "$F/c2/cadrecode"`.

- [x] Step 1 **[3]** — Write ADR-0053 and prove the metric and frame rules
  against pinned sources. Commit hand-computed controls for coincident and
  displaced samples, identical and disjoint boxes and invalid geometry.
  Record source hashes and any gaps in `PROVENANCE.md`.
- [x] Step 2 **[3]** — Prove local original-model inference on an ADR-0051
  cloud. Add `capture` with atomic resume by verified identity. Test a fake
  decoder, truncated and empty responses, and Hypothesis arbitrary text.
  Test repeated `--stem` against full inputs including unselected records.
- [x] Step 3 **[2]** **[conductor-run]** — Run `capture --out "$P/predictions"`
  on all inputs. Pin the manifest digest and reproduction command in
  `$P/README.md`. Verify 968 terminal records, one attempt per input,
  extraction from raw bytes and rejection of changed clouds or settings.
- [x] Step 4 **[3]** — Add `mesh --predictions "$P/predictions"` and offline
  metric computation. Test all pieces of a separated compound, malformed
  text, invalid meshes, worker death and recovery, seeded repeatability
  and Hypothesis text through the oracle path. Run step 1 controls.
- [x] Step 5 **[3]** — Add Gym replay and checked world mapping. Test an
  asymmetric translated box with nonunit scale, volume and centroid,
  exact IoU 1, and a failed transform. Exercise arbitrary text with
  Hypothesis and a successful program with a rejected target.
- [x] Step 6 **[2]** — Join and summarize via `replay --frozen "$P" --out "$O"`.
  Reject duplicate, missing, extra and mismatched identities. Test shuffled
  inputs, altered payloads and repeated `--stem` on full mesh and replay
  inputs. Assert the four-row accounting fixture below.
- [x] Step 7 **[2]** **[conductor-run]** — Run step 4 with `--out "$P/meshes"`
  and step 6 twice locally. Pin the mesh manifest and copy verified canonical
  files to `$P/replay/`. Record SHA-256 hashes in `$P/README.md`.
  Save slow stems and stage timings in `$P/local-profile.json`. Reduce
  crashes, hangs and unexplained disagreements to regression fixtures.
- [x] Step 8 **[3]** **[CI]** **[conductor-run]** — Add
  `.github/workflows/cadrecode-model.yml`. Probe slow stems including 262
  on both architectures with one worker. Measure any new deadlines here and
  record the calibration in an ADR. Require matching slice bytes without
  timeouts at final settings before full replay. Compare both runs to
  local pins, investigate differences and rerun affected checks.
- [ ] Step 9 **[2]** — Generate `docs/reports/cadrecode-validation-model-rescoring.md`
  from verified rows. Test regeneration against the committed tables.
  Include commands, hashes, CI evidence, exceptions and source citations.

## Acceptance

- `tools/gate.sh` passes including the new properties and controls. For
  four rows (both IoUs 1, mesh-only 1 with failed target, Gym-only 0,
  missing prediction with failed target), require two successes per grader,
  one common success, two target failures and three Gym program attempts.
  Zero-filled mesh and Gym means are 0.5 and 0.25 respectively.
- Step 6 offline without inference or oracle reproduces `$P/replay/rows.jsonl`
  and `summary.json` byte for byte on both architectures with zero timeouts.
  Require 968 unique rows, 968 usable inputs, 740 admitted targets, 228
  failures, 19 disputed admissions and failures on 380, 983 and 986.
- Report each grader's successes, invalidity where defined, zero-filled
  IoU over 968, Gym routes and rewards, and IoU differences on common
  successes with counts. Show Chamfer distributions with missing and
  failed counts separately. Never fill missing distances with zero.

## Docs to update on completion

- `docs/ARCHITECTURE.md` sections above, `PROVENANCE.md`, fixture README
  and report with pins, attribution, metric limits and reproduction.
- `docs/ROADMAP.md` C3 and `AGENTS.md` current state with measured counts
  and report link. Reuse `GLOSSARY.md`'s CAD-Recode prediction.

## Open questions

- **Settled in step 1.** The demo's shared frame, Chamfer formula and
  volumetric mesh IoU define the comparison. The deterministic sampling,
  complete solid unions, validity rules and denominators are specified in
  [ADR-0053](../adr/0053-grade-cad-recode-predictions-in-the-reference-frame.md).
- **Settled in step 2.** Run the original weights with deterministic eager
  attention in the CUDA 12.8 environment for the RTX 5090. The
  [one-cloud proof](../../tests/fixtures/cadrecode-model/README.md#one-cloud-proof)
  records the exact capture and the pinned settings.
- **Settled in step 8.** Keep one worker and deadlines of 10/5/5/30 s for
  target/program/alignment/score. The initial CI probe was blocked by the
  aarch64 mesh IoUs on 26 and 750. The ADR-0054 reduction fixed both.
  The rerun at `df4b873b` matched all 16 profiled rows, including 262,
  then all 968 rows and the summary on both architectures with zero
  timeouts. The reference replay passed at the same commit.
  [ADR-0055](../adr/0055-calibrate-the-cad-recode-model-replay-deadlines.md) ·
  [Model CI](https://github.com/arris-labs/arris-gym/actions/runs/49395952494) ·
  [Reference CI](https://github.com/arris-labs/arris-gym/actions/runs/49395952768)
