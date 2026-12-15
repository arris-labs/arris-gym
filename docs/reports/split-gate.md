# Split gate

The offline gate runs from pre-commit and CI. The split runs fixed groups
of non-oracle pytest modules in separate processes, keeps the preceding
checks serial and still runs the oracle stage after a failed group.
[ADR-0056](../adr/0056-split-the-offline-gate-into-fixed-pytest-groups.md)
records the decision.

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
module enters the default group. The verified cap is three concurrent
processes, bounded by the available CPUs, so each group can start together
where three CPUs are available.

The comparison workflow runs both gate orders on Ubuntu 24.04 x86-64 and
aarch64. The x86-64 checkout executes the offline oracle tests and the
aarch64 checkout collects them. Both upload the comparison summary,
per-run outcomes and pytest evidence.

## Paired comparisons

The local and both native CI comparisons used the same clean checkout
at `a1b0ef194e2acb720480550d33b34a7028dbf2a3` and locked environments.
The SHA-256 of `tools/gate-groups.json` was
`869175b0b388b056fd43620c5677c8be027d94919ba1b65d5bff15e29fa6e2f2`.
The serial control used one process. Each grouped run used a cap of
three. Local evidence is in `/tmp/gate-pairs`. The two native jobs
uploaded `gate-pairs-x86_64` and `gate-pairs-aarch64` with the full
stage timings, logs and pytest reports.
[Native comparison run](https://github.com/arris-labs/arris-gym/actions/runs/49504198447)

Each timing cell shows serial → grouped seconds. The order column
shows which gate ran first in the pair. Wall time covers the complete
gate, including collection and orchestration. Stage times are reported
to whole seconds in the gate logs.

| Environment | Available CPUs | Pair order | Full gate (s) | Non-oracle pytest (s) | Oracle stage (s) |
| --- | ---: | --- | ---: | ---: | ---: |
| Local x86-64 | 32 | Serial first | 975.34 → 417.30 | 896 → 337 | 77 → 78 |
| Local x86-64 | 32 | Grouped first | 976.37 → 419.72 | 897 → 339 | 77 → 79 |
| CI x86-64 | 4 | Serial first | 1,255.38 → 672.02 | 1,129 → 562 | 115 → 108 |
| CI x86-64 | 4 | Grouped first | 1,271.03 → 668.26 | 1,151 → 550 | 118 → 117 |
| CI aarch64 | 4 | Serial first | 1,347.74 → 553.57 | 1,333 → 548 | 3 → 3 |
| CI aarch64 | 4 | Grouped first | 1,335.30 → 547.38 | 1,330 → 542 | 3 → 3 |

All twelve gates were green. Every non-oracle stage selected 5,838
tests, with 5,633 passed, 133 skipped and 72 xfailed. For each grouped
run the union of the three groups matched independent collection and
the serial test IDs exactly. Setup, call and teardown outcomes and skip
reasons matched, with zero missing, repeated or changed outcomes and
zero new timeouts. Every oracle stage selected the same 68 IDs.
The x86-64 oracle stage executed them in all eight runs (66 passed and
2 xfailed). The four aarch64 runs collected them.

The outcome SHA-256 values were recomputed from each run's canonical
reports. They include oracle mode and leave out timings.

| Evidence | Oracle mode | Outcome SHA-256 for each run |
| --- | --- | --- |
| Local and CI x86-64 | Run | `1b648366ac864eca1fefef890cd551f56aafd9af229392a373c7bb6257be88a8` |
| CI aarch64 | Collect | `4c9808380ae8d1b90d95f6d9aad9a842dd230562790c567946ccc05bd7fc248c` |

The test digest assertions were unchanged and passed in all runs.
Ordinary CI on the comparison commit also passed both gates and both
rescore jobs. Each rescore digest matched the committed
`ff59d6cc2ec6d4b5e240642948376dff2c05b0047d8b432bcab62bd4259cb154`.
[Ordinary CI on the comparison commit](https://github.com/arris-labs/arris-gym/actions/runs/49504198122)

## Final verification

The [first default run](https://github.com/arris-labs/arris-gym/actions/runs/49518135426)
at `982f3dff` failed on x86-64. The body worker for
`lobed_knob_007894_s20260505` exceeded 5 s in the Workplane.clean
expansion replay. The group reported the failure and the oracle stage
passed. The isolated replay passed locally. The cause remains
[open for investigation](../BACKLOG.md#workplane-clean-body-deadline).
The deadline, fixture, group assignments and cap stayed unchanged.

At `3a063906544311fd7ff11eb559c74c51c66b310e`, the gate also forwards
interrupts to the scheduler through uv. The [ordinary CI run](https://github.com/arris-labs/arris-gym/actions/runs/49521483200)
passed both gates. Grouped pytest took 673 s on x86-64 and 606 s on
aarch64. Both downloaded rescore tables matched the committed table
with the digest above.

The [manual comparison](https://github.com/arris-labs/arris-gym/actions/runs/49521481661)
and local comparison repeated both orders at that SHA. All twelve
gates passed. Times below include the full gate in execution order.

| Environment | Serial → grouped (s) | Grouped → serial (s) |
| --- | ---: | ---: |
| Local x86-64 | 977.32 → 417.91 | 416.99 → 978.55 |
| CI x86-64 | 1,272.91 → 667.54 | 669.20 → 1,266.37 |
| CI aarch64 | 1,446.59 → 618.12 | 595.67 → 1,383.06 |

Five additional gate tests brought the non-oracle selection to 5,843
IDs. Each group union matched independent collection exactly. Every
run had 5,638 passes, 133 skips and 72 xfails, with no changed outcomes
or new timeouts within the pairs. The oracle selection remained 68 IDs.
The SHA-256 of the sorted outcomes was
`f9e2bcf7ae95f7d4831574a733fa007c7e11aa724c34b140e9713989825f2f2d`
on x86-64 with oracle execution and
`0ddc06713eae2ae3cf5cf3e351aa69bd181b50748586433014456d501ea2c21b`
on aarch64 with oracle collection.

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

`test_gate_keeps_running_through_the_offline_oracle_stage[default-red]` also exercises the
real gate entry point with a small pytest suite. Both the failed group
and the failed offline oracle test appear in the final red run.
