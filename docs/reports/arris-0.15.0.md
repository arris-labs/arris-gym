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
