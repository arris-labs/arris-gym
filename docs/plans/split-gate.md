# Plan: split-gate

- Started: 2026-12-15
- Milestone: C3 tooling ([roadmap](../ROADMAP.md#c3--re-scored-benchmarks))
- Idea: docs/ideas/split-gate.md (absorbed), decisions A/A at `735c1908`
- **[CI]** Use `plan/split-gate`. Seek approval together for pushes covering
  comparison and final CI, diagnostic fixes on that same ref and verification
  reruns of both matrices. No separate diagnostic ref.

## Goal

Keep one offline gate for pre-commit and CI. Run fixed groups of non-oracle
pytest modules concurrently, with every check required. Demonstrate repeated
improvement in full green gate time on x86-64 and aarch64 with identical
per-test outcomes and unchanged digest checks on each.

## Non-goals

No dynamic test scheduling, affected-file filtering, cached successes, CI-only
deferral or one-minute completion target. Keep the prose exemption, corpus
workflows (ADR-0030), worker isolation (ADRs 0001, 0002, 0004 and 0013),
replay settings (including ADR-0049), timeouts and strict xfails intact.
No package, dependency, API, reward, glossary or architecture changes.

## Design deltas

- [ADR-0056](../adr/0056-split-the-offline-gate-into-fixed-pytest-groups.md)
  records the split required by `.agents/rules/git.md`.
  At `4124ca99` the local x86-64 gate took 3 s through decoder mypy,
  910 s in pytest and 78 s in offline oracle pytest. Five compound calls
  took 280.16 s including a 149.70 s worm screw. Reproduce the profile
  with `PYTEST_ADDOPTS=--durations=15 tools/gate.sh` on that revision.
- Keep the 14 preceding stages serial. Replace only the `pytest` stage
  in `tools/gate.sh`. Keep `oracle and not external` afterwards, executed
  with the synced oracle on x86-64 CI and collected on aarch64. Continue
  after red stages and retain the final failure summary and exit status.
- Derive the reference node IDs from complete pytest collection under
  `-m 'not oracle'` with the repository config. Match IDs exactly, including
  parameters. Keep whole modules together in collection order within each
  group. Give `tests/test_benchcad_compound_replay.py` its own group.
  Commit fixed assignments measured by step 3. Unlisted modules always
  enter a default group. Never use live timings to change membership.
- Load `tools/gate_pytest.py` with `-p gate_pytest --gate-report PATH` for
  typed `PytestReport` evidence. `canonical_outcomes` validates selection
  and complete execution and omits durations. `compare_reports` checks
  exact selected IDs, outcomes and skip reasons within one mode.
- `tools/gate_groups.py --out DIR [--cap N] [--assignments FILE]` accepts a
  JSON object from group names to lists of module paths. It reserves
  `compound` and `default` and writes typed collection, group and merged
  reports, per-group logs and a summary with time to first failure.
  The grouped gate and comparator use the same committed assignments and
  concurrency cap by default.
- Use independent pytest processes with private temporary, pytest cache
  and Hypothesis storage directories. Keep the gate offline. Limit live
  processes by the caps measured in steps 3 and 5, bounded by available
  CPUs. Preserve a single-process path for constrained machines.
- Compare complete gates from the same commit, environment and machine,
  once serial then grouped and once in reverse order. Time from entry
  through exit, including collection and orchestration. Use the original
  single pytest invocation as serial control. Record equivalent pytest
  reports for both modes. Keep elapsed times outside outcome digests.
  Print failures when groups finish, then summarize in fixed group order.

## Steps

**[1]** routine, mechanical tests. **[2]** careful, a semantic or numeric
case within the design. **[3]** unproven algorithm or isolation guarantee.
Grade gives tier. **[CI]** needs a push. **[conductor-run]** marks long runs.

- [x] Step 1 **[3]** — Add a typed pytest recorder and comparator under
  `tools/` for selected IDs, setup, call and teardown outcomes, skip/xfail/XPASS and timings.
  In `tests/test_gate_split.py`, use a small real pytest suite with mixed
  markers, parameter IDs, setup skips and teardown errors. Reject misattributed,
  missing or duplicate outcomes even when totals match. Check collection-only
  oracle evidence separately from executed cases.
- [x] Step 2 **[3]** — Add the bounded group scheduler and exact partition
  check. Exercise new and mixed-marker modules, module fixture reuse,
  private paths, process limits and reversed completion. Inject a collection
  error, strict XPASS, lost report and failed child. Each must fail the
  stage, report completed siblings and leave no live children on interruption.
- [x] Step 3 **[2] [conductor-run]** — Add `tools/compare_gate.py` and an
  opt-in grouped path through the real gate. Keep serial as default.
  Record the initial local evidence in `docs/reports/split-gate.md`. Test
  with a failing group that the oracle stage still runs and both failures print.
  The conductor runs the serial profile from this clean commit.
- [x] Step 4 **[2]** — Add a comparison workflow triggered by pushes to
  the plan ref, mirroring `.github/workflows/ci.yml` setup on both Ubuntu
  24.04 machines. Freeze assignments and a candidate cap from the serial
  profile's full module times including setup and teardown. Run paired
  comparisons and always upload evidence. Ensure `/usr/bin/bwrap` is
  installed in both x86-64 gate workflows before the offline oracle tests.
  The conductor runs both orders locally from this clean commit.
  Check `uv run --locked tools/check-workflows.sh` and test that the
  comparator rejects a slower pair, changed skip or missing gate stage.
- [x] Step 5 **[2] [CI] [conductor-run]** — Verify both native comparison
  artifacts against the pushed SHA. Record the local comparison and the
  CI run links, caps, times, counts and outcome digests in the report.
  Tune caps if needed and repeat both architectures on the same final
  configuration. Require acceptance below before enabling the split.
  Record the decision and evidence in ADR-0056 and its index. Check
  `python3 tools/check-adr-index.py`.
- [ ] Step 6 **[2] [conductor-run]** — Make the verified grouped path the
  default for hook and CI, retaining the serial comparison control. Retire
  the plan-only trigger in favor of manual dispatch. Test default selection
  and final red/green exits. Run `tools/gate.sh` locally and verify ordinary
  CI on the final ref, including both rescore digest comparisons.

## Acceptance

- `uv run --locked pytest tests/test_gate_split.py` passes. The recorder
  sees every selected ID once, including strict xfails. The grouped union
  matches independent serial collection exactly on every gate invocation.
- From the same clean checkout with locked environments, run the proposed
  `uv run --locked python tools/compare_gate.py --profile --out /tmp/gate-profile`
  for serial module timings and
  `uv run --locked python tools/compare_gate.py --out /tmp/gate-pairs`
  for both orders. Use fresh output directories. Upload the latter as
  `gate-pairs-<arch>` with `summary.json`, per-run logs and sorted
  `outcomes.json` per run. Include SHA, architecture, CPU availability,
  oracle mode, cap, stage times, wall times, counts and outcome SHA-256.
- On each architecture all four gates are green. Both grouped times beat
  their paired serial times. Require zero missing, repeated or changed
  test outcomes, no new timeouts, identical oracle selection and unchanged
  digest assertions. Compare like oracle modes within each architecture.
  Report time to first failure separately using the injected failure.

## Docs to update on completion

- `.agents/rules/git.md` and `CONTRIBUTING.md` — link the ADR, explain
  grouping, diagnostics, serial comparison and how new modules enter.
- `docs/reports/split-gate.md` — link final CI evidence and the ADR.

## Open questions

- Settled: The profile runs after step 3 commits the comparison command.
  Step 4 freezes the assignments and cap from that profile. Both local
  pairs run after step 4 commits the configuration, with their evidence
  recorded in step 5. This keeps the command and configuration in clean
  checkouts for each measurement.
- Settled: Keep the fixed compound, long and default groups with a cap
  of three, bounded by CPU availability. Both pairs improved with
  identical test outcomes locally and on each native CI architecture
  at `a1b0ef19`. [Paired evidence](../reports/split-gate.md#paired-comparisons)
