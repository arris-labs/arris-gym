# Plan — bump-arris-0-15

- Started 2026-12-22
- Milestone [C4](../ROADMAP.md#c4--editability-and-b-rep-reconstruction), with C1–C3 replay controls
- Idea: docs/ideas/bump-arris-0-15.md (absorbed). [Accepted A/A](https://github.com/arris-labs/arris-gym/blob/6b4ef678/docs/ideas/bump-arris-0-15.md#decision)
- CI ref `plan/bump-arris-0-15`, including diagnostics. Seek approval for the probe
  push and both native timing runs together, then the candidate push,
  gate, all replays and any needed reruns together. Keep main on 0.14.0
  until the candidate passes. No separate diagnostic ref anticipated.

## Goal

Pin the published arris 0.15.0 wheel, account for changes from 0.14.0 and
reproduce every frozen replay on x86-64 and aarch64. Measure world trim
images for vertical cylinders and two-bore plates after checked readback
while preserving grading version 2 and its five attempts.

## Non-goals

No family admission, new proof, editability work, new `cq` forms, reward
changes, new captures, paid calls or release. Leave grader acceptance open.

## Design deltas

- Architecture §Determinism and §The reward follow ADR-0021. Change
  `versions.arris` only among dependency pins. Keep NumPy 2.3.4 and reward
  version 1. No public type, public function parameters or module boundary changes.
- §The oracle and §The re-scored table keep ADR-0005 tolerances, ADR-0030
  oracle reports, ADR-0048 target checks and all frozen programs, STEP
  inputs, clouds, predictions, upstream outcomes, licences and failures.
  Recompute derived results. Preserve historical reports with their pins.
- §Reconstruction description and §Reconstruction grading retain ADRs
  0060–0062. Test [world trim images](../../GLOSSARY.md#programs-and-outcomes)
  only in the isolated readback probe. [Arris ADR-0152](../../../arris/docs/adr/0152-decode-cardinal-cylinder-trims.md)
  and [0153](../../../arris/docs/adr/0153-certify-cardinal-plate-trims.md)
  define per-face evidence. Gym still owes a proof across regions.
  No new ADR for the pin and no design question closed.
- [Control at cb5d9f9e](../../tests/fixtures/reconstruction/README.md#grade-verification)
  ran `uv sync --locked` and `tools/gate.sh` on both Ubuntu 24.04 CPUs,
  CPython 3.12.3, arris 0.14.0 and NumPy 2.3.4. All three pins matched,
  with four undecided and one syntax failure (0/5). Fresh measurements
  required throughout. Record commands, revisions, environments, timings,
  row changes, digest pairs and artifact links in `docs/reports/arris-0.15.0.md`.

## Steps

**[1]** routine, mechanical checks. **[2]** careful, numeric, geometric or
semantic work within a design. **[3]** unproven, correctness to establish.
Grades are tiers under `.agents/tiers.md`.

- [x] Step 1 **[2]** **[conductor-run]** — Compare published wheel stubs with `docs/ARRIS_API.md`
  and Gym uses. In an isolated candidate environment run both pins through
  `tests/test_target.py`, `tests/test_benchcad_compound_replay.py` and
  `tests/describe`. Report the hollow tube volume residual, both unit-cube
  omissions (expected IoU 0.5), retry diagnostic drift and trim query
  feasibility. Use the frozen retry programs via `run` for the drift check.
- [x] Step 2 **[2]** **[CI]** **[conductor-run]** — On the plan ref test
  the candidate wheel override with the timing selections below. Record
  margins and compare selected rows on both CPUs before full runs.
  Measure any replacement limits here and amend affected deadline ADRs.
- [x] Step 3 **[2]** **[conductor-run]** — In a temporary candidate tree
  replay C1 and both C2 corpora. Commit the report's per-class changes,
  independent checks and reduced regressions with assertions valid on the
  current pin. Keep candidate tables for step 5. Verify the canonical
  tables with the fidelity and rescore checks below.
- [x] Step 4 **[2]** **[conductor-run]** — Replay C3 locally against those
  tables in the candidate tree. Commit the eleven-arm before/after evidence and a pytest check
  modelled on `tests/test_benchcad_arris_0_14_0_replay.py`. Report all
  C3 deltas by ID. Test the retry baseline against the corresponding
  pin in `tools/benchcad/_retry_baseline.py`, including a tampered digest.
  Preserve captured feedback and strict diagnostic checks (ADR-0057).
  If diagnostics move, report the exact divergence and block adoption
  until the frozen history and new scores can be verified independently.
- [x] Step 5 **[2]** **[conductor-run]** — Land the exact pin, lock,
  generated API, verified active expectations across C1–C4 and consumer
  changelog together. Lift only proved strict failures. Recheck disputed
  targets against the new C2 rows. Run the locked gate and verify local
  replay outputs against committed pins. Include plan-ref triggers for
  missing replay jobs and retain existing timing prerequisites.
- [x] Step 6 **[2]** — Extend `tests/describe/readback_probe.py` and
  `test_grader_evidence.py` with the trim controls below. Run
  `uv run --locked pytest -q tests/describe`. Record the per-body findings
  alongside the three C4 digests. Keep raw chart counterexamples.
- [x] Step 7 **[2]** **[CI]** **[conductor-run]** — Verify the gate and
  full matrix at one candidate SHA on both architectures. Compare downloaded
  canonical rows and digests with local evidence. Record job links and
  hashes. Resolve discrepancies and repeat affected checks before merge.

## Acceptance

- `uv sync --locked` and `tools/gate.sh` pass including generated API,
  pytest and Hypothesis. Separate version-only changes from statuses,
  refusal details, measures, body hashes, verdicts and score terms.
  Trace material differences to the [kernel changes](https://github.com/arris-labs/arris/blob/v0.15.0/CHANGELOG.md)
  and independent controls. Reduce each new failure before accepting pins.
  Require matching same-pin digests, every input counted and zero Gym
  timeouts. Unexplained changes or divergence block adoption.
- Use four workers for C1, C2 and Vision2Code. Repeat the [sprocket,
  C1 lobed knob and matched Terra probes](../reports/arris-0.14.0.md#deadline-probes)
  with full oracle reports and an unselected verdict for
  `double_simplex_sprocket_009154_s20260505` on the C2 slice.
  C1 program/score limits start at 15/60 s, Vision2Code program/target/score
  at 5/5/60 s and BenchCAD/CAD-Recode fidelity at 240/30 s.
- `tests/test_c1_slice.py`, `tests/test_c1_targets.py` and `ci.yml`'s
  `arris-gym rescore benchcad` give 300 agreements and 300 `ok` exact
  self-IoUs of 1. Compare via `tools/rescore_diff.py`.
- Run `fidelity.yml` including `tools/check_fidelity_replay.py`. Require
  reach 15,656/17,900 and 968/968, zero unclassified and zero in-subset
  `cq_bug`. Explain movement from 13,106 and 918 agreements respectively.
- [Eleven arms](../../tools/benchcad/README.md#translation-replay) cover
  720 records, 310 upstream-scored. Compare against 300 paired and 278
  useful pairs. [Replay retries](../../tests/fixtures/benchcad-vision2code/retries/README.md#retry-grades-and-replay)
  offline for 317 attempts and 300 tasks at each budget 0–3.
- Use the timing and replay commands in `.github/workflows/` below with
  one worker, including the worm screws, stem 262, SFT 560 and ADR-0059
  Manifold controls. Limits in seconds follow ADRs 0049, 0052, 0055 and
  0059 in target/program/alignment/score order.

  | Workflow | Frozen rows | Initial limits |
  | --- | ---: | --- |
  | benchcad-compound-targets.yml | 827 | 1800 |
  | cadrecode-references.yml | 968 | 10 |
  | cadrecode-model.yml | 968 | 10/5/5/30 |
  | cadrille-replay.yml | 968 per SFT and RL | 10/10/5/30 |

- C4 reproduces three distinct descriptions, four outcomes (3 ok, 1 syntax)
  and five attempts (four undecided, one syntax), with zero readback,
  native write or worker failures.
  Build via `run`, read in fresh models and require Full with zero unchecked.
  Check `Model.world_trim_images` on original, turned-seam, angular and axial
  split cylinders, plate-4001, plate-4002 and plate-split-bore. Compare
  directed uses against construction including both seam uses, z = 1 join
  and exact spatial bore centers. Exercise an unsupported body and retain
  entity and reason for incomplete evidence. No trim result changes credit.

## Docs to update on completion

- Architecture sections above, roadmap C4, AGENTS current state, README,
  PROVENANCE, active fixture and tool READMEs and the pin report.
- Reconcile compound and trim findings in BACKLOG. Keep the agreed glossary
  entry. Record any remaining proof gaps separately from wheel limitations.

## Open questions

- *Settled* in step 2. Keep the existing deadlines. Both native runners
  completed the selected probes with positive margins and matching canonical
  rows. The [report](../reports/arris-0.15.0.md#deadline-probes) records the margins.
- *Settled* in step 5. Use the existing target policy. The replay report
  records the changed admitted targets, the independent checks on disputed
  CAD-Recode targets and the typed outcomes of the former torsion-spring crashes.
- *Settled* in step 7. Use the existing single-group cap in native x86-64
  CI to avoid worker timeouts observed with concurrent gate groups.
  All native jobs passed on `2ccfa38b`, and the
  [verification report](../reports/arris-0.15.0.md#cross-architecture-verification)
  records the matching replay artifacts.
