# ADR-0056. Split the offline gate into fixed pytest groups

- Status: accepted
- Date: 2026-12-15

## Context

The pre-commit hook and ordinary CI share one offline gate. At
`4124ca99`, non-oracle pytest took 893 s and offline oracle pytest took
95 s in a measured green local x86-64 run. The gate rule calls for a
split when the gate exceeds one minute. Full module timings, including
setup and teardown, identify which modules can run concurrently to
reduce total gate time. [Timing report](../reports/split-gate.md)

## Decision

Use the grouped path by default in the shared offline gate. Run
non-oracle pytest in three fixed groups of whole modules. Give the
BenchCAD compound replay its own group, put the eight longest
remaining profiled modules in the long group, and send unlisted
modules to the default group. Keep the assignments in
[`tools/gate-groups.json`](../../tools/gate-groups.json). Limit live
group processes to three, bounded by CPU availability, with a
single-process path on constrained machines. Each group uses its own
temporary, pytest cache and Hypothesis storage directories.

Require the groups to cover every independently collected non-oracle
test ID exactly once and report complete pytest outcomes. Report
failures as groups finish and summarize in fixed group order. Run the
preceding checks serially and the oracle stage after pytest, including
after a red group.
The oracle stage runs with the synced x86-64 environment and collects
on aarch64 CI. The prose exemption, corpus workflows, digest checks
and worker isolation continue to apply.

Keep the single pytest invocation as the serial comparison control.
Compare two complete gate pairs in opposite orders on each machine,
using the same clean checkout and locked environments. Require green
gates, exact per-test outcomes and both grouped times below their
paired serial times. Compare within each oracle mode. Durations stay
outside the outcome digest. [Comparison command](../../tools/compare_gate.py)

## Consequences

All twelve gates at `a1b0ef19` were green. The three-process cap
reduced full gate time in both pairs from 975–976 s to 417–420 s on
local x86-64, from 1,255–1,271 s to 668–672 s on CI x86-64, and from
1,335–1,348 s to 547–554 s on CI aarch64. The 5,838 non-oracle test
IDs and their outcomes matched exactly, including skip reasons and
strict xfails. The 68 oracle IDs matched in all runs. Outcomes and
digests matched within each oracle mode, and both ordinary CI rescore
jobs matched the committed digest on the comparison commit.
[Per-run evidence](../reports/split-gate.md#paired-comparisons)

## Alternatives considered

- Keep the single pytest process as the default. This would retain
  the measured serial gate times.
- Schedule tests by live timing. Fixed module assignments preserve
  module fixture reuse and let contributors reproduce group
  membership directly from the checkout.
