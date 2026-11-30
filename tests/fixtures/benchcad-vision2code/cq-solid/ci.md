# Cylinder replay CI evidence

## Timing probe

The timing workflow ran on `plan/cq-solid` at
`7ce8de643bcfb412642d31b754fc5ed489ba3521`, before the full matrices.
It used `replay --record-id lobed_knob_006797_s20260505` against the full
matched Terra bundle, at four workers and a 60 s score deadline.
Both runners reproduced the local single-record `comparison.json` and
`rescore.json` byte-for-byte, with one successful score and zero timeouts.
[Timing run](https://github.com/arris-labs/arris-gym/actions/runs/46515024032)

| Architecture | CPU | Replay elapsed | Artifact |
|---|---|---:|---|
| x86-64 | Intel Xeon Platinum 8370C | 19.11 s | [Timing](https://github.com/arris-labs/arris-gym/actions/runs/46515024032/artifacts/15424896312) |
| aarch64 | ARM Neoverse-N2 | 17.06 s | [Timing](https://github.com/arris-labs/arris-gym/actions/runs/46515024032/artifacts/15424077199) |

- Comparison digest `c5cacd7fc3b0435691f1f9f9c5770fe0ff835d773881f7233ffac0891ebdbf2e`
- Gym digest `af12b1774ddd05b7edd9223aab6284d97bd062cbb1f62bfaedc73b3e750bc2aa`

## Full matrices

The three matrices ran on `plan/cq-solid` at
`766c0b7381f0131325be7699deacfeb04a170e06`. Both Vision2Code jobs
reproduced the 11 local `comparison.json` and 11 local `rescore.json`
files byte-for-byte. The input and full row checks also passed against
the saved box-centering artifacts for each architecture. Both runs
report 242 paired scores, 225 useful pairs and zero Gym timeouts.
[Vision2Code run](https://github.com/arris-labs/arris-gym/actions/runs/46516436599)
· [Per-arm Gym and comparison digests](replay.json)

Each Vision2Code job used four CPUs and four workers. The score deadline
was 60 s. Expansion Terra was the longest arm on both machines. Arm
elapsed time includes all 90 records.

| Architecture | CPU | Expansion Terra elapsed |
|---|---|---:|
| x86-64 | Intel Xeon Platinum 8370C | 123.39 s |
| aarch64 | ARM Neoverse-N2 | 62.17 s |

Both C1 test/rescore jobs used four CPUs, four workers and a 60 s score
deadline. The 300-program rescore matches the committed evidence.
Both artifacts reproduce the full digest
`7653aec26a1f12111b53e4ec7587b926431eb68a9628a3b95443a3107ba23551`
with zero timeouts. Whole-run elapsed time was 371.72 s on x86-64 and
335.50 s on aarch64.
[Test and rescore run](https://github.com/arris-labs/arris-gym/actions/runs/46516436087)

The artifacts contain the full replay tables and machine settings and
expire on 2027-02-28.

| Replay | x86-64 artifact | aarch64 artifact |
|---|---|---|
| Vision2Code | [Replay](https://github.com/arris-labs/arris-gym/actions/runs/46516436599/artifacts/15426067516) | [Replay](https://github.com/arris-labs/arris-gym/actions/runs/46516436599/artifacts/15424983225) |
| C1 rescore | [Rescore](https://github.com/arris-labs/arris-gym/actions/runs/46516436087/artifacts/15425608265) | [Rescore](https://github.com/arris-labs/arris-gym/actions/runs/46516436087/artifacts/15425087256) |
| C2 CAD-Recode | [Fidelity](https://github.com/arris-labs/arris-gym/actions/runs/46516436082/artifacts/15424498910) | [Fidelity](https://github.com/arris-labs/arris-gym/actions/runs/46516436082/artifacts/15426346272) |
| C2 BenchCAD | [Fidelity](https://github.com/arris-labs/arris-gym/actions/runs/46516436082/artifacts/15428772634) | [Fidelity](https://github.com/arris-labs/arris-gym/actions/runs/46516436082/artifacts/15427009546) |

## C2 fidelity

Both corpora reproduced the committed oracle rows, reach reports and
arris reports. The fidelity checker validated the historical table,
updated its recorded package version to the tested version, and
compared it with each replay. Both architectures reproduced the same
full table for each corpus, with zero unclassified rows, timeouts and
in-subset `cq_bug` rows.
[C2 fidelity run](https://github.com/arris-labs/arris-gym/actions/runs/46516436082)

| Corpus | Reach | Agreements | Full fidelity digest |
|---|---:|---:|---|
| BenchCAD | 15,656/17,900 | 12,791 | `86d23d15faec578dcd5e31859b8b718b3517dc8996746df49289a2852a6ec57e` |
| CAD-Recode | 968/968 | 893 | `1e7423651529e79525b00ddd0565c6b9f2dbb72b48b1d3e124485366e5ed9204` |

Both corpora used four CPUs and four workers. BenchCAD used a 240 s
program deadline, with an Intel Xeon 6973P-C on x86-64 and an ARM
Neoverse-N2 on aarch64. CAD-Recode used a 30 s program deadline, with an
AMD EPYC 9V74 on x86-64 and an ARM Neoverse-N2 on aarch64. The x86-64
jobs used Python 3.12.16 and the aarch64 jobs used Python 3.12.3.
