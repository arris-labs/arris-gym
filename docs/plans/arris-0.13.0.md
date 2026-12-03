# Plan for arris 0.13.0

- Started 2026-12-03.
- Milestone C3 re-scored benchmarks. [Roadmap](../ROADMAP.md#c3--re-scored-benchmarks)
- Requested as `$plan arris-0.13.0`. This is the wheel prerequisite for
  [Solid.scale](solid-scale.md), from Option A accepted in `5cd081c`.
- CI refs `plan/arris-0.13.0-timing` for probes and `plan/arris-0.13.0`
  for verification. Run both Linux architectures for the probes, then
  the C1 gate and replay, C2 fidelity and Vision2Code matrices together.
  Rerun affected matrices together after a fix.

## Goal

Pin the published arris 0.13.0 wheel and establish a verified baseline for
the existing `cq` subset before admitting `Solid.scale`. Re-run C1 fidelity
and scoring, both C2 corpora and all 720 frozen Vision2Code arm records.
Explain kernel-driven changes against arris 0.12.0 and match the new
digests on x86-64 and aarch64. [Release](https://github.com/arris-labs/arris/releases/tag/v0.13.0) · [Wheels](https://pypi.org/project/arris/0.13.0/)

## Non-goals

`cq` API forms from `solid-scale`, kernel implementation, NumPy or reward
tuning, fresh corpus oracle reports, new predictions and upstream grading.

## Design deltas

- Use the staged exact pin in `pyproject.toml` and `uv.lock`, and regenerate
  `docs/ARRIS_API.md` from the published wheel. The binding is
  `Model.scale_body(body: Body, factor: float, *, cancel: Cancel | None = None,
  budget: int | None = None) -> _Made`. The pin is recorded in `versions.arris`
  under ADR-0021. Reward version 1 applies. The changes to Gym are limited
  to the dependency, its generated reference and the measured evidence.
- Use the pre-pin revision and val replay at `bdb8a5c4` as the 0.12.0 controls.
  Keep the original program hashes, pinned oracle reports, frozen STEP,
  upstream grades and licences. Compare full per-row payloads by stem for
  C1/C2 and by arm, official record ID and program hash for Vision2Code.
  Count version-only changes separately when explaining deltas. Validate
  canonical digests with their recorded versions on the new pin. Trace
  status, refusal, measures, body and score changes to the release series
  or a reduced fixture. [Kernel changelog](https://github.com/arris-labs/arris/blob/v0.13.0/CHANGELOG.md) · [Val evidence](../reports/benchcad-vision2code-workplane-val.md#cross-architecture-verification)
- Check the release's sprocket chamfer fix on
  `double_simplex_sprocket_006913_s20260505` and the retainer plate repair
  on `regression/cq-retainer-plate-arc-loop-intersection`. Track typed
  refusals verbatim. Validate lifted strict xfails against their desired
  assertions and check stale verdicts with ADR-0005/0006 evidence. Reuse
  closed forms within their verified scope, including the sprocket's
  independent measures when the oracle's chamfer measures differ.
  [Sprocket evidence](../../../arris/tests/fixtures/blend/benchcad-sprocket-point-contact/README.md)
- Refresh the canonical C1/C2 reports and their offline assertions together.
  Keep the val record as historical evidence. If a live val assertion
  changes on 0.13.0, give it a versioned expectation supported by the new
  run. Use the same-pin Vision2Code record for the later scale comparison.

## Steps

**[1]** routine with mechanical checks. **[2]** careful within an established
design. **[3]** unproven semantics or algorithm. Grades select tiers in
`.agents/tiers.md`.

- [x] Step 1 **[2]** Verify the locked wheel and API generation. Exercise
  native scale and `Model.tight_bounds` on the placed box in a program worker,
  and run the retainer and related cut/union regressions against the new
  wheel. Inspect changed failures and lift verified strict xfails. Commit
  the pin, API reference, fixture updates and Unreleased bullet with a green
  `tools/gate.sh`.
- [x] Step 2 **[2] [CI] [conductor-run]** Probe the named slow BenchCAD
  slice and score cases on both architectures at four workers before the
  full matrices. Run only the probe workload and gate on the diagnostic ref.
  Use the full C2 oracle and verdict inputs with `--slice`, including a verdict
  on an unselected stem. Adapt `tools/rescore_timing_probe.py` to compare with
  a same-pin one-worker reference, and use the frozen matched Terra
  bundle to check Vision2Code `--record-id` and four-way score contention.
  Record timings, statuses and deadline margins with the pin report.
- [x] Step 3 **[2] [conductor-run]** Replay C1 fidelity with `tools/cq_slice.py`
  and C2 with `tools/cq_corpus.py --replay-oracle-rows`. Start with the
  existing C2 verdict files from `fidelity.yml`. Review changed rows, resolve
  stale verdicts and reduce new disagreements with `inspect`. Commit the
  canonical fidelity tables, reach and arris reports and their offline checks.
- [x] Step 4 **[2] [conductor-run]** Run C1 rescore and the 11-arm Vision2Code
  replay in Acceptance. Diff C1 with `tools/rescore_diff.py` and join all
  Vision2Code rows to the val control. Commit C1 `rescore.json` and `.md` and
  `tests/fixtures/benchcad-vision2code/arris-0.13.0/replay.json` with per-arm
  input hashes, digests, changed rows and blocker counts. Test the frozen
  inputs and verify both artifact roots. Summarize changes in
  `docs/reports/arris-0.13.0.md`.
- [x] Step 5 **[2] [CI] [conductor-run]** Reproduce the committed evidence at
  one revision on x86-64 and aarch64. Use `ci.yml`, `fidelity.yml` and the
  Vision2Code workflow from `bdb8a5c4`. Include C1 fidelity beside C1 rescore.
  Record matching digests, CI machine settings, wall times and artifact links
  in the report. Remove plan-only CI wiring at retirement.

## Acceptance

- `uv sync --locked`, `uv run --locked python tools/gen_arris_api.py --check`
  and `tools/gate.sh` pass. The native `2 × 4 × 6` box centered at `(5,-3,2)`
  scaled by 2 returns `ok`, volume 384, area 352, centroid `(10,-6,4)` and
  tight bounds `(8,-10,-2)` to `(12,-2,10)`. The sprocket builds one solid
  matching the independent volume `48864.34385134689` and area
  `15467.47575808866` within the cited limits. The 24 previously
  checker-failing retainer-cap rows agree with the pinned oracle.
- Use four workers. Start with the ADR-0030 C2 deadlines (BenchCAD 240 s,
  CAD-Recode 30 s) and the ADR-0031 60 s score deadline for C1 and Vision2Code.
  Probe `double_simplex_sprocket_011623_s20260505`, the fixed sprocket and
  `lobed_knob_006797_s20260505`. Any replacement deadline is measured by
  step 2 and recorded with its evidence.
- Run `tools/cq_slice.py --workers 4 --out-dir DIR` in the locked `[corpus]`
  environment. Require 300 agreements against the committed C1 oracle.
  `arris-gym rescore benchcad --workers 4 --score-timeout 60 --out DIR`
  uses the frozen C1 STEP targets. Require 300 `ok` rows and zero timeouts.
  Use fresh output directories to compare tables, digests, rewards and IoU routes.
- Run the C2 commands in the [BenchCAD](../../tests/fixtures/c2/benchcad/README.md#the-table)
  and [CAD-Recode](../../tests/fixtures/c2/cadrecode/README.md#the-table)
  fixture READMEs with fresh work directories. `tools/check_fidelity_replay.py`
  verifies the new reference tables and byte-identical uncompressed oracle
  reports. Reach has the same 15,656 BenchCAD and 968 CAD-Recode stems, with
  zero timeouts, unclassified rows and in-subset `cq_bug` rows.
- Run the [11-arm Vision2Code replay](../../tools/benchcad/README.md#translation-replay).
  Require 720 arm records, 310 upstream scores and zero Gym timeouts. Report
  paired scores and useful pairs against 250 and 232, including every gain
  and loss. Verify and report the first blockers on the 14 records named by
  the scale plan. Both CI architectures match every new Gym and comparison
  digest. [Control](../reports/benchcad-vision2code-workplane-val.md)

## Docs to update on completion

- Update `docs/ARCHITECTURE.md` §The oracle and §The re-scored table with
  the versioned measurements, `docs/ROADMAP.md` C3 and `AGENTS.md` current
  state. Record resolved findings in `docs/BACKLOG.md` and date the `README.md`
  fidelity figures. Keep the C2 closure numbers with their original pin.
- Update the C1/C2 fixture READMEs and `tools/benchcad/README.md` replay
  instructions. Link the reviewed same-pin report from the scale plan.

## Open questions

- *Settled (step 2):* The named probes completed with margin at the existing
  BenchCAD execution and scoring deadlines on both architectures. The
  [pin report](../reports/arris-0.13.0.md#deadline-probes) records the margins.
- *Settled (step 3):* The 24 repaired retainer caps agree without verdicts.
  Independent measures support five new BenchCAD `occt_wrong` verdicts and
  four `arris_bug` verdicts for loose collar bounds. Three CAD-Recode builds
  need `occt_wrong` verdicts supported by boundary integration. The
  [pin report](../reports/arris-0.13.0.md#fidelity-replay) records the cases
  and evidence against the frozen oracle rows.
- *Settled (step 4):* All frozen inputs are identical. Pair membership is
  unchanged at 250 paired scores and 232 useful pairs. One matched Terra
  row moves from sampled to exact IoU. The other 719 rows change only in
  software versions. The 14 scale records keep their first blockers.
  [Pin report](../reports/arris-0.13.0.md#vision2code-replay)
- *Settled (step 5):* The human authorized both plan refs and their CI
  runs, including reruns for fixes. All twelve verification jobs passed
  on one revision. The replays on both architectures match the committed
  evidence. [Pin report](../reports/arris-0.13.0.md#cross-architecture-verification)
