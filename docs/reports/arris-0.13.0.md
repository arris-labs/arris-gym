# arris 0.13.0 replay

## Deadline probes

The selected BenchCAD programs and the frozen Vision2Code Terra record
completed on both architectures. The smallest measured wall margins were
193.29 s for BenchCAD execution at a 240 s deadline, 40.53 s for C1 scoring
at 60 s and 42.77 s for the four concurrent Terra scores at 60 s. The full
replays use those same deadlines. CAD-Recode keeps the 30 s deadline from
ADR-0030 and is checked in its full replay.
[ADR-0030](../adr/0030-c2-fidelity-replays-committed-oracle-reports.md) ·
[ADR-0031](../adr/0031-calibrate-the-benchcad-slice-score-deadline.md)

The completed probe run used `9a42a9a05819ee05039825d953975c760ac6491b`, arris 0.13.0,
NumPy 2.3.4 and reward version 1. Both jobs had four logical CPUs with
affinity `0–3` recorded by the score probe. The initial run stopped during
machine telemetry because `/sys/fs/cgroup/cpu.max` was absent. The completed
run records the missing file, so the CPU quota is unknown.
[Initial run](https://github.com/arris-labs/arris-gym/actions/runs/47063098740) ·
[Completed run](https://github.com/arris-labs/arris-gym/actions/runs/47064331029)

| Architecture | CI image label | CPU | Python | glibc |
|---|---|---|---|---|
| x86-64 | `ubuntu-latest` | AMD EPYC 9V45, 2 cores × 2 threads | 3.12.16 | 2.43 |
| aarch64 | `ubuntu-24.04-arm` | ARM Neoverse-N2, 4 cores × 1 thread | 3.12.3 | 2.39 |

The artifacts contain the machine settings, selected stems, JSON timings
and canonical replay tables. Wall margins are the configured deadline
minus elapsed time as measured by each tool. C2 records candidate execution
and body validation. The score and Terra timings include call overhead.
[x86-64 artifact](https://github.com/arris-labs/arris-gym/actions/runs/47064331029/artifacts/15698312730) ·
[aarch64 artifact](https://github.com/arris-labs/arris-gym/actions/runs/47064331029/artifacts/15698871951)

### C2 BenchCAD candidate execution

`cq_corpus.py` ran four stems at four workers with `--slice` against the
full pinned oracle and verdict inputs. The primary verdict file included
the unselected stem `double_simplex_sprocket_009154_s20260505`. All four
candidates and their oracle reports were `ok`, with zero timeouts. Both
architectures produced the same fidelity table digest
`b7ea0e99ee26bddad627b44c098fee918a2e0484c381260b6bdffaa7f5c4962d`.

| Stem | x86-64 elapsed / margin (s) | aarch64 elapsed / margin (s) | Fidelity |
|---|---:|---:|---|
| `double_simplex_sprocket_006913_s20260505` | 3.13 / 236.87 | 3.11 / 236.89 | `unclassified` |
| `double_simplex_sprocket_011623_s20260505` | 30.77 / 209.23 | 46.71 / 193.29 | `occt_wrong` |
| `double_simplex_sprocket_013358_s20260505` | 30.78 / 209.22 | 45.93 / 194.07 | `occt_wrong` |
| `lobed_knob_006797_s20260505` | 2.69 / 237.31 | 2.56 / 237.44 | `agree` |

The repaired chamfer on `double_simplex_sprocket_006913_s20260505` builds
successfully. Its relative volume and area deltas from the frozen oracle
are 0.001471596982076927 and 0.0028466621356548856. The full fidelity review
adjudicates this row against the independent measures.

### C1 lobed knob score

`rescore_timing_probe.py` built `lobed_knob_006797_s20260505` and read its
frozen C1 STEP. Its program, candidate, target and STEP digests match the
0.12.0 control. Each architecture made three rounds at one worker and
three at four workers with a 60 s score deadline. The program and target
were `ok`, as were all 15 scores per architecture. Every call matched the
same-pin one-worker score digest
`3ef64ae5a583dbc2144b777739fb8928ef7e4e644f918e3cf6a461cd3c1d481b`,
with exact IoU 1.0 and reward 0.9394295282786637.

| Architecture | One worker elapsed (s) | Minimum margin (s) | Four workers elapsed (s) | Minimum margin (s) |
|---|---:|---:|---:|---:|
| x86-64 | 11.38–11.67 | 48.33 | 18.18–19.47 | 40.53 |
| aarch64 | 17.18–17.25 | 42.75 | 17.52–17.66 | 42.34 |

### Vision2Code matched Terra score

The replay and timing CLI each selected the single `lobed_knob_006797_s20260505`
official record ID from the frozen matched Terra bundle. The program,
candidate, target and STEP digests and the full score agree between the
CLI replay and the serial timing call. The program and target succeeded
with the 5 s deadlines and 512 MiB worker memory limit. The serial score
and all four concurrent scores on each architecture were `ok` and shared
score digest
`d90150257b44c5de42824d681b394be5d202a94db96d62ed4674c631b91b5423`.
The one-row Gym table digest is
`c98b564786b743a49e4d868ec89bc222ef9099d661362ace8b13f82f43f71115`,
and the comparison digest is
`fc9e4a3c95368f18e171133fc9b5ebe97f831867708b57f7feebcf8170eb8811`
on both architectures.

| Architecture | Program elapsed / margin (s) | Target elapsed / margin (s) | Serial score elapsed / margin (s) | Four concurrent scores elapsed (s) | Minimum margin (s) |
|---|---:|---:|---:|---:|---:|
| x86-64 | 0.81 / 4.19 | 0.13 / 4.87 | 11.31 / 48.69 | 17.19–17.23 | 42.77 |
| aarch64 | 1.04 / 3.96 | 0.11 / 4.89 | 15.43 / 44.57 | 15.89–16.26 | 43.74 |
