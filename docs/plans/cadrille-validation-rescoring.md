# Plan: cadrille-validation-rescoring

- Started: 2026-12-17
- Milestone: C3, open specialists ([roadmap](../ROADMAP.md#c3--re-scored-benchmarks))
- Idea: docs/ideas/cadrille-validation-rescoring.md (absorbed)
- [Accepted Q1 A and Q2 A](https://github.com/arris-labs/arris-gym/blob/a7e7677833dc1763b75eed197105b30dfbd2a8b1/docs/ideas/cadrille-validation-rescoring.md#decision)
- Use `plan/cadrille-validation-rescoring` for CI and diagnostics. At
  /work seek branch and push authorization together for standard CI,
  reference and original model replays, Cadrille timing probes, gated
  full runs and affected reruns on both architectures.

## Goal

Measure how often mesh and Gym IoU succeed together and how their values
differ for Cadrille SFT and RL. Give both checkpoints the same Cadrille
validation cloud per original CAD-Recode stem, one attempt each. Reproduce
all 1,936 records and the paired comparison offline on x86-64 and aarch64.

## Non-goals

No v1.5 corpus, held-out or paper reproduction claims, independent fitting
of predictions, images, text inputs, retries, training, paid calls or
publication. Keep reference admission, `cq`, library dependencies, public
types, API forms, statuses and reward version unchanged.

## Design deltas

- `docs/ARCHITECTURE.md` §Modules and §The oracle. Keep GPU inference in
  a locked `tools/cadrille_inference/` environment. Only program workers
  execute extracted bytes (ADRs 0001, 0002, 0004, 0015). Reuse the isolated
  prediction mesh capture and checked body transform in `tools/cadrecode_model.py`.
- §Determinism and §The re-scored table. New ADR alongside 0051 and 0053
  pins the [loader](https://github.com/col14m/cadrille/blob/07f396735f8a225f3a0ecae27caab0791f5244c0/dataset.py),
  [inference](https://github.com/col14m/cadrille/blob/07f396735f8a225f3a0ecae27caab0791f5244c0/test.py)
  and [v1.5 coordinate convention](https://github.com/filaPro/cad-recode/blob/03e3262119b38939feaa44b8368ad8db99243d47/CHANGELOG.md).
  Draw 8,192 area-weighted candidates from all ADR-0051 triangles using
  a distinct per-stem PCG64 stream. Select 256 XYZ points by farthest
  distance in selection order. Freeze little-endian float32 in the shared
  frame `q = (p − c) × s`. Bind seed, recipe, mesh hash, transform and bytes.
- Bind generated units to the verified recipe in both grading paths.
  For Cadrille use `g / 100 / s + c` in world mm and `g / 200 + 0.5` in
  mesh coordinates. Preserve v1's 50 units and canonical bytes. Keep
  ADR-0053 metric draws, validity and accounting and ADR-0054 exact volume
  reduction. Replay frozen oracle evidence and rerun Gym even on rejected
  targets. Keep timings outside digests and CC-BY-NC-4.0 attribution on
  every derived row and artefact. Use the existing glossary entries.
- `cadrille capture --assets DIR [--stem STEM]` verifies the reference
  inputs and freezes the shared clouds under `--frozen`. A prediction
  manifest binds their digest and the three decoder files. One record
  per checkpoint and stem carries its reservation and terminal evidence.
- `cadrille mesh [--stem STEM] [--timeout SECONDS]` uses the isolated
  oracle worker for the extracted programs and freezes attributed
  outcomes under `--frozen/meshes`.
- `cadrille replay --workers 1 --out DIR [--stem STEM]` verifies all frozen
  inputs before grading. It writes canonical `rows.jsonl`, `summary.json`
  and per-checkpoint, per-stem `diagnostics.json`.
- `cadrille report --out FILE [--replay DIR]` accepts the native-verified
  canonical replay files and writes the validation comparison.

### Baseline and commands

At `df4b873ba2491b99e22c074485b3f60df4d014a6` the [original replay](../reports/cadrecode-validation-model-rescoring.md#reproduce)
on Ubuntu 24.04 x86-64 and aarch64 (arris 0.14.0, NumPy 2.3.4, Manifold
3.1.1) gave 139 mesh and 25 Gym IoUs, 25 shared, zero timeouts and digest
`b68fcdc91892c08266efa0165294a144a9851769568e002fbef07d7783ebe78b`.
Run the linked `tools/cadrecode_model.py replay` command afresh in step 8.
These counts impose no minimum on either Cadrille checkpoint.

Use these commands for capture and mesh from the repository root. Each stage
reads its predecessors under `$P`. Only capture needs local verified GPU assets.

```sh
F=tests/fixtures
P=$F/cadrille
cadrille() {
  uv run --locked --offline python tools/cadrille.py "$@" \
    --bundle "$F/cadrecode-references" --c2 "$F/c2/cadrecode" --frozen "$P"
}
```

For replay, use the separate source-build environment in the
[fixture instructions](../../tests/fixtures/cadrille/README.md#offline-replay).

## Steps

Grades are execution tiers. **[1]** routine and mechanical, **[2]** careful
numeric or semantic work, **[3]** unproven algorithm, isolation or rule.
**[conductor-run]** marks background measurements. **[CI]** needs native CI.

- [x] Step 1 **[3]** — Write the cloud and frame ADR. Implement deterministic
  sampling and recipe-specific transforms in both graders. Check hand-ranked
  ties, duplicates, multi-solid area draws, the displaced box below and v1
  metric controls. Pin source hashes and deviations in `PROVENANCE.md`.
- [x] Step 2 **[3]** **[conductor-run]** — Lock and verify `maksimko123/cadrille`
  at `2f422d1169e4362e2288b0e0f54bb3a2b504e0f9` and `cadrille-rl` at
  `712489b5890a0ce81b18cf441e14b2ed2eadc02a`, processor, prompt and decoder.
  Prove both load on one GPU with a synthetic cloud. Record fetch command,
  environment and token evidence in `$P/README.md`. Reject altered assets.
- [x] Step 3 **[3]** — Wire `cadrille capture --stem 0` for both checkpoints.
  Verify full inputs before selection. Test corrupt unselected evidence,
  Hypothesis arbitrary replies, truncation, empty output, durable attempt
  reservation and resume without redispatch. Interrupt the outer command
  with live descendants and verify cleanup using a recording fake decoder.
- [x] Step 4 **[3]** — Wire `cadrille mesh` to isolated oracle capture.
  Bind each outcome to checkpoint, stem and program hash. Test full inputs
  with `--stem`, swapped records, hostile text under Hypothesis, worker
  death followed by success, missing predictions and outer command cleanup.
- [x] Step 5 **[3]** — Wire `cadrille replay --workers 1 --out DIR`. Verify
  both manifests and regenerate clouds before grading, join by stem and
  checkpoint, reject mismatched hashes and duplicate or missing rows.
  Test full inputs with `--stem`, byte identity across workers, arbitrary
  program text and the paired accounting fixture below.
- [x] Step 6 **[2]** **[conductor-run]** — Run `cadrille capture --stem 0`,
  resume with `cadrille capture`, then `cadrille mesh`. Freeze `$P/clouds`,
  `$P/predictions` and `$P/meshes` with hashes, raw outputs, typed failures,
  licence and attribution. Verify 968 matching cloud pairs, one reservation
  per checkpoint and stem, and byte-stable resume with no new attempts.
- [x] Step 7 **[2]** **[conductor-run]** — Run step 5 twice locally to fresh
  directories. Compare and pin `$P/replay/{rows.jsonl,summary.json}` and
  `$P/local-profile.json` with the four slowest stems per stage, run and
  checkpoint plus 262. Start at ADR-0052/0055 deadlines of 10/5/5/30 s
  for target/program/alignment/score. Record timings and any failures.
- [x] Step 8 **[3]** **[CI]** **[conductor-run]** — Extend existing replay
  triggers and add Cadrille CI on both Ubuntu architectures. Compare step 7's
  selected rows at one worker on both before either full Cadrille job.
  Block on timeout, inadequate margin or drift. Use deadlines measured by this
  step, record calibration in an ADR and regenerate affected pins and
  rerun probes after changes. Verify full artefacts and original digests.
- [x] Step 9 **[2]** — Generate `docs/reports/cadrille-validation-rescoring.md`
  with `cadrille report --out FILE` from verified pins. Test byte regeneration
  and rejection of altered summaries. Include source limits, reproduction
  commands, CI links, hashes, stage losses and checkpoint transitions.
  Compare joint IoU successes to the original 25 and list stems gained
  and lost from SFT to RL. Keep validation overlap uncertainty explicit.

## Acceptance

- `tools/gate.sh` passes with the new properties. For `c=(10,20,30)` mm,
  `s=0.1` per mm and generated bounds `(-100,-50,-20)..(100,50,20)`,
  require world bounds `(0,15,28)..(20,25,32)`, volume 800 mm³, metric
  bounds `(0,.25,.4)..(1,.75,.6)` and mesh and Gym IoU 1 against that box.
- Four stems with (mesh, Gym) IoUs SFT `(1,1),(1,–),(–,0),(–,–)`
  and RL `(1,1),(0,0),(–,–),(–,–)` give zero-filled means (.5,.25)
  and (.25,.25), one shared success retained, one gained and none lost.
  A genuine zero counts. Missing Chamfer distances stay absent.
- Step 8 matches both canonical files and digests byte for byte with zero
  timeouts, 968 distinct stems per checkpoint, 740 admitted targets, 228
  failures and 19 disputed admissions per checkpoint. Report invalidity
  over attempts, IoU success counts and zero-filled means over 968, common-success
  gaps with counts, Chamfer outcomes, Gym routes and rewards.

## Docs to update on completion

- Architecture sections above, `PROVENANCE.md`, fixture README and report.
- `docs/ROADMAP.md` C3 and `AGENTS.md` current state with measured counts.

## Open questions

- **Settled in step 1.** ADR-0058 uses float64 distances, candidate zero
  as the start and the lowest unused index on ties. Convert XYZ to
  little-endian float32 after selection to keep selection independent of
  output rounding.
- **Settled in step 2.** Both pinned checkpoints use the pinned Qwen2-VL
  processor and single-item eager CUDA decoding. Transformers 4.50.3
  imports checkpoint-specific generation defaults unless disabled.
  The decoder disables them to enforce greedy generation. The
  [synthetic probe](../../tests/fixtures/cadrille/README.md#synthetic-cloud-probe)
  reached EOS and repeated the same tokens in both arms.
- **Settled in step 8.** [ADR-0059](../adr/0059-calibrate-the-cadrille-replay-deadlines.md)
  sets deadlines of 10/10/5/30 s and a 2 s timing margin. It pins a
  Manifold source build for Cadrille after detecting six one-ULP
  volumetric IoU differences in the aarch64 wheel. The timing gate adds
  those six stems to the 32 profiled stems. Both final full replays
  reproduced the local canonical files byte for byte with zero timeouts.
