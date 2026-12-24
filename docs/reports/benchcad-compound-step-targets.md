# BenchCAD compound STEP targets

This report records the arris 0.14.0 control. Use revision `ada6f984`
for its locked environment and fixtures. On the [arris 0.15.0 replay](arris-0.15.0.md#benchcad-compound-step-targets),
157 of 827 targets pass admission.

The local, x86-64 CI and aarch64 CI replays reproduce the same 827 frozen
rows byte for byte with the calibrated 1,800 s deadline. All 86 checked
targets match the reference piece count, including the two-piece Gridfinity
target. Upstream preflight leaves 83 of those targets eligible for model
dispatch. The replay has zero target timeouts. Both CI architectures
reproduce the C1 pin with 300 exact-route IoUs of 1.
[Admission rules](../adr/0048-admit-verified-compound-step-targets.md) ·
[Frozen replay](../../tests/fixtures/benchcad-compound-targets/README.md#frozen-gym-replay) ·
[Calibrated verification](#calibrated-replay-verification)

## Default-deadline CI inputs and timing

The first timing and full matrices ran at
`411c77c1f4bb6dc078940b245e70326a0f32052d` on
`plan/benchcad-compound-step-targets` with arris 0.14.0, NumPy 2.3.4 and
one replay worker. The full matrix started after both six-ID timing
jobs completed. Each target used the sandbox defaults. The step and
body workers shared one 5 s deadline.
[Compound replay run](https://github.com/arris-labs/arris-gym/actions/runs/49024601487)

| Job | Architecture | CPU | Logical CPUs | glibc | Replay wall time |
| --- | --- | --- | ---: | --- | ---: |
| Timing | x86-64 | AMD EPYC 9V45 | 4 | 2.43 | 31.93 s |
| Timing | aarch64 | Neoverse-N2 | 4 | 2.39 | 31.81 s |
| Full replay | x86-64 | AMD EPYC 7763 | 4 | 2.43 | 1119.94 s |
| Full replay | aarch64 | Neoverse-N2 | 4 | 2.39 | 1032.07 s |

All six timing targets returned `timeout` on both machines. The timing
artifacts have the same canonical digest,
`e3a37423007a05f2f4a4518fcc0da8524b1608a0f37b15871dd856f0191ccf83`.
Worker messages are in the diagnostics. Elapsed times below include
caller work as well as both workers when the job reached readback.
[x86-64 timing](https://github.com/arris-labs/arris-gym/actions/runs/49024601487/artifacts/16638790000) ·
[aarch64 timing](https://github.com/arris-labs/arris-gym/actions/runs/49024601487/artifacts/16638282617)

| Official record ID | x86-64 elapsed / worker | aarch64 elapsed / worker |
| --- | --- | --- |
| `impeller_001396_s20260505` | 5.197 s / step | 5.232 s / step |
| `impeller_007795_s20260505` | 5.014 s / step | 5.010 s / step |
| `impeller_008657_s20260505` | 5.006 s / body | 5.009 s / step |
| `impeller_014951_s20260505` | 5.012 s / step | 5.012 s / step |
| `spur_gear_000005_s20260507` | 5.011 s / body | 5.017 s / step |
| `spur_gear_000825_s20260505` | 5.022 s / step | 5.021 s / step |

## Full replay comparison

Both full CI replays diverged from the original 5 s pin. Each changed row
had finished locally and reached the shared deadline in CI. Body hashes
and measures agreed for all targets that both runs checked successfully.

| Replay | Verified exports | `ok` | `arris_refusal` | `runtime` | `timeout` | Eligible |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Local x86-64 pin | 827 | 70 | 306 | 366 | 85 | 68 |
| CI x86-64 | 827 | 37 | 306 | 366 | 118 | 36 |
| CI aarch64 | 827 | 42 | 306 | 366 | 113 | 41 |

| Replay | Canonical digest |
| --- | --- |
| Local x86-64 pin | `d16918adef8134376041db8fcf796e286c36bf2ee7fa21d0d7c892d1ed8ec9c9` |
| CI x86-64 | `339dd3c54d6ce15b1b1fa9265faf27d35c325c44360c5bce200d0e609f6f261e` |
| CI aarch64 | `b9ead67ab7b0b3cce1e10f4509504c073f70caf985936556c320685e62b1f950` |

Against the local pin, x86-64 CI added 33 timeouts, 30 in the step
worker and three in the body worker. The aarch64 replay added 28,
17 in the step worker and 11 in the body worker. The affected records
had two pieces in every successful local target. They were 32 impellers
and one spur gear on x86-64, and 27 impellers and the same spur gear on
aarch64. The machines disagreed on five impellers that passed on aarch64
and timed out on x86-64. The existing 85 timeouts, all 306 native refusals
and all 366 runtime outcomes retained their statuses. Across all three
replays, 820 renders passed with complete mesh attribution and seven
failed. Upstream self-grade passed on 643 and failed on 184.
[x86-64 full replay](https://github.com/arris-labs/arris-gym/actions/runs/49024601487/artifacts/16638808849) ·
[aarch64 full replay](https://github.com/arris-labs/arris-gym/actions/runs/49024601487/artifacts/16638888461)

Both C1 artifacts compare equal to the committed C1 table. Each recorded
300 exact-route IoUs of 1, with digest
`ff59d6cc2ec6d4b5e240642948376dff2c05b0047d8b432bcab62bd4259cb154`.
The C1 re-score used four workers on each machine and took 333.69 s
on x86-64 and 323.27 s on aarch64.
[C1 run](https://github.com/arris-labs/arris-gym/actions/runs/49024601400) ·
[x86-64 C1 artifact](https://github.com/arris-labs/arris-gym/actions/runs/49024601400/artifacts/16638168546) ·
[aarch64 C1 artifact](https://github.com/arris-labs/arris-gym/actions/runs/49024601400/artifacts/16638735709)

## Isolated call timings

On an x86-64 Ryzen 9 7950X, glibc 2.39, a diagnostic probe traced calls
inside the existing STEP and body handlers. It ran each handler in its
own fresh isolated worker with the default memory limit and one shared
5 s deadline. The probe substitutes a local driver for zygote dispatch
and records call boundaries even when the warden ends a worker. These
timings locate the cost on the local machine. CI artifacts identify the
expired worker only.

| Record | STEP read | STEP full checks¹ | Pair interference | Independent body worker |
| --- | ---: | ---: | ---: | ---: |
| `gridfinity_bin_003403_s20260505` | 0.003 s | 0.001 s | 0.003 s | 0.012 s |
| `impeller_002257_s20260505` | 0.007 s | 0.184 s | 2.213 s | 0.309 s |
| `impeller_000642_s20260505` | 0.006 s | 0.110 s | 2.726 s | 0.202 s |
| `impeller_007795_s20260505` | 0.008 s | 0.191 s | 4.086 s | 0.334 s |
| `impeller_014951_s20260505` | 0.008 s | 0.170 s | 4.631 s | Reached deadline at startup |
| `spur_gear_000005_s20260507` | 0.060 s | 0.329 s | 3.387 s | 0.480 s |
| `spur_gear_000825_s20260505` | 0.096 s | 0.365 s | Reached deadline | Unavailable |

¹ Sum across the two input bodies and the combined body when it was
produced. The independent worker column includes startup, native body
readback, another full check, measures and piece counting.

The pair call dominates the affected impeller and spur gear probes.
All 33 records changed in CI x86-64 had only one pair, so scheduling pairs
concurrently offers no gain on those rows. The STEP worker computes a
face-kind histogram through the shared measure helper, although that
histogram is only used for the returned body. Skipping STEP-worker face
kind enumeration in a diagnostic variant preserved the body hashes and
measures for all five successful probes. Elapsed changes ranged from
0.030 s faster to 0.018 s slower, and both deadline controls still timed
out. The component and combined full checks and the independent
readback still implement the admission rules. Piece counting on a body
with multiple shells uses `write_step` to count material pieces and
distinguish cavities. Those checks cannot be removed to recover time.

## Interference work budget

An isolated variant set only the kernel pair call's `budget` argument.
It kept the sandbox defaults and ran the same handlers and full checks.
`Interrupted` below is the kernel's typed refusal with the message
`interrupted: the budget of 10000 steps is spent` at 10,000 steps. The
body is unavailable after a refusal. [Exact IoU precedent](../adr/0008-the-iou-is-exact-where-the-kernel-answers-and-sampled-on-a-jittered-grid-elsewhere.md)

| Record | 10,000 steps | 100,000 steps | 1,000,000 steps | 10,000,000 steps |
| --- | --- | --- | --- | --- |
| `gridfinity_bin_003403_s20260505` | `ok` | `ok` | `ok` | `ok` |
| `impeller_002257_s20260505` | `Interrupted` | `ok` | `ok` | `ok` |
| `impeller_007795_s20260505` | `Interrupted` | `ok` | `ok` | `ok` |
| `impeller_014951_s20260505` | `Interrupted` | `timeout` | `timeout` | `timeout` |
| `spur_gear_000005_s20260507` | `Interrupted` | `Interrupted` | `ok` | `ok` |
| `spur_gear_000825_s20260505` | `Interrupted` | `timeout` | `timeout` | `timeout` |
| `torsion_spring_000709_s20260505` | `Interrupted` | `Interrupted` | `timeout` | `timeout` |
| `torsion_spring_017852_s20260505` | `Interrupted` | `Interrupted` | `timeout` | `timeout` |

At 10,000 steps the impeller and spur gear refusals took 0.37–1.08 s
end to end. That cap refused three targets that passed in the full local
replay. Repeating that cap on all eight IDs gave identical statuses,
refusals, body hashes and measures. At 100,000 steps two of those
targets passed. The accepted spur gear still returned `Interrupted` at
3.28 s and the two other deadline controls still timed out. The higher
caps kept the five-second deadline outcomes for those controls.

The torsion springs took 3.63–4.01 s end to end to report `Interrupted`
at 10,000 steps across the two runs. In the first run the pair call
took 0.13–0.16 s of that time. The component mass properties took
2.33–2.35 s, full checks 0.65–0.76 s and STEP import 0.70–0.74 s.
At 100,000 steps the refusals took
4.57–4.61 s, leaving little margin on the local machine. The probe
did not establish a safe timing margin on either CI machine. A cap
that stops these expensive calls early changes valid local admissions
to refusals. A cap high enough to preserve the measured admissions
leaves the deadline problem. The original plan's pin includes those
admissions and all statuses.

The next kernel investigation is to cut the cost of the existing
pair query while retaining its verdicts and native refusals, and
to profile mass properties on the torsion springs. The work-budget probe
left the default-deadline divergence unresolved. Local traces and the
diagnostic driver are under `.scratch/compound-targets/step9-profile/`.
The saved local deadline regression still fails its equality assertion
when executed with `pytest --runxfail`.
[Deadline regression](../../tests/fixtures/regression/compound-impeller-check-deadline/)

## Independent check of alternative queries

A second isolated probe used the same five-second deadline. For
`impeller_007795_s20260505`, the pair query took 4.104 s and
`interference_many` on the same pair took 4.076 s. Both variants
timed out on `impeller_014951_s20260505` and `spur_gear_000825_s20260505`.
All five slow pairs had overlapping tight bounds. Reversing the
arguments helped one gear but left the impeller cost unchanged and
would violate file order.

An empty common volume and vertices outside the other body cannot
prove separation. Crossed boxes meeting along their boundaries and
tangent cylinders gave both observations while the kernel reported
contact. The reader retains the pairwise `apart` requirement.
Local probe outputs are under `.scratch/compound-targets/step9-retry/`.

## Deadline calibration

The 600 s probe at `b7dc2d74bb7b5f2eeb27e2ee51763c9b45021342` used one
replay worker on each CI machine. Among the targets that previously timed
out, it selected the longest observed preflight and largest compressed
export in each of seven families. It also checked the profiled torsion
spring and borderline impeller and gear cases. All 16 jobs finished with
seven checked targets, four `runtime`, three `crash` and two
`arris_refusal`. The canonical digest is
`a5d28f1cd2d7d5171af5bd512b1241e8e718e7729b10ffecbe117553e8d2bec4`
on both machines. Standard CI also passed on both architectures.
[Timing run](https://github.com/arris-labs/arris-gym/actions/runs/49032244694) ·
[Standard CI](https://github.com/arris-labs/arris-gym/actions/runs/49032244761)

| Architecture | CPU | Logical CPUs | glibc | Replay wall time |
|---|---|---:|---|---:|
| x86-64 | Intel Xeon Platinum 8573C | 4 | 2.43 | 575.08 s |
| aarch64 | Neoverse-N2 | 4 | 2.39 | 537.34 s |

| Probe target | x86-64 | aarch64 | Outcome |
|---|---:|---:|---|
| `worm_screw_016605_s20260505` | 260.603 s | 205.626 s | `arris_refusal` |
| `torsion_spring_011508_s20260505` | 63.724 s | 70.907 s | `crash` |
| `torus_link_017596_s20260505` | 61.984 s | 66.979 s | `runtime` |
| `knob_008648_s20260505` | 34.592 s | 34.853 s | `runtime` |
| `worm_screw_016297_s20260505` | 30.542 s | 31.488 s | `arris_refusal` |
| `spur_gear_000825_s20260505` | 12.142 s | 12.051 s | `ok` |
| `impeller_007795_s20260505` | 8.592 s | 7.777 s | `ok` |

The Ryzen 9 7950X (32 logical CPUs, glibc 2.39) completed all 827 jobs
with one replay worker and a 600 s deadline. The jobs took 2544.237 s
in total and gave digest
`3df0ce585bd01ac231fbefcdb8e5f287584fdbcae5df42c7fbe81050d487a4ad`.
`worm_screw_011347_s20260505` took 383.206 s and
`worm_screw_012486_s20260505` took 187.631 s. The common probe case
`worm_screw_016605_s20260505` took 139.114 s. Applying the measured
x86-64 CI slowdown for that case to the longest local time projects
about 718 s. The replay deadline of 1,800 s more than doubles that
estimate. Both CI timing jobs must complete the two slowest local cases
and match their pinned rows before the full replay starts.
[Deadline decision](../adr/0049-calibrate-the-benchcad-compound-target-replay-deadline.md)

All 742 local rows that completed under 5 s reproduce field for field
at 600 s. The other 85 reach the following outcomes under the same
geometry checks and memory limit.

| Outcome | IDs | Evidence |
|---|---:|---|
| `ok` | 16 | Verified geometry and matching piece count |
| `crash` | 51 | Torsion spring step workers exit after a failed allocation |
| `runtime` | 13 | Ten volume preservation failures, one centroid preservation failure, two touching knob pairs |
| `arris_refusal` | 5 | Four internal NURBS/cylinder section failures, one native tangent-contact degeneration |

All 86 checked targets match the reference piece count, and 83 also pass
upstream preflight. Among the 16 newly checked targets, 15 are eligible
and one fails upstream preflight. The 600 s probe generated the frozen
replay subsequently reproduced at 1,800 s.

All 51 crashes had allocation failure messages under the 512 MiB
worker limit. The timing jobs reproduced this on three torsion springs
on both architectures. For `torsion_spring_011508_s20260505`, each
reports a failed 56,544 byte allocation. The worker signal differs
between machines (`SIGSEGV` on x86-64 and `SIGTRAP` on aarch64). The
failure status and canonical rows agree, and the worker messages are
preserved in diagnostics.
[Kernel regression fixtures](../../tests/fixtures/regression/compound-target-kernel-failures/)

## Calibrated replay verification

The two CI timing jobs at `526a391397f9a1dcb60abb8279bb084be0783ce5`
used one replay worker and finished both slow worm screw targets with
the pinned rows. Their two-row digest was
`4ca9d140d66ea3ca20846c52a833e531ed05a957dc094f14936e781d1468199b`.
Both timing jobs passed before the full matrix started.
[Compound replay run](https://github.com/arris-labs/arris-gym/actions/runs/49039730230)

| Job | Architecture | CPU | Logical CPUs | glibc | Replay wall time |
|---|---|---|---:|---|---:|
| Timing | x86-64 | AMD EPYC 9V45 | 4 | 2.43 | 674.96 s |
| Timing | aarch64 | Neoverse-N2 | 4 | 2.39 | 858.05 s |
| Full replay | x86-64 | AMD EPYC 9V74 | 4 | 2.43 | 3837.36 s |
| Full replay | aarch64 | Neoverse-N2 | 4 | 2.39 | 4111.56 s |

| Target | x86-64 timing | aarch64 timing | Local full replay | x86-64 full replay | aarch64 full replay |
|---|---:|---:|---:|---:|---:|
| `worm_screw_011347_s20260505` | 451.697 s | 582.542 s | 390.425 s | 562.847 s | 588.529 s |
| `worm_screw_012486_s20260505` | 221.298 s | 273.983 s | 191.389 s | 265.210 s | 281.728 s |

The local full repeat on the Ryzen 9 7950X took 2600.653 s summed over
the sequential target jobs. The slowest job across the three full replays
took 588.529 s, leaving more than 1,200 s under the shared 1,800 s
deadline. Both worm screws preserved their refusal kinds and entities.
`worm_screw_011347_s20260505` returned `OpDegenerateError` with entities
`+f0`, `+e2`, `+f3`. `worm_screw_012486_s20260505` returned `OpInternalError`
with no entities.

Both CI full replays and the local full repeat match the pin byte for
byte, including all 827 rows and the canonical digest
`3df0ce585bd01ac231fbefcdb8e5f287584fdbcae5df42c7fbe81050d487a4ad`.
Each replay verifies 827 exports and records 86 `ok`, 311 `arris_refusal`,
379 `runtime`, 51 `crash` and zero `timeout` outcomes. All 51 crashes
retain the same canonical status across the three runs. Worker messages
and timings are in the diagnostics artifacts.

Standard CI passed at the same commit. Both C1 tables match the existing
pin with digest
`ff59d6cc2ec6d4b5e240642948376dff2c05b0047d8b432bcab62bd4259cb154`
and 300 exact-route IoUs of 1. C1 took 580.62 s on x86-64 and 258.91 s
on aarch64 with four workers per machine. The local gate passed with
5,489 tests passing and 65 expected failures. The separate oracle test
run passed 78 tests with eight expected failures.
[Standard CI and C1 artifacts](https://github.com/arris-labs/arris-gym/actions/runs/49039730302)
