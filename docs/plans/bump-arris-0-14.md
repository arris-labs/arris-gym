# Plan — bump-arris-0-14

- Started 2026-12-09
- Milestone C3, with C1 and C2 replay gates from [the roadmap](../ROADMAP.md)
- Human request “arris 0.14.0 just came out, $plan upgrading to it”
- CI ref `plan/bump-arris-0-14`. Request the ref push and two-architecture
  timing probes together, then request the final ref push with the gate,
  C1 rescore, C2 fidelity and eleven-arm Vision2Code replay at the same SHA.
  Use the existing ref-scoped workflows where available and add a plan-ref
  trigger where a replay workflow lacks dispatch.

## Goal

Pin arris 0.14.0 from PyPI, account for the differences from the
0.13.0 control, and reproduce C1, C2 and all 720 frozen Vision2Code arm
records on x86-64 and aarch64. Record the new digests, measured deadlines
and any change to the evidence for the deferred Luna venturi.

## Non-goals

- New CadQuery calls or argument forms, including `Solid.makeLoft`.
- New model calls, new benchmark inputs, or an arris-gym release.
- Changes to reward calculation, fidelity thresholds or oracle inputs.

## Design deltas

- The wheel pin, lockfile and generated `docs/ARRIS_API.md` track 0.14.0.
  PyPI has wheels for both CI runners. The upstream breaking entries are
  Rust-only. Python adds optional `section_parameters` to `Model.loft`
  and `Sketch.loft`. Compare the installed stubs with gym call sites. Gym public types,
  API forms, subset declarations and
  module boundaries stay as specified in Architecture.
  [PyPI files](https://pypi.org/project/arris/0.14.0/#files) ·
  [Kernel changelog](https://github.com/arris-labs/arris/blob/v0.14.0/CHANGELOG.md)
- Architecture §The reward and §Determinism follow ADR-0021. Record
  `versions.arris = 0.14.0` and retain reward version 1 and NumPy 2.3.4.
  Compare content by stem or record ID as well as digest. Account for
  version fields separately from statuses, refusals, measures, score
  terms, fidelity classes and body digests.
- Architecture §The oracle retains the committed C1/C2 oracle reports
  and ADR-0005 tolerances. Recheck changed verdicts against those
  reports and, where needed, a reduced fixture and an independent
  measure. Trace changes to upstream fixes where supported, especially
  tighter bounds, trim integration, booleans, blends and shell.
- Architecture §The re-scored table uses the standalone rotation replay
  as the latest Vision2Code control. Preserve the frozen predictions,
  upstream grades, STEP target inputs and task attribution. Update the
  active expectations and keep historical evidence tied to its pin and ref.
- Recheck the [deferred Luna loft](../ideas/solid-makeloft-luna-venturi.md)
  via its reduced arris program. Compare the three-section prefix with
  the pinned oracle measures and bounds using the default loft and any
  independently established oracle section parameters. Keep this probe
  outside the supported CadQuery subset.

## Steps

**[1]** routine, with a specified design and mechanical checks.
**[2]** careful, with a numeric, geometric or semantic case to resolve.
**[3]** unproven, with correctness to establish. Grades map to
`.agents/tiers.md`.

- [x] Step 1 **[2]** — In a temporary environment with the published
  wheel, run the highest-risk 0.13.0 controls on 0.14.0 before changing
  the pin. Use the existing cross-hole bounds, axis normalization and
  provenance regression fixtures and the reduced Luna prefix. Record
  statuses, checked measures and bounds for both pins in
  `docs/reports/arris-0.14.0.md`. Cover any new failure with a reduced
  fixture before changing an expectation.
- [x] Step 2 **[2]** **[CI]** — Measure candidate deadlines on both
  architectures at four workers. Use a plan-ref timing job with an isolated
  0.14.0 wheel override until step 3 lands the production pin. Repeat the
  sprocket slice from the 0.13.0 report using `cq_corpus.py --slice`
  with the full pinned oracle reports and a verdict file naming the
  unselected `double_simplex_sprocket_009154_s20260505`. Run
  `rescore_timing_probe.py` on the C1 lobed knob and
  `tools/benchcad/timing.py` plus selected replay on the matched Terra
  lobed knob. Include any new slow row from step 1. Start with the
  existing deadlines in Acceptance and record margins and score digests.
- [x] Step 3 **[2]** **[conductor-run]** — Stage the pin and lockfile,
  regenerate the API reference with `tools/gen_arris_api.py`, and replay
  all frozen inputs using the commands in Acceptance. Diff full rows
  against the 0.13.0 control before refreshing fixtures. Resolve changed
  C2 verdicts and record the per-corpus and per-arm changes and new
  digests. Land the pin, active expectations, fixtures for behavior
  changes, and Unreleased bullet together after `tools/gate.sh` passes.
- [ ] Step 4 **[2]** **[CI]** **[conductor-run]** — Verify the final SHA
  on both runners with the gate and full replays. Compare canonical C1
  and C2 digests and all eleven Gym and comparison digest pairs with
  local evidence. Record job links, SHA, timings and artifact digests
  in the pin report. Reduce any timeout or mismatch and rerun the
  affected jobs before accepting the matrix.

## Acceptance

- `uv sync --locked` and `tools/gate.sh` pass, including the generated
  reference check and the existing pytest and Hypothesis suite. The lock
  resolves the published 0.14.0 wheel with the other dependency pins intact.
- `tests/test_c1_slice.py`, `tests/test_c1_targets.py` and the CI
  `arris-gym rescore benchcad` command reproduce 300 fidelity agreements,
  300 `ok` scores and exact IoU 1 for the frozen self-comparisons.
  Verify the new table with `tools/rescore_diff.py`.
- Run the C2 commands from `.github/workflows/fidelity.yml` and verify
  with `tools/check_fidelity_replay.py`. BenchCAD reach is 15,656/17,900
  and CAD-Recode reach is 968/968, with matching oracle digests, zero
  timeouts, zero unclassified rows and zero in-subset `cq_bug` rows.
  Account for agreement changes from 12,824 and 916 respectively.
- Use the eleven-arm replay sequence in `tools/benchcad/README.md`
  with the standalone rotation control. Compare all 720 records by arm
  and ID, account for changes from 297 paired scores and 276 useful
  pairs, and require zero Gym timeouts and matching same-pin digests
  across both architectures. Include a pytest check of the committed
  before/after replay evidence using the 0.13.0 pin replay test as a model.
- Start at four workers, 240 s for BenchCAD fidelity, 30 s for CAD-Recode
  fidelity, 5 s for Vision2Code program and target workers and 60 s for
  C1 and Vision2Code scoring. Any replacement deadline is measured by
  step 2 before the full matrix. Record the justification with the
  timing evidence and amend the deadline ADR if its decision changes.

## Docs to update on completion

- `docs/ARCHITECTURE.md` §The oracle and §The re-scored table,
  `docs/ROADMAP.md` C3, and `AGENTS.md` Current state with verified counts.
- `README.md` and `PROVENANCE.md` where they name the active pin or its
  evidence. Update active fixture READMEs and link the pin report from
  `tools/benchcad/README.md`.
- Link the reduced Luna probe from the deferred idea. Record any new
  upstream finding with its fixture and evidence.

## Open questions

- *Settled* — Keep the existing deadlines and four workers for the full
  replays. The BenchCAD and Terra probes completed on both architectures
  with positive margins and matching same-pin digests. The full
  CAD-Recode replay checks its established 30 s deadline.
  [Two-architecture timing evidence](../reports/arris-0.14.0.md#deadline-probes)
- *Settled* — Compare exact rows before and after the wheel change. The
  restored candidate builds and independent constructions give 282 new
  BenchCAD agreements and two new CAD-Recode agreements. C1 surface and
  reward float changes follow its tighter venturi bounds. Vision2Code
  has 58 payload changes, including three restored builds. The explicit
  Luna section parameter leaves three measures outside ADR-0005.
  [Row evidence](../reports/arris-0.14.0.md#fidelity-replay)
