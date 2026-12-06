# Plan for one-tool `cq.Solid.cut`

- Started: 2026-12-05
- Milestone: C3 re-scored benchmarks. [Roadmap](../ROADMAP.md#c3--re-scored-benchmarks)
- Idea: `docs/ideas/solid-cut.md` (absorbed). The parking decision is in
  `7ce527e`. The subsequent `$plan it` reopens the idea. The earlier
  Workplane probes are in `ded19a2`.
- CI ref `plan/solid-cut`. Group Vision2Code, the C1 gate, fidelity and
  rescore, and C2 fidelity on x86-64 and aarch64. Use the same ref for
  targeted timing and reruns.

## Goal

Replay the two frozen Matched Luna knobs that stop at `Solid.cut(Solid)`.
Admit the binary form if the terminal cut agrees with the locked oracle
and reaches paired scoring. Evaluate the second knob's `Solid.clean()`
against the oracle and admit it if the pinned wheel supports the measured
behavior and that knob reaches paired scoring. Record each row's outcome
and first remaining blocker. Both frozen upstream grades have voxel IoU of
zero, so the two rows can add paired scores while useful pairs stay at 274.

## Non-goals

Additional Boolean arities or keywords, a kernel upgrade or topology
rewriter, `Solid.makeLoft`, new captures, and upstream regrading.

## Design deltas

- Extend ADR-0045 and Architecture §Dialects with
  `Solid.cut(self, first: Solid, /) -> Solid` alongside
  `Solid.cut(self, first: Solid, second: Solid, /) -> Solid`.
  Declare one and two tools in runtime and census reach (ADR-0012).
  The pinned `arris.build.Solid.cut` dispatches them through `Model.cut`
  and `Model.cut_many` respectively. Reuse standalone result handling for
  frozen operands, tight result bounds and ordered seam records. A split
  returns a compound under ADR-0016. Keep kernel refusals verbatim and
  check unsupported kinds, arities and keywords at the form boundary.
  [Wheel API](../ARRIS_API.md#solid) ·
  [Current contract](../adr/0045-cq-solid-cones-revolve-a-world-space-profile.md#amendment-2026-12-05--standalone-booleans)
- If supported by the probe, document `Solid.clean(self, /) -> Solid`
  in an ADR extending ADR-0040. Measure whether preserving the body bytes,
  topology, bounds and seam records with unified edge selection meets the
  oracle behavior. A cleaned value entering `Workplane(obj=solid)` must
  carry the measured selection behavior under ADR-0042. Measure split
  boundaries, the original branch, and behavior after a placement copy or
  a new Boolean result. Declare the zero-argument form and keep `Solid`
  through cleanup in the census. Scope the public claim to behavior that
  the controls establish. If it needs a kernel capability, keep the form
  deferred and document the failing control.
  [Workplane cleanup decision](../adr/0040-cq-workplane-clean-unifies-selection-on-the-current-solid.md)
- Migrate the live `a.cut(b)` refusal in
  `tests/test_cq_solid.py::test_standalone_boolean_forms_refuse_unadmitted_arguments`,
  the `Solid.cut(call)` and `.fuse(s).cut(s)` checks in `tests/test_reach.py`,
  and the Luna replay in `tests/test_benchcad_cq_solid_replay.py` with the
  binary lift. Move the live `a.clean()` refusal in the same standalone
  forms property with any cleanup lift. Preserve the C1 historical subset
  in `tests/fixture_cases.py` and the archived `solid-fuse/replay.json`
  and `test_benchcad_solid_fuse_replay.py` blocker checks as controls.
- Keep the oracle in its locked worker and `cq` over arris. Architecture
  §§The census and The re-scored table record any admitted forms and
  replay deltas. ADR-0021 keeps reward version 1 for the new bodies.

## Steps

**[1]** routine with an established design and mechanical checks.
**[2]** careful with numeric, geometric or semantic checks.
**[3]** unproven with semantics or an algorithm to establish.
Grades select tiers in `.agents/tiers.md`.

- [x] Step 1 **[3]** Materialize the frozen Matched Luna bundle with
  `vision2code.py prepare-matched --include-api-arms`. Verify both program
  and target hashes against the archived grades and run `vision2code.py
  replay --record-id` for each baseline. Use transient native calls inside
  the Gym worker and `uv run --locked python tools/oracle_run.py --out
  <oracle.jsonl> <programs>` to compare binary cuts, terminal cleanup and
  downstream selectors against the locked oracle. Use the inspect skill.
  Record constructed controls, prefix/final outcomes and scores under
  `tests/fixtures/solid-cut/`. Shrink new disagreements to strict regression
  fixtures. Settle scope here. If the binary cut fails its acceptance,
  record the deferral and remove the lift and replay steps.
- [x] Step 2 **[2]** Add the binary cut and its ADR-0045 amendment, public
  docstring, closed-form and oracle fixtures, Hypothesis and reach
  checks. Migrate the live binary refusal and replay expectations with the
  form, then update Architecture and the Unreleased changelog.
- [x] Step 3 **[2]** If step 1 establishes cleanup semantics, record the
  decision in an ADR, add the form with its public docstring, and land the
  measured selector controls, branch and wrapper fixtures, and Hypothesis
  checks. Migrate the live cleanup refusal and update the live Luna replay,
  Architecture and the Unreleased changelog. Otherwise record the blocker
  in the probe evidence and keep the scope at cut.
- [x] Step 4 **[2] [conductor-run]** Run the 11-arm offline sequence at the
  C3 deadlines. Use `tools/benchcad/timing.py <bundle> --record-id <id>` on
  the two knobs. Record digests, statuses, pairs, timing margins and residual
  blockers against the solid-fuse control in
  `tests/fixtures/benchcad-vision2code/solid-cut/replay.json`, its offline
  test and `docs/reports/benchcad-vision2code-solid-cut.md`. Prepare the
  branch-scoped Vision2Code and C1 fidelity jobs for step 5.
- [x] Step 5 **[2] [CI] [conductor-run]** Run and verify the matrices in
  Acceptance. Time a close deadline on both architectures with four workers
  before the full matrix. Record run links and artifact digests in the report.

## Acceptance

- Probe `lobed_knob_002911_s20260505` through its terminal cut and
  `lobed_knob_008970_s20260505` through both cut and cleanup. Record checked
  body measures, solid counts, body hashes and scores at each applicable
  stage. Compare under ADR-0005 and ADR-0016. Include a radius-1 through-bore
  in a 4 × 4 × 4 box (volume `64 − 4π`, genus 1), a centred 2 × 4 × 4 slab
  splitting a 6 × 2 × 2 box (two solids, total volume 16), a disjoint tool
  and complete removal. Use step 1's measured outcomes for boundary cases.
  For cleanup, compare the ADR-0040 split-side chamfer and joined-rim
  controls after wrapping a cleaned solid. Run `uv run --locked pytest
  tests/test_cq_solid.py tests/test_reach.py tests/test_regression.py`
  and `tools/gate.sh` for admitted forms.
- The [11-arm offline sequence](../../tools/benchcad/README.md#translation-replay)
  uses four workers, 5 s program and target deadlines and a 60 s scoring
  deadline. Keep 720 records, 310 upstream scores, all frozen input hashes,
  274 useful pairs and zero Gym timeouts. Require 293 paired scores for the
  cut lift or 294 if both forms land. Explain each Gym row that changes
  relative to the solid-fuse control. Match local and CI Gym and comparison
  digests for every arm on both architectures.
- On the lift path reproduce C1's 300 fidelity agreements and 300 `ok`
  rescores with exact IoU 1. Replay C2 against committed oracle reports with
  `tools/cq_corpus.py --replay-oracle-rows`, a 240 s BenchCAD deadline and
  a 30 s CAD-Recode deadline. Match the control digests and reach of
  15,656/17,900 and 968/968 on both architectures, with zero timeouts,
  unclassified rows and in-subset `cq_bug` rows.
  [C1 commands](../../tests/fixtures/c1/README.md) ·
  [Control digests](../reports/benchcad-vision2code-solid-fuse.md#verification-after-retirement-review)

## Docs to update on completion

- ADR index for any new ADR, Architecture §§Dialects, The census and The
  re-scored table, Unreleased changelog, and `PROVENANCE.md` for any
  CadQuery behavior taken from source. Update the glossary's **Receiver**
  if cleanup lands.
- Record the measured outcomes and next blocker in the replay report,
  tools README, C3 roadmap and `AGENTS.md`. Keep a deferred cleanup form
  in the backlog when the cut lands without it.

## Open questions

- **Settled in step 1.** Binary cuts agree with the oracle and reach paired
  scoring on the terminal-cut knob. Complete removal keeps the kernel's
  `OpDegenerateError`. The empty oracle compound exposes a worker reporting
  regression.
- **Settled in step 1.** Admit `Solid.clean()` with ADR-0040's unified
  selection on the current solid. The second knob keeps identical body
  bytes, oracle STEP hash and score through cleanup. Cleaned values keep
  selection when wrapped and after standalone translation or scaling. New
  Boolean results use ordinary selection. Physical face merging, joined
  boundary blends and the oracle's retention of a merged side through a
  cut remain strict regressions. [Probe evidence](../../tests/fixtures/solid-cut/)
