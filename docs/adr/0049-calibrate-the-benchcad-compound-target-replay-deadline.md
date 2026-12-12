# ADR-0049. Calibrate the BenchCAD compound target replay deadline

- Status: accepted
- Date: 2026-12-13
- Applies [ADR-0048](0048-admit-verified-compound-step-targets.md) to the
  frozen 827-target replay, following the [ADR-0031](0031-calibrate-the-benchcad-slice-score-deadline.md)
  benchmark calibration precedent.

## Context

The first 827-target replay used the 5 s library default. It produced
85 timeouts locally, 118 on x86-64 CI and 113 on aarch64 CI.
Targets that completed on both machines keep their body hashes and measures.
The work exposed by longer deadlines includes real refusals, checker and
preservation work, and crashes that the earlier timeouts obscured.
[Default-deadline comparison](../reports/benchcad-compound-step-targets.md#full-replay-comparison)

## Decision

Use a 1,800 s deadline per target with one replay worker for the frozen
BenchCAD compound cohort on both CI architectures. Pass the deadline to
`Sandbox.read_target` through `--target-timeout`. The step worker and the
independent body worker share that one deadline. Keep the existing memory
limit and all placement, separation, checking and preservation rules.
The library and the replay command default to 5 s. Keep the original
default-deadline regression.
[Impeller regression](../../tests/fixtures/regression/compound-impeller-check-deadline/)

Regenerate the frozen replay at the calibrated deadline from the same
827 input IDs. Keep every failure, body hash, measure and preflight check
in the canonical rows. Record the applied deadline, machine, per-ID
elapsed time and worker diagnostics outside the canonical digest. Before
starting the full replay, require both timing jobs to complete the two
slowest observed targets and match their rows in the regenerated pin.
Require byte equality of the regenerated replay and both full CI replays,
including all rows and the digest. The single-solid C1 comparison uses
its existing settings and pin.

## Evidence

Both CI machines finished the 16-target probe with a 600 s deadline and
equal digests. The slowest target in that probe,
`worm_screw_016605_s20260505`, took 260.603 s on x86-64 and 205.626 s on
aarch64. The local 827-target probe took 139.114 s on that target and
383.206 s on `worm_screw_011347_s20260505`, the slowest observed target.
Applying the measured x86-64 ratio of 260.603/139.114 to 383.206 s gives
about 718 s. Allow twice that duration for headroom and round up to 30
minutes. The full verification measures the deadline on both machines.
[Calibration results](../reports/benchcad-compound-step-targets.md#deadline-calibration)

## Consequences

The replay can expose target failures that reached the shorter deadline.
Each failure retains its status and excludes that ID from model dispatch.
This setting applies to the offline benchmark and makes the full job take
longer.

## Alternatives considered

- The 5 s deadline gave different rows on the two CI machines. The probe's
  600 s deadline leaves less margin than the observed cross-machine ratio
  projects for the slowest full-cohort target.
- A cap on interference work refused targets that completed under the
  original checks. Kernel optimization remains a follow-up with the same
  geometric verdicts.
  [Work-budget probe](../reports/benchcad-compound-step-targets.md#interference-work-budget)
