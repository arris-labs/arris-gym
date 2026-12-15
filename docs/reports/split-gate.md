# Split gate

The offline gate runs from pre-commit and CI. The split runs fixed groups
of non-oracle pytest modules in separate processes, keeps the preceding
checks serial and still runs the oracle stage after a failed group.
Serial pytest is the default during comparison.

## Local serial baseline

At `4124ca99` on x86-64, a green run with
`PYTEST_ADDOPTS=--durations=15 tools/gate.sh` recorded the following in
`/tmp/split-baseline.log`.

| Stage | Elapsed | Pytest outcomes |
| --- | ---: | --- |
| Non-oracle pytest | 893 s | 5,613 passed, 133 skipped, 72 xfailed |
| Offline oracle pytest | 95 s | 66 passed, 2 xfailed |

The longest call was the compound worm screw at 139.92 s. The reward
digest fixture setup took 20.29 s. Group assignments use the full module
timings from `uv run --locked python tools/compare_gate.py --profile --out /tmp/gate-profile`,
including fixture setup and teardown.

## Profile and candidate groups

The serial profile at `ac86a2a2` on x86-64 with 32 available CPUs and
the synced oracle finished green in 977.89 s. The non-oracle stage took
898 s and selected 5,834 tests. The oracle stage took 77 s and selected
68 tests. The outcome digest was
`8833adc28051b87dc23bdaef05bab7a10a7a405eedf06617ef2fddb9df540e89`.
The profile evidence is in `/tmp/gate-profile`.

| Group | Profiled modules | Sum of module times |
| --- | ---: | ---: |
| Compound | 1 | 273.46 s |
| Long | 8 | 303.41 s |
| Default | 144 | 317.94 s |

`tools/gate-groups.json` assigns the eight longest remaining modules to
the long group. The compound replay has its own group and every unlisted
module enters the default group. The candidate cap is three concurrent
processes, bounded by the available CPUs, so each group can start together
where three CPUs are available.

The comparison workflow runs both gate orders on Ubuntu 24.04 x86-64 and
aarch64. The x86-64 checkout executes the offline oracle tests and the
aarch64 checkout collects them. Both upload the comparison summary,
per-run outcomes and pytest evidence.

## Injected failure

The strict XPASS case of
`tests/test_gate_split.py::test_group_failure_is_reported_with_completed_siblings`
on local x86-64 used one live group slot and 32 available CPUs. The
scheduler reported the first failure after 0.280 s, including 0.139 s
in collection. The broken group exited 1 and the default group
completed green. The timing is from
`/tmp/arris-gate-first-red.7Rim0B/test_group_failure_is_reported0/suite/evidence/summary.json`.
This timing measures the scheduler from entry. Complete gate elapsed
times come from the paired comparison.

`test_gate_runs_offline_oracle_after_a_failing_group` also exercises the
real gate entry point with a small pytest suite. Both the failed group
and the failed offline oracle test appear in the final red run.
