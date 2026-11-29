# Translation replay CI evidence

The replay jobs ran on `plan/workplane-translate` at
`c80f48cc70cfbe1f947330a9ae0491eecccd7890`. Both runners' artifacts passed
the local frozen record and digest checks against `replay.json` with
`BENCHCAD_TRANSLATE_REPLAY` set to the corresponding artifact directory.
The test and rescore jobs also succeeded on both runner types.
[Vision2Code run](https://github.com/arris-labs/arris-gym/actions/runs/46318017875) ·
[C2 fidelity run](https://github.com/arris-labs/arris-gym/actions/runs/46318017806) ·
[Test and rescore run](https://github.com/arris-labs/arris-gym/actions/runs/46318017790)

The artifacts contain the full Vision2Code `comparison.json` and
`rescore.json` files per arm, the compressed C2 fidelity and oracle rows
with the reach and arris reports, and the original `machine.txt` records.
The GitHub downloads are scheduled to expire on 2027-02-27.

| Replay | x86-64 artifact | aarch64 artifact |
|---|---|---|
| Vision2Code | [translation-replay-ubuntu-latest](https://github.com/arris-labs/arris-gym/actions/runs/46318017875/artifacts/15332796778) | [translation-replay-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/46318017875/artifacts/15332418661) |
| C2 BenchCAD | [fidelity-benchcad-ubuntu-latest](https://github.com/arris-labs/arris-gym/actions/runs/46318017806/artifacts/15334247385) | [fidelity-benchcad-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/46318017806/artifacts/15333898361) |
| C2 CAD-Recode | [fidelity-cadrecode-ubuntu-latest](https://github.com/arris-labs/arris-gym/actions/runs/46318017806/artifacts/15332897030) | [fidelity-cadrecode-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/46318017806/artifacts/15332802119) |

Each job used four logical CPUs and four workers. Expansion Astra took
the longest across the 11 Vision2Code arms on both runners. Those elapsed
times measure the full 90-record arm. The 60 s score deadline applies to
each record.

| Replay | x86-64 CPU | aarch64 CPU | Deadline | Runner observations |
|---|---|---|---:|---|
| Vision2Code | Intel Xeon Platinum 8573C | ARM Neoverse-N2 | 60 s | Longest arm 81.24 s on x86-64 and 53.49 s on aarch64 |
| C2 BenchCAD | Intel Xeon 6975P-C | ARM Neoverse-N2 | 240 s | Python 3.12.16 and glibc 2.43 on x86-64, Python 3.12.3 and glibc 2.39 on aarch64 |
| C2 CAD-Recode | AMD EPYC 7763 | ARM Neoverse-N2 | 30 s | Python 3.12.16 and glibc 2.43 on x86-64, Python 3.12.3 and glibc 2.39 on aarch64 |
