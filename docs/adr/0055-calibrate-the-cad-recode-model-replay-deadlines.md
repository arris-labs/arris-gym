# ADR-0055. Calibrate the CAD-Recode model replay deadlines

- Status: accepted
- Date: 2026-12-15
- Applies the reference deadline and grading recipes to the comparative
  replay of the 968 frozen validation predictions.
  [ADR-0052](0052-calibrate-the-cad-recode-reference-replay-deadline.md) ·
  [ADR-0053](0053-grade-cad-recode-predictions-in-the-reference-frame.md) ·
  [ADR-0054](0054-reduce-cad-recode-mesh-volumes-exactly.md)

## Context

The two local replays completed with one worker and zero timeouts. The
local profile selects the four slowest stems per stage across those runs.
The union in the current profile has 16 stems, including 262, the slowest
target in both local runs. [Local profile](../../tests/fixtures/cadrecode-model/local-profile.json)

The first native probe completed 15 stems on each architecture with zero
timeouts. The aarch64 mesh IoUs on 26 and 750 differed in their last bits
from the local rows, and the timing gate blocked both full jobs.
ADR-0054 fixed the volume reduction and supplied new local pins and the
updated profile. [First probe](https://github.com/arris-labs/arris-gym/actions/runs/49387680733)

## Decision

Use one replay worker and retain the local deadlines of 10 s for target
admission, 5 s for program execution, 5 s for world alignment and 30 s
for Gym scoring. Target admission uses the ADR-0052 deadline. Program
execution, alignment and scoring use the existing replay defaults. The
workflow passes all four deadlines explicitly. It also measures offline
mesh grading as part of the replay.

Before either full replay starts, require both Ubuntu 24.04 timing jobs
to reproduce the canonical rows for the profiled stems byte for byte with
zero timeouts. Each full offline replay must reproduce the 968 canonical
rows and summary byte for byte with zero timeouts. The workflow uploads
per-stem timings and machine diagnostics alongside the canonical files.
Timing stays outside the digest.
[Workflow](../../.github/workflows/cadrecode-model.yml)

## Consequences

Both native timing jobs at `df4b873b` matched the 16 local slice rows.
Both full jobs matched the 968 local rows and summary. The replay digest
is `b68fcdc91892c08266efa0165294a144a9851769568e002fbef07d7783ebe78b`.
All four jobs recorded zero timeouts.
[Native CI run](https://github.com/arris-labs/arris-gym/actions/runs/49395952494) ·
[Canonical file hashes](../../tests/fixtures/cadrecode-model/README.md#local-replay-pins)

Each cell gives the maximum observed stage time in seconds and its stem.
The x86-64 runner used Intel Xeon 6975P-C and the aarch64 runner used
Neoverse-N2.

| Stage | Deadline (s) | x86-64 timing | aarch64 timing | x86-64 full | aarch64 full |
| --- | ---: | ---: | ---: | ---: | ---: |
| Target admission | 10 | 2.497 (262) | 3.309 (262) | 2.454 (262) | 3.265 (262) |
| Program execution | 5 | 2.400 (912) | 2.899 (912) | 2.390 (912) | 2.924 (912) |
| World alignment | 5 | 1.682 (196) | 2.113 (196) | 1.668 (196) | 2.131 (196) |
| Gym scoring | 30 | 1.690 (677) | 2.112 (677) | 1.704 (677) | 2.118 (677) |
| Offline mesh grading | — | 0.537 (969) | 0.655 (581) | 0.545 (173) | 0.720 (528) |
| Replay wall time (s) | — | 40.49 | 50.42 | 347.47 | 430.50 |

The slowest target time leaves over 6.6 s under the reference deadline.
Execution and alignment each retain over 2 s of headroom under their
5 s deadlines. The largest measured score time is 2.118 s under the
existing 30 s deadline.

## Alternatives considered

- Use a 5 s target deadline. The observed target times fit, with 1.691 s
  of margin on the slowest measured stem. The 10 s reference deadline
  preserves the same setting as the standalone reference replay.
- Shorten the scoring deadline for this replay. The existing scorer
  deadline already passes the timing gate and full replay on both
  architectures and avoids a separate setting for this corpus.
