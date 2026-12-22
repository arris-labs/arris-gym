# arris 0.15.0 replay report

## Published-wheel comparison

Local comparison at `58f0d799` on Linux x86-64, CPython 3.12.3.
The candidate used a copy of the locked environment with only arris
replaced via `uv pip install --python <candidate>/bin/python arris==0.15.0`.
Both environments ran `python -m pytest -q tests/test_target.py
tests/test_benchcad_compound_replay.py tests/describe`. The control returned 166 passed, one skipped and
17 expected failures. The candidate returned 161 passed, one skipped,
11 expected failures and 11 failures, including six strict unexpected passes.

Rendering the installed wheel with `tools/gen_arris_api.py` adds
`Model.unify_same_domain`, `Model.world_trim_images` and eleven trim evidence
types. Existing public API forms match the generated control reference.
The [arris 0.15.0 release notes](https://github.com/arris-labs/arris/blob/v0.15.0/CHANGELOG.md#0150--2026-12-22)
describe changes to compound mass properties and split-cylinder contact.
Gym has no callers of the two new methods in the control revision.

| Local probe | arris 0.14.0 | arris 0.15.0 |
| --- | ---: | ---: |
| Hollow tube, fused minus sum of imported component volumes | −7.876077143009752e−05 | 0 |
| Hollow tube, fused minus closed-form volume | −5.004265403840691e−05 | 7.275957614183426e−11 |
| Two unit cubes, keep the cube at x = 0 | 0.49999999999999994 | 0.5 |
| Two unit cubes, keep the cube at x = 3 | 0.49999999999999994 | 0.5 |

The volume probe uses the frozen `hollow_tube_013566_s20260505` export,
`Model.read_step`, `Model.fuse_many` and `Model.mass_properties`. Its
closed form is the volume of two chamfered plates from
`test_step_combination_preserves_the_hollow_tube_plate_volume`.
Both omissions run through `Sandbox.run` and `score` against the
`two-cubes` control. All four scores returned `ok`.

The 17 frozen retry programs with recorded diagnostics were replayed
through `Sandbox.run` with dialect `cq`. Both wheels reproduced every
status, message, refusal kind and entity sequence in the captures. The 11
original programs in the frozen retry eligibility reproduced the same
fields on both wheels.

A radius-2, height-3 vertical cylinder built via `Sandbox.run` was read
into a fresh 0.15.0 model. Full check passed with zero unchecked items.
`Model.world_trim_images` returned complete evidence with three regions.
The query is new in 0.15.0. Directed-use and unsupported-body controls
remain for step 6.

The candidate target tests record two changes against the control
expectations. The hollow-tube target now passes the existing volume
preservation check. The middle hinge tangency now yields the existing
Gym policy message `the STEP solids at indices 0 and 1 are touching;
they must be apart`, where the control surfaced a kernel refusal.
The two reconstruction checks against frozen digests also fail on
the candidate. The observed description digest is
`954c16b5623f0305d35f9f376e69d5c1e951faf62a4dfefd9d70dbd5577ce418`,
the outcome digest is
`2cfed339887ebf2c2ec7810c0410645456daf13ccb88ead35f43731df0029e52` and the grade digest is
`6b57fbe183a936cdd3cc8ffe9fb3545f5afcd557a993eab1b3ae957fb1c8d370`.

The compound rescore test still expects the old rounded omission value.
Both omission assertions marked strict xfail pass on the candidate, as
do the torsion-spring verdict assertion and the checked-target assertions
for `flat_link_009653_s20260505`, `knob_008648_s20260505` and
`torus_link_017596_s20260505`. The worm-screw assertion remains an
expected failure. These local results leave the full replay and
cross-architecture checks for subsequent steps.

[Hollow-tube volume fixture](../../tests/fixtures/regression/step-compound-volume/README.md) ·
[Middle hinge tangency fixture](../../tests/fixtures/regression/step-hinge-tangency/README.md) ·
[Compound tests](../../tests/test_benchcad_compound_replay.py)

## Deadline probes

Both Ubuntu 24.04 jobs ran the candidate wheel override at
`bf2363effb8db67f46aaba563217365c6330ffbe`. The current limits held on
both architectures. The C2 fidelity and oracle archives and the Terra
rescore and comparison tables match byte for byte across the two
runners. All 15 C1 scores on each runner share the same digest and
match the local candidate score. The four C2 rows retain their prior
verdicts. The C2 table digest is
`2fa9da844536369209c811598242846fb8b31d68b5329b9a61e5954994de4953`,
and the Terra Gym table digest is
`95a86a8fd68e9435d5b74ead66a961fabec5b2dae9554c96d034b1412d8f2b94`.

| Probe | Limit (s) | Minimum x86-64 margin (s) | Minimum aarch64 margin (s) |
| --- | ---: | ---: | ---: |
| BenchCAD four-worker selection | 240 | 208.30 | 193.13 |
| C1 score, one worker | 60 | 56.00 | 54.11 |
| C1 score, four workers | 60 | 53.82 | 53.97 |
| Terra program | 5 | 4.22 | 3.97 |
| Terra target | 5 | 4.92 | 4.90 |
| Terra score, four concurrent scores | 60 | 54.83 | 54.73 |

[x86-64 timing job](https://github.com/arris-labs/arris-gym/actions/runs/51026360465/job/157538895961) ·
[aarch64 timing job](https://github.com/arris-labs/arris-gym/actions/runs/51026360465/job/157538896632) ·
[Timing artifacts](https://github.com/arris-labs/arris-gym/actions/runs/51026360465#artifacts)

### Local preflight

The timing commands were preflighted in the candidate worktree on
Linux x86-64, CPython 3.12.13, arris 0.15.0 and NumPy 2.3.4.
All four BenchCAD programs and their frozen oracle rows were `ok`.
The four fidelity verdicts remained three `occt_wrong` and one
`agree`. Relative volume deltas moved by at most 8.01e−15 and relative
centroid deltas by at most 2.12e−17 against the committed 0.14.0 table.
The unselected sprocket verdict and all current verdict files were
supplied. The smallest measured 240 s execution margin was 212.38 s.

All 15 lobed-knob scores were `ok`, with exact IoU 1 and reward
0.9394295282786637. The committed program, candidate, target and STEP
digests matched. The smallest 60 s margin was 55.93 s at one worker
and 55.67 s at four workers.

The matched Terra replay returned a score identical to the local timing
call. All four concurrent scores had the serial digest. The smallest
margins were 2.81 s for the program, 3.93 s for the target and 56.16 s
for the concurrent scores.
