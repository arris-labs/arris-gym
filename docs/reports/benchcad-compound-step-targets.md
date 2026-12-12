# BenchCAD compound STEP targets

Both CI machines verified all 827 frozen exports. They preserved the body
hashes and measures on every target that finished with `ok`, including
the two-piece Gridfinity target. Both full replays failed the comparison
with the committed result. All differences were targets that had passed
locally and reached the shared 5 s deadline in CI. The C1 re-score passed
on both architectures. Step 9 remains open.
[Admission rules](../adr/0048-admit-verified-compound-step-targets.md) ·
[Frozen replay](../../tests/fixtures/benchcad-compound-targets/README.md#frozen-gym-replay)

## CI inputs and timing

Both matrices ran at `411c77c1f4bb6dc078940b245e70326a0f32052d` on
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
to profile mass properties on the torsion springs. The full replay
comparison remains a blocker until the pinned outcomes reproduce
on both machines under the existing checks. Local traces and the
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
