# ADR-0052. Calibrate the CAD-Recode reference replay deadline

- Status: accepted
- Date: 2026-12-13
- Applies [ADR-0051](0051-freeze-complete-cad-recode-references-and-seeded-clouds.md)
  to the 968 validation references, following the calibration method in
  [ADR-0049](0049-calibrate-the-benchcad-compound-target-replay-deadline.md).

## Context

Two local full replays with one worker completed all 968 stems at a 5 s
target deadline without timeouts. Stem 262 was slowest in both runs,
taking 2.184 s and 2.120 s. The local profile records each run's time for
the 16 slowest stems and identifies the frozen manifest and replay bytes.
[Local profile](../../tests/fixtures/cadrecode-references/local-profile.json)

The two CI architectures replayed those 16 stems with a 30 s probe
deadline and one worker. Both recorded 13 admitted targets and three
`runtime` statuses with zero timeouts. The canonical rows match each
other and the corresponding local rows byte for byte. Stem 262 took
3.350 s on x86-64 and 3.271 s on aarch64, the maximum on each machine.
[Two-architecture timing probe](https://github.com/arris-labs/arris-gym/actions/runs/49136387064)

## Decision

Use a 10 s deadline per target with one replay worker for the frozen
CAD-Recode validation references. Double the largest observed target
time, 3.350 s, and round 6.700 s up to the next multiple of 5 s. Pass the
deadline to `Sandbox.read_target` through `--target-timeout`. The step
worker and body worker share that deadline. The library and replay CLI
continue to default to 5 s.

Pin the full local replay at 10 s. Before either CI architecture starts
the full replay, require both timing jobs to complete the 16 profiled
stems at 10 s with zero timeouts and match the corresponding local pin
rows byte for byte. Each full offline replay must reproduce all 968
rows and the summary byte for byte, with zero timeouts. Record per-stem
elapsed time and machine diagnostics alongside the CI artefacts, outside
the canonical digest.

## Consequences

The local 10 s replay reproduced the 5 s rows and summary byte for byte
with zero timeouts. Its slowest stem, 262, took 2.094 s.
[Local replay summary](../../tests/fixtures/cadrecode-references/replay/summary.json)

Both CI timing jobs at 10 s reproduced the 16 local rows without timeouts.
Stem 262 was again slowest, at 2.414 s on x86-64 and 3.277 s on aarch64.
Both full jobs then reproduced the local rows and summary byte for byte
with zero timeouts.
[Calibrated CI replay](https://github.com/arris-labs/arris-gym/actions/runs/49141159404)

The benchmark has nearly three times the measured maximum target time
on both machines. The longer deadline caps a stalled target at 10 s.
Each target uses the existing limits and checks for STEP, material pieces
and independent verdicts under ADR-0051.

## Alternatives considered

- Keep 5 s. The probe completed within 5 s for all 16 stems, leaving
  1.650 s of margin for the slowest observed CI stem.
- Keep the 30 s probe deadline. The observed target times support the
  10 s deadline with the headroom above.
