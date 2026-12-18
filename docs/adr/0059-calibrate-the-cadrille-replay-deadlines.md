# ADR-0059. Pin the Cadrille replay deadlines and Manifold build

- Status: accepted
- Date: 2026-12-18
- Applies [ADR-0058](0058-freeze-cadrille-clouds-and-grade-in-the-reference-frame.md)
  to the offline replay of both Cadrille checkpoints.

## Context

The two one-worker local replays used the 10/5/5/30 s settings from
[ADR-0055](0055-calibrate-the-cad-recode-model-replay-deadlines.md)
for target admission, program execution, world alignment and Gym scoring.
Both produced byte-identical rows and summaries without timeouts. The
profile records the four slowest stems per stage, run and checkpoint.
Those stems and 262 form the 32-stem timing selection, with one row per
stem and checkpoint. The slowest local program took 2.458 s.
[Local profile](../../tests/fixtures/cadrille/local-profile.json)

The first native probe reproduced all 64 pinned rows with zero timeouts
on both architectures. The SFT program for stem 560 took 3.208 s on
x86-64 and 3.552 s on aarch64. The remaining 1.792 s and 1.448 s fell
below the 2 s headroom the timing gate requires for each bounded stage.
The floor follows the headroom observed on the original CAD-Recode
model replay in ADR-0055. The gate blocked both full jobs.
[Initial native probe](https://github.com/arris-labs/arris-gym/actions/runs/50202944526)

With the calibrated deadlines, both timing jobs passed and both full replays
recorded zero timeouts. The x86-64 rows and summary matched the local files.
The aarch64 run differed by one ULP in volumetric IoU for SFT stems 230 and 625
and RL stems 310, 723, 759 and 813. For those six pairs, the Manifold input
buffers and binary64 union vertices matched on both architectures. Between
one and six binary64 intersection coordinate components differed per pair.
The intersection triangles matched. The exact reduction from ADR-0054
faithfully reduced those different coordinates.
[Native wheel replay](https://github.com/arris-labs/arris-gym/actions/runs/50204943866) ·
[Exact prism control](../../tests/fixtures/regression/cadrille-mesh-intersection/)

## Decision

Use one replay worker and deadlines of 10 s for target admission, 10 s
for program execution, 5 s for world alignment and 30 s for Gym scoring.
For program execution, double the largest observed time, 3.552 s, and
round 7.104 s up to the next multiple of 5 s as in
[ADR-0052](0052-calibrate-the-cad-recode-reference-replay-deadline.md).
These settings are the Cadrille replay defaults and are passed explicitly
by the workflow.

Before either full replay starts, require both Ubuntu 24.04 timing jobs
to reproduce the 76 pinned rows byte for byte with zero timeouts and at
least 2 s of headroom under every bounded stage. The workflow verifies the
profile's hash of the pinned rows and adds the six stems observed to differ.
Each full job checks 968 distinct stems, 740 admitted targets, 228 failed
admissions, 19 disputed admissions and zero timeouts per checkpoint.
Both full jobs regenerate and compare the canonical rows and summary byte
for byte. Per-stem timings, deadline settings and machine data are recorded
outside the canonical files.
[Workflow](../../.github/workflows/cadrille-replay.yml)

Build Manifold 3.1.1 from the source archive and SHA-256 in the root lock.
Compile with `-ffp-contract=off` and Manifold's serial execution. Pin the
Clipper2 1.5.2 source archive and the Python build dependencies by SHA-256.
Use a dedicated Cadrille replay environment seeded from the root lock.
The original CAD-Recode replay continues to install Manifold's existing
wheel from the lock. The Cadrille timing jobs also require the exact
prism intersection control on both architectures.
[Setup](../../tools/setup_cadrille_replay.sh) ·
[Build constraints](../../tools/cadrille-replay-build.txt)

## Consequences

The x86-64 source build reproduced all 1,715 volumetric IoU outcomes with both
meshes available, including failed IoU outcomes, against the original
wheel and the canonical pins. Emulated aarch64 core builds with
contraction disabled matched x86-64 vertex and triangle arrays and exact
volumes for all six differing pairs.

Both native timing jobs at `41b46640` passed the prism control and matched
all 76 local rows. Both full jobs matched the 1,936 canonical rows and
summary bytes with zero timeouts. Each checkpoint had 968 distinct stems,
740 admitted targets, 228 failed admissions and 19 disputed admissions.
The replay digest is
`45dc31096275b4d80f86766d7721c777bce9af5884508c58ba849b98ab6cbb16`.
[Native source-build replay](https://github.com/arris-labs/arris-gym/actions/runs/50216913440) ·
[Canonical hashes](../../tests/fixtures/cadrille/README.md#offline-replay)

The x86-64 machines used Intel Xeon 6975P-C CPUs and the aarch64 machines
used Neoverse-N2 CPUs. Both timing builds used GCC 13.3.0, CMake 3.31.6,
Ninja 1.13.2 and CPython 3.12.3. Each stage cell gives the maximum observed
elapsed time in seconds, checkpoint and stem.

| Stage | Deadline (s) | x86-64 timing | aarch64 timing | x86-64 full | aarch64 full |
| --- | ---: | --- | --- | --- | --- |
| Target admission | 10 | 2.483 (RL 262) | 3.310 (RL 262) | 2.463 (SFT 262) | 3.322 (RL 262) |
| Program execution | 10 | 3.185 (SFT 560) | 3.549 (SFT 560) | 3.190 (SFT 560) | 3.555 (SFT 560) |
| World alignment | 5 | 0.833 (SFT 105) | 1.004 (SFT 105) | 0.833 (SFT 105) | 1.006 (SFT 105) |
| Gym scoring | 30 | 4.804 (SFT 712) | 5.544 (SFT 712) | 4.808 (SFT 712) | 5.478 (SFT 712) |
| Offline mesh grading | — | 0.557 (RL 725) | 0.709 (SFT 986) | 0.567 (SFT 884) | 0.735 (RL 864) |
| Replay wall time (s) | — | 254.31 | 310.48 | 2920.64 | 3608.84 |

Both original CAD-Recode model and reference jobs on each architecture
reproduced their canonical rows and summaries without timeouts. The
model digest is
`b68fcdc91892c08266efa0165294a144a9851769568e002fbef07d7783ebe78b`
and the reference digest is
`05a7066483536f6b214f88ca2c3f575d7da2d6cfe7a16632e55bfe735b8675a6`.
[Original model replay](https://github.com/arris-labs/arris-gym/actions/runs/50216913365) ·
[Original reference replay](https://github.com/arris-labs/arris-gym/actions/runs/50216913362) ·
[Standard CI](https://github.com/arris-labs/arris-gym/actions/runs/50216913534)

## Alternatives considered

- Keep the 5 s program deadline. Both native probes would leave less
  than 2 s of measured program headroom.
- Add 2 s to the slowest observed program time. The ADR-0052 method
  leaves additional margin for variation across CI machines and
  across stems in a full replay.
- Round the volumetric IoU. Values on opposite sides of a rounding
  boundary could still differ, and a small positive intersection could
  become zero.
