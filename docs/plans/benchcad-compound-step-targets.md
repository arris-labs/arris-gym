# Plan: benchcad-compound-step-targets

- Started: 2026-12-12
- Milestone: C3, re-scored benchmarks ([roadmap](../ROADMAP.md#c3--re-scored-benchmarks))
- Idea: docs/ideas/benchcad-compound-step-targets.md (absorbed), Q1 A at `c70ba1e`
- **[CI]** During /work seek approval together for the branch and pushes to
  `plan/benchcad-compound-step-targets`, CI and compound replay on that ref,
  diagnostic pushes there and verification reruns. No separate diagnostic ref.

## Goal

Accept verified, separated pieces of one part by default as one checked
target for every caller. Establish placement and preservation on real
BenchCAD exports, count every failure and require equal replay digests on
x86-64 and aarch64 before the change reaches main.

## Non-goals

Assemblies, resolving arbitrary placements, joining touching or overlapping
parts, per-piece rewards, new inference, API spending, cohort expansion,
changes to `cq`, the pinned wheel or existing frozen comparisons.

## Design deltas

- `docs/ARCHITECTURE.md` §§ The sandbox, The re-scored table. Amend
  ADR-0011 and ADR-0032 by a new ADR. Keep one body per target (ADR-0016).
  Keep the call parameters and result schemas of `read_target`, `Sandbox.read_target`,
  `TargetResult`, `rescore`, `RescoreRow` or `Score`. Admission changes which
  pairs reach scoring. Keep the formula, config and reward version (ADR-0021).
- Preserve the single-solid path byte for byte. For several solids require
  proof of one shared coordinate system and exactly one use of each body
  from `StepRead.products`, `Occurrence` and `StepRead.solids` (wheel API).
  Reject ambiguous, repeated, missing or unsupported placements. Keep the
  first kernel refusal in file order with kind, message and entity intact.
  Zero solids and policy failures give `runtime` with a specific reason.
  No partial target. Retain checker, crash and timeout handling.
- Inside the fresh step worker require pairwise `interference` kind `apart`.
  Try `fuse_many` in file order. Verify preservation against the components
  (volume and area sums, weighted centroid, union bounds, piece count and
  cavities). Use closed forms over the known OCCT centroid error (ADR-0016).
  The independent body worker still checks the serialized body in full
  under the original shared deadline. Require a known matching material
  count for new admissions. Never count inner shells as pieces.
- Keep oracle self-comparison targets separate from ADR-0032 upstream
  exports. Render and grade the same frozen bytes. Keep both SHA-256s,
  source, revision, licence and program hash. Use the existing isolated
  upstream jobs and oracle environment. No kernel reads of hostile STEP
  in callers and no library imports from tools.
- Replace count-only expectations in `tests/test_target.py` (zero and
  duplicate), `sandbox/outcome.py` example and `sandbox/_step.py` in the
  admission commit. Update `_sandbox.py`, `_target.py`, `_frame.py` and
  `_zygote.py` descriptions. Keep historical ADRs intact.
- Below, `probe` means `uv run --locked python tools/benchcad/compound_targets.py`
  (new). Add `--extra corpus` to `uv run` for capture. Use
  `F=tests/fixtures/benchcad-compound-targets` and
  `R=.scratch/compound-targets`. Separate timings and machine details from
  canonical rows. Keep only the attributed excerpt and evidence in git.
  Follow ADR-0032 for export limits. Keep the library default deadline at
  5 s and use a single replay worker for both timing and comparison.
- `probe geometry --out FILE` regenerates the canonical observations from
  the frozen STEP controls and constructed cases using isolated workers.
- `probe replay --bundle DIR --out DIR` checks the frozen exports and
  reports preflight, eligibility and separate timings. Repeat `--stem ID`
  to time a subset. Pass `--target-timeout SECONDS` to set the positive,
  finite deadline shared by the step and body workers for each target.
  The diagnostics record the effective deadline alongside wall times.

## Steps

**[1]** routine, mechanical tests. **[2]** careful geometry or semantics
within a design. **[3]** unproven algorithm, isolation or semantic decision.
Grade determines tier per `.agents/tiers.md`.

- [x] Step 1 **[3]** — Prove upstream preservation with isolated export,
  render and grade controls. Trace pieces at both mesh inputs. Compare
  two separated unequal boxes with each piece omitted in turn and a
  translated occurrence. Check world bounds before normalization and
  missing-piece penalties. Include a real ball knob and hinge. Freeze
  inputs and numeric evidence in `$F/controls`. Test with the pinned
  checkout per `tools/benchcad/README.md`. A self-score alone proves little.
- [x] Step 2 **[3]** — Prove the wheel's placement and separation rules
  inside isolated workers on the controls. Test reordered pieces, nesting,
  reuse, refused placement, contact, overlap, disjoint pieces with overlapping bounds
  and a sealed cavity. Round-trip one combined body through the body worker.
  Record product trees, measures and any calibrated tolerances in
  `$F/geometry.json`. Reduce discrepancies to strict regression fixtures.
- [x] Step 3 **[2]** — Add `probe capture`. Join the pinned C2 BenchCAD
  programs, oracle reports and fidelity rows by stem and program hash.
  Freeze upstream exports and step 1 diagnostics per ID including failures.
  Test duplicate, missing, mismatched and corrupt inputs and a failed export
  followed by a success. Check saved bytes against both hashes.
- [x] Step 4 **[2] [conductor-run]** — Run `probe capture --upstream
  .scratch/benchcad-upstream --out "$R"`. Commit the frozen exports,
  attribution and manifest under `$F`. Test 827 unique IDs in 13 families
  from 17,568 oracle successes, 674 fidelity agreements. Report failures
  separately from missing evidence. Stop admission if preservation fails.
- [x] Step 5 **[3]** — Record the placement, validation, failure precedence
  and preflight rules in the ADR and index. Check each rule against
  steps 1–4, including a rejected control and a real eligible export.
  Keep strict admission if the evidence requires benchmark metadata or
  cannot establish geometry. Record the blocker and revisit scope.
- [x] Step 6 **[3]** — Apply the ADR in the sandbox on the plan branch.
  Test both public entry points, the controls, mixed refusal, unknown
  counts, invalid frames, worker loss and recovery. Add Hypothesis tests
  for generated separated boxes and arbitrary STEP text. Update docstrings,
  count messages and `CHANGELOG.md` Unreleased in this commit.
- [x] Step 7 **[2]** — Add offline `probe replay` and all-ID preflight
  reporting. Emit an eligibility list that excludes failed export, target,
  render or upstream grade checks and missing mesh evidence (ADR-0048).
  Test a cohort with missing export, rejected target, failed render and
  failed upstream grade with no dispatch, no invented grades and no failed
  ID in paired means (ADR-0034).
  Report counts over all selected IDs, including failures before inference.
  Keep existing manifests intact. No changes to paid dispatch.
  Test `rescore` stage precedence, reward and omission controls below.
- [x] Step 8 **[2] [conductor-run]** — Run `probe replay --bundle "$F"
  --out "$R/replay"`. Pin family and outcome counts, body hashes, target
  statuses, measures and canonical digest in `$F/replay.json`. Test totals
  and deliberate row corruption. Identify slow cases for CI timing.
- [ ] Step 9 **[3] [CI]** — Calibrate the benchmark replay deadline on the
  plan ref with one worker per CI architecture. Measure slow cases from
  every observed timeout family and representative borderline cases with
  a 600 s probe deadline. The local `worm_screw_016605_s20260505` probe
  took 139.4 s, which leaves little margin under a 180 s deadline on a slower
  machine. Use the measured completions on both architectures
  to choose a replay deadline with headroom. Investigate any case still
  reaching the probe deadline before choosing the replay setting. Re-run
  all 827 IDs, regenerate the frozen replay, and require equality of every
  row and the digest on both architectures against the regenerated pin.
  Record runs, machine data, timing, failures, deadline and equal digests
  in `docs/reports/benchcad-compound-step-targets.md`. Compare C1 CI results
  against the existing single-solid pin. Resolve any divergence before landing.
  Progress at `411c77c`: C1 passed on both architectures. Both full compound
  replays verified 827 exports and failed the pinned digest comparison.
  Progress at `b7dc2d7`: the 600 s timing probe finished with equal digests.
  A local full probe found two slower worm screw targets. ADR-0049 sets
  1,800 s per target with one replay worker. The completed 600 s local
  probe supplies the candidate pin. Verify it against the full 1,800 s
  local replay, then verify the two slowest targets on both architectures
  before the calibrated full CI replay.
  [CI runs and diagnosis](../reports/benchcad-compound-step-targets.md)

## Acceptance

- `tools/gate.sh` including target, rescore, preflight and property tests.
  Two unit cubes at [0,1] and [3,4] along x with y,z in [0,1] give
  `ok`, two pieces, volume 2, area 12, centroid (2,0.5,0.5).
  At the arris 0.14.0 pin exact-route IoU is 1 for both and
  `0.49999999999999994` for either omission. The strict regression asserts
  the closed form 0.5. The cavity control has two pieces and three shells.
  Duplicate boxes give `runtime` and no body.
  A valid candidate against a rejected target gets `target`, reward −1.
  A failed candidate still gets `program` when the target fails too.
- The calibrated replay reproduces on both machines against the regenerated
  pin with all 827 IDs, at least one real compound admitted, no unexplained
  loss of pieces and matching digests.
  C1 retains 300 exact IoUs of 1 and `tests/fixtures/c1/rescore.json` digest.

## Docs to update on completion

- Architecture sections above, `GLOSSARY.md` Target and Step worker,
  `docs/ROADMAP.md` C3, `AGENTS.md` current state, `tools/benchcad/README.md`
  replay commands and fixture README with provenance and limits.

## Open questions

- Settled, benchmark replay deadline: full replays at the default changed 33 local
  `ok` targets to `timeout` on CI x86-64 and 28 on aarch64. Deadlines
  expired in both worker types. The pair check dominates the sampled
  impellers and gears. The human approved calibrating a longer deadline
  for this benchmark's replay and regenerating its pin. Keep the geometry
  checks, one worker, both worker stages under one deadline, and every row.
  Keep the original default-deadline regression and the library's 5 s default.
  [Timing regression](../../tests/fixtures/regression/compound-impeller-check-deadline/) ·
  [CI evidence](../reports/benchcad-compound-step-targets.md)
- Settled, omission IoU: the human approved accepting the pinned
  exact-route result for both one-cube omissions while keeping the
  strict regression against the closed form.
  [Omission regression](../../tests/fixtures/regression/compound-omission-iou/)
- Settled, C2 capture: all 827 exports are frozen. The ordinary upstream
  render fails for seven IDs before complete mesh evidence, and the grade
  returns zero. Retain all seven in preflight and exclude them from
  BenchCAD model dispatch. The existing face triangulations establish
  triangle attribution for the two worm screws whose pieces remesh
  differently. See [capture evidence](../../tests/fixtures/benchcad-compound-targets/README.md#frozen-c2-cohort).
- Settled, placement and preflight: one identity root and unique product
  and solid uses establish a shared frame. Descendant placements accept
  identity and translations, which the wheel already applies. The Gridfinity
  export passes the geometry checks and upstream self-grade from its
  frozen bytes. All 184 upstream failures stay in preflight and outside
  dispatch eligibility. [ADR-0048](../adr/0048-admit-verified-compound-step-targets.md)
- Settled, preservation: compare the component sums, weighted centroid,
  padded union bounds, and exact material and shell counts with both the
  combined body and its independent readback. The strict relative factor
  is `1e-12`, with a unit floor on coordinates. The hollow tube volume
  discrepancy appears before serialization and stays a rejected target
  with a strict regression. [ADR-0048](../adr/0048-admit-verified-compound-step-targets.md)
