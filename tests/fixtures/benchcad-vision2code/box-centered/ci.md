# Box-centering replay CI evidence

The replay jobs ran on `plan/workplane-box-centered` at
`c4a97e1cd4bef7ee4de2f15a1bab16bd86e48ad0`. Both runners reproduced the
local Vision2Code `comparison.json` and `rescore.json` byte-for-byte for
all 11 arms. Each runner's downloaded artifacts also passed all 12
frozen-input and digest checks with its translation CI control.
The test and rescore jobs succeeded on both runner types.
[Vision2Code run](https://github.com/arris-labs/arris-gym/actions/runs/46410112290) ·
[C2 fidelity run](https://github.com/arris-labs/arris-gym/actions/runs/46410112055) ·
[Test and rescore run](https://github.com/arris-labs/arris-gym/actions/runs/46410112203) ·
[Per-arm Vision2Code digests](replay.json)

The GitHub artifacts contain the full Vision2Code comparison and Gym JSON
per arm, the C2 fidelity tables, oracle rows, reach and arris reports, and
the original `machine.txt` records. The downloads are due to expire on
2027-02-28.

| Replay | x86-64 artifact | aarch64 artifact |
|---|---|---|
| Vision2Code | [box-centered-replay-ubuntu-latest](https://github.com/arris-labs/arris-gym/actions/runs/46410112290/artifacts/15374415455) | [box-centered-replay-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/46410112290/artifacts/15374430475) |
| C2 BenchCAD | [fidelity-benchcad-ubuntu-latest](https://github.com/arris-labs/arris-gym/actions/runs/46410112055/artifacts/15378155431) | [fidelity-benchcad-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/46410112055/artifacts/15376321617) |
| C2 CAD-Recode | [fidelity-cadrecode-ubuntu-latest](https://github.com/arris-labs/arris-gym/actions/runs/46410112055/artifacts/15373089800) | [fidelity-cadrecode-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/46410112055/artifacts/15373534156) |

Each replay job used four logical CPUs and four workers. Expansion Astra
was the longest Vision2Code arm on both runners. Its elapsed time covers
all 90 records.

| Replay | x86-64 CPU | aarch64 CPU | Deadline | Runner observations |
|---|---|---|---:|---|
| Vision2Code | Intel Xeon 6975P-C | ARM Neoverse-N2 | 60 s | Longest arm 63.44 s on x86-64 and 52.78 s on aarch64 |
| C2 BenchCAD | AMD EPYC 9V45 | ARM Neoverse-N2 | 240 s | Python 3.12.16 and glibc 2.43 on x86-64, Python 3.12.3 and glibc 2.39 on aarch64 |
| C2 CAD-Recode | AMD EPYC 9V74 | ARM Neoverse-N2 | 30 s | Python 3.12.16 and glibc 2.43 on x86-64, Python 3.12.3 and glibc 2.39 on aarch64 |

For each C2 corpus the full fidelity table matched on both architectures.
Comparison with the historical fixtures validated both tables before
omitting the top-level digest and each row's `versions.arris_gym`.
Oracle rows matched after decompression, and both arris reports and the
reach report matched byte-for-byte. In each corpus, both runners recorded
zero unclassified rows, timeouts and in-subset `cq_bug` rows.

| Corpus | Reach | Agreements | Full fidelity digest on both architectures |
|---|---:|---:|---|
| BenchCAD | 15,656/17,900 | 12,791 | `86d23d15faec578dcd5e31859b8b718b3517dc8996746df49289a2852a6ec57e` |
| CAD-Recode | 968/968 | 893 | `1e7423651529e79525b00ddd0565c6b9f2dbb72b48b1d3e124485366e5ed9204` |

## Reviewed revision

The replay matrices at `71cce025e296495fab7fe4571ff981736b28a051`
include the malformed-type fix from the retirement review. All 22
Vision2Code JSON files match the first run on both architectures. The
C2 tables reproduce the full digests and pass the same historical
table, oracle row and report checks. Every replay job uses four workers
and the deadlines above. The longest Vision2Code arm is expansion Astra
at 54.11 s on x86-64 and 51.48 s on aarch64. The downloaded artifacts
include the machine records and are scheduled to expire on 2027-02-28.
[Vision2Code run](https://github.com/arris-labs/arris-gym/actions/runs/46421777405) ·
[C2 fidelity run](https://github.com/arris-labs/arris-gym/actions/runs/46421777448) ·
[Test and rescore run](https://github.com/arris-labs/arris-gym/actions/runs/46421777496)

| Replay | x86-64 artifact | aarch64 artifact |
|---|---|---|
| Vision2Code | [box-centered-replay-ubuntu-latest](https://github.com/arris-labs/arris-gym/actions/runs/46421777405/artifacts/15380191981) | [box-centered-replay-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/46421777405/artifacts/15380142540) |
| C2 BenchCAD | [fidelity-benchcad-ubuntu-latest](https://github.com/arris-labs/arris-gym/actions/runs/46421777448/artifacts/15385407426) | [fidelity-benchcad-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/46421777448/artifacts/15382694195) |
| C2 CAD-Recode | [fidelity-cadrecode-ubuntu-latest](https://github.com/arris-labs/arris-gym/actions/runs/46421777448/artifacts/15379248548) | [fidelity-cadrecode-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/46421777448/artifacts/15379963311) |
