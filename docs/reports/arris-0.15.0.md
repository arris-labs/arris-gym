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
The query is new in 0.15.0. The [readback controls](#c4-reconstruction-readback)
cover directed uses and an unsupported body.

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
expected failure. The [native verification](#cross-architecture-verification)
covers the full replays with the revised expectations.

[Hollow-tube volume fixture](../../tests/fixtures/regression/step-compound-volume/README.md) ·
[Middle hinge tangency fixture](../../tests/fixtures/regression/step-hinge-tangency/README.md) ·
[Compound tests](../../tests/test_benchcad_compound_replay.py)

## Deadline probes

Both Ubuntu 24.04 jobs ran the candidate wheel override at
`bf2363effb8db67f46aaba563217365c6330ffbe`. The current limits held on
both architectures. The C2 fidelity and oracle archives and the Terra
rescore and comparison tables match byte for byte across the two
CI jobs. All 15 C1 scores on each architecture share the same digest and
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

## Local C1 and C2 replays

The candidate worktree at `3f4027eb` ran Linux x86-64, CPython 3.12.13,
arris 0.15.0, NumPy 2.3.4 and reward version 1. C1 and both C2 corpora
used four workers and the frozen inputs. The rescore ran with
`arris-gym rescore benchcad --workers 4 --program-timeout 15 --score-timeout 60`.
The C2 runs used `tools/cq_corpus.py --replay-oracle-rows` with the full
verdict files and deadlines of 240 s for BenchCAD and 30 s for CAD-Recode.

### C1 self-rescore

All 300 rows returned `ok` with exact IoU 1. The mean reward is
`0.9645609971924419`. `tools/rescore_diff.py` found version changes on all
300 rows. Comparing after removing version fields found 179 changes to
the measures score and 42 last-bit changes to reward. Program, target,
candidate and STEP digests match the control on all rows.

Fidelity independently agrees on all 300 programs without verdicts.
Each committed C1 entry matches the corresponding entry in the
BenchCAD C2 table reproduced on both architectures.
293 fidelity rows change a measure delta and seven change only versions.
The nine C1 slice and target tests passed against an isolated copy with
the candidate tables and pin. The fidelity digest is
`44f70d09951b30b79e2c1531fd28da1e6785afe3beaac6f85865c4f35abbbbfa`.

Candidate rescore digest
`41c28d5bcd19b43c33d77709eb4b1d66090a6aa7897b344f53c19f70809f6344`.

### CAD-Recode fidelity

Reach is 968/968. The 918 agreements, 28 kernel refusals and 22
`occt_wrong` disagreements match the control. There are zero Gym
timeouts, unclassified rows and in-subset `cq_bug` rows. The oracle
archive matches the frozen bytes. 852 rows change a measure delta and
116 change only software versions.

Candidate fidelity digest
`9b1a0ea282128a071ab972fa625f73e2524667b84c3bdd7866bac80da6cfec73`.
Frozen oracle digest
`8d28ce1199f0b98f0878bdd63789fcfed2ee2e2648178b9a7289b17f2c1f195f`.

### BenchCAD fidelity

Reach is 15,656/17,900. All 17,900 rows were counted, with zero Gym
timeouts, unclassified rows and in-subset `cq_bug` rows. The oracle
archive matches the frozen bytes. The local execution took about 92
minutes, with a slowest program of 27.54 s. All programs ran before
the cached canonical pass removed five verdicts that the comparator
rejected because their rows now agree.

| Class | arris 0.14.0 | arris 0.15.0 |
| --- | ---: | ---: |
| `agree` | 13,106 | 13,112 |
| `arris_bug` | 54 | 49 |
| `arris_refusal` | 592 | 591 |
| `cq_bug` | 2,243 | 2,243 |
| `occt_wrong` | 1,903 | 1,903 |
| `by_design` | 2 | 2 |

4,496 rows change only software versions. 13,397 more change a measure
delta. The other seven changes are as follows.

- `bellows_004190_s20260505`, `bellows_004879_s20260505`,
  `bellows_009976_s20260505` and `bellows_011849_s20260505` move
  from `arris_bug` to `agree`. Both wheels build the reduced
  notched frustum. The candidate's X extent is within 2.01e−7 of
  ±9.8, while the control extends to ±10 with padding. The clipped-rim
  calculation independently checks both kernels' bounds on each changed
  corpus row. [Reduced frustum](../../tests/fixtures/regression/cq-revolved-cone-notches-bounds/README.md)
- `spacer_ring_008375_s20260505` moves from `arris_bug` to
  `agree`. The reduced slot's positive X maximum is 21.153099263730606
  with padding, within the acceptance tolerance of the surviving
  cylinder at the slot wall. Both bounds classes exercise the padded
  refinement for fitted cone trims.
  [Reduced slot](../../tests/fixtures/regression/cq-chamfer-slot-bounds/README.md) ·
  [Arris cone-trim refinement](https://github.com/arris-labs/arris/commit/7e5bfb30)
- `mounting_plate_016379_s20260505` moves from `OpDegenerateError`
  to `agree`. The reduction retains a bore, the intersecting slot
  and the final chamfer. The candidate and pinned oracle agree on
  volume, area, bounds and face count. The control still refuses the
  junction.
  [Reduced bore and slot](../../tests/fixtures/regression/cq-bore-slot-chamfer-junction/README.md)
- `slotted_plate_010849_s20260505` remains `arris_refusal` with
  `OpDegenerateError`. The old corner refusal named `+e120`,
  `+e135` and `+v80`. The candidate reports a blend fit refusal
  naming `+e22` and `+f60`. The frozen oracle row is invalid.
  [Reduced slotted plate](../../tests/fixtures/regression/cq-slotted-plate-chamfer-after-fillet/README.md)

Before the [bellows evidence update](#remaining-bellows-bounds), the
intermediate fidelity digest was
`119a581f2248ec192b5bf0fa34f4dbe789f6cd0c8dffd3871d9fb314d01241d6`.
Frozen oracle digest
`db298f073af368bc5a73f6856134cd0c8bcafa4bb3a9f6a7911de668fd49136b`.

## Vision2Code

All eleven arms ran with four workers and the 60 s scoring deadline
under the candidate environment used for C1 and C2. The before rows
are the verified 0.14.0 Ubuntu x86-64 artifacts. Each arm keeps the
same frozen inputs, upstream outcomes and statuses. Both pins account
for 720 records, including 310 upstream-scored, 300 paired and 278
useful pairs. There are zero Gym timeouts.

| Arm | Records | Rows with numerical score changes |
| --- | ---: | ---: |
| Pilot | 300 | 1 |
| Matched Qwen | 30 | 0 |
| Matched Bonsai | 30 | 5 |
| Matched Luna | 30 | 8 |
| Matched Terra | 30 | 13 |
| Matched Sol | 30 | 5 |
| Matched Astra | 30 | 8 |
| Expansion Terra | 90 | 39 |
| Expansion Astra | 90 | 39 |
| Qwen default | 30 | 0 |
| Qwen compact | 30 | 0 |

602 rows differ only in software versions. Across the other 118 rows,
exact IoU changes on 89 (maximum 3.74e−13), the measures term on 52
(maximum 2.23e−16), and reward on 24 (maximum 2.02e−13). Program,
body and STEP digests, stages, refusal details and field terms match.
The signed-moment changes in arris 0.15.0 account for volume and
centroid rounding changes in C1, C2 and Vision2Code.
[Every changed row and the digest pairs](../../tests/fixtures/benchcad-vision2code/arris-0.15.0/replay.json) ·
[0.14.0 control artifacts](https://github.com/arris-labs/arris-gym/actions/runs/48895086535#artifacts) ·
[Arris ADR-0144](https://github.com/arris-labs/arris/blob/v0.15.0/docs/adr/0144-measure-volume-and-moments-in-shell-local-frames.md)

### Frozen retries

The offline replay verified the original arms against the corresponding
pin before reading the captured retry history. All 317 attempts and
300 tasks at each budget 0–3 are retained. The capture identities,
upstream grades, costs, timeout provenance, statuses, diagnostics and
body digests match the 0.14.0 control. The numerical score terms changed
on 115 attempts. Budgets 0–3 retain paired counts of 288, 295, 297 and
297, with 266, 271, 273 and 273 useful pairs. The only timeout remains
the upstream scoring timeout on `lobed_knob_004155_s20260505`.

Candidate retry attempt digest
`1f33c96f706ed1d24cc600c3658f2d9b84b8eb39325cbee45f434593af584a04`.
Candidate retry comparison digest
`d6b873ad2f38a4ea805c94f73afc0bb20f2c63e6cd5c8a494011f69fdc5eaf7d`.
The baseline tests verify that changing either digest makes the
corresponding pin fail verification.
[Frozen retry evidence](../../tests/fixtures/benchcad-vision2code/retries/README.md)

## Compound STEP and validation replays

These replays use one worker with the frozen STEP, cloud, prediction
and oracle inputs. The timing selections also use one worker.

| Local timing selection | Deadline (s) | Slowest observed (s) |
| --- | ---: | ---: |
| Compound worm-screw targets | 1800 | 347.14 |
| CAD-Recode reference targets, stem 262 | 10 | 3.15 |
| CAD-Recode model target | 10 | 3.17 |
| CAD-Recode model program | 5 | 2.65 |
| CAD-Recode model alignment | 5 | 2.07 |
| CAD-Recode model score | 30 | 2.07 |
| Cadrille target | 10 | 2.07 |
| Cadrille program | 10 | 1.02 |
| Cadrille alignment | 5 | 0.74 |
| Cadrille score | 30 | 3.01 |

The compound worm screws `011347` and `012486` completed within the
deadline with typed kernel refusals. The Cadrille selection included
SFT stem 560. Its target, program, alignment and score took 0.26 s,
0.73 s, 0.20 s and 0.43 s respectively. The Manifold source build from
ADR-0059 passed the exact prism intersection control.

### Changes by replay

Compare the ordered canonical rows at `ada6f984` and `2ccfa38b` in
`tests/fixtures/`. For each pair, remove only the nested `versions`
fields and compare sorted-key JSON, preserving signed zero. The last
column counts rows with any remaining difference, including measures.

| Replay | Rows | Versions only | Other changes |
| --- | ---: | ---: | ---: |
| BenchCAD compound | 827 | 619 | 208 |
| CAD-Recode references | 968 | 271 | 697 |
| CAD-Recode model | 968 | 251 | 717 |
| Cadrille SFT and RL | 1,936 | 114 | 1822 |

The 71 newly admitted compound targets and 31 newly admitted reference
targets acquire body hashes. Previously admitted target hashes are
stable. The reference changes also appear in each prediction table.
Among existing score records, 19 CAD-Recode IoUs and 13 rewards change,
including the three recovered scores. Cadrille gains 47 score records
and changes 880 IoUs and 937 rewards among existing records, including
the 84 recovered scores. These counts overlap.

Three frozen CAD-Recode predictions change both execution and aligned
body hashes. The table gives SHA-256 prefixes from
[the model rows](../../tests/fixtures/cadrecode-model/replay/rows.jsonl),
in 0.14.0 → 0.15.0 order. No Cadrille prediction body hash changes.

| Stem | Execution | Alignment | Values changed in native readback |
| --- | --- | --- | --- |
| 473 | `0abf2c5623b2` → `824961aaa366` | `4afad1eafbc8` → `386884ff2fc3` | 545 pcurve, 4 vertex and 4 edge values |
| 750 | `e41dabb8d137` → `ffcaa9669a79` | `32e71b182c94` → `aab96e51136e` | 146 pcurve, 8 vertex and 1 edge value |
| 912 | `abcc35bacc10` → `2bceb2c99ac2` | `0e82ad51a1ab` → `1e1e180c141e` | Only vertex tolerances 29 and 30, both now 1e−7 |

Replay the same [prediction bytes](../../tests/fixtures/cadrecode-model/predictions/manifest.json)
through Gym `run` on each pin. Read each checked body into a fresh model
and compare its native JSON by field. The differences are confined to
pcurve knots and control points, vertices and edges. These are consistent
with the kernel's [change to intersection point evaluation](https://github.com/arris-labs/arris/commit/0e678b25).
The [kernel controls](https://github.com/arris-labs/arris/commit/f21d44d8)
independently show pcurve and seam vertex changes. The two-wheel comparison does not isolate a single kernel commit.
All three retain their bounds, face kinds and topology. Stem 473 stays
unscored. Stem 750 keeps its sampled IoU and its reward moves from
0.879151736702763 to 0.8791517367028194. Stem 912 keeps both its exact
IoU and its reward.

### CAD-Recode reference targets

There are 771 admitted targets and 197 target failures among 968 usable
inputs. The 31 newly admitted targets previously failed the compound
centroid check (29 stems) or volume check (two stems). All admitted
targets preserve their oracle material-piece count. Disputed stems
`380` and `983` now pass the independent measures, bringing disputed
admissions from 19 to 21 of 22. Stem `986` still fails the placement
policy. The 16 timing rows match the same rows of the full replay.
The candidate reference digest is
`6d0efd88c6254a1aa1090f91bc42528ad838033e754be046c074c0bd661488c6`.
[CAD-Recode reference rows](../../tests/fixtures/cadrecode-references/replay/rows.jsonl)

### CAD-Recode model and Cadrille

CAD-Recode model rows preserve all 968 original predictions and match
the reference replay's target rows. Stems `26`, `297` and `954` now
score, bringing paired IoUs from 25 to 28. No new failure diagnostic
appears. The model digest is
`5dbe17e728eccd4eb7b554665cfd9a1cd89c800a9ed05f5090f7472b43bf903e`.
[Reduced prediction fixtures](../../tests/fixtures/regression/cadrecode-prediction-score/) ·
[Arris planar trim tessellation change](https://github.com/arris-labs/arris/commit/6642024b)

Cadrille retains 968 rows per checkpoint. Both checkpoints admit 771
targets, including 21 disputed admissions, with 197 target failures.
SFT has 545 paired IoUs and RL has 744. The exact diagnostic inventory
finds no new failures. The 84 crossing-segment scoring failures
removed by the wheel change were previously recorded on 40 SFT and
44 RL rows. Both checkpoints still report a polygon point on another
polygon segment for stem `239`. Neither checkpoint times out. All
76 timing rows match the corresponding full replay rows. The Cadrille
digest is
`880975bfd6067c5d79998c1b00a2ea4d14967a9485c36cbb7129bd0ea72f8184`.
[Cadrille replay evidence](../../tests/fixtures/cadrille/README.md#offline-replay)

### Remaining bellows bounds

The candidate fixes the old notched-frustum reduction but still
overbounds four-notch flanges on 36 corpus rows. A two-flange reduction
reproduces the loose extent. The independently calculated extent is
15.159747 mm, while the candidate reports about 15.19 mm, including
padding. The new fixture supplies the evidence for the 36 existing
verdicts. A repeat of those rows changes only their evidence paths.
The final BenchCAD fidelity digest on both architectures is
`555e8ec415fea99cc1e9d6a3cd8521fe095fd2a153fbf8764aca273bc9ca2ec8`.
[Reduced flanges](../../tests/fixtures/regression/cq-bellows-clipped-flange-bounds/README.md)

### BenchCAD compound STEP targets

All 827 exports pass the frozen input check. The replay admits 157
targets, including 145 eligible after upstream preflight, compared
with 86 and 83 on 0.14.0. All 71 newly admitted targets previously
returned `runtime`. They comprise 52 buckets, nine knobs, six hollow
tubes, three flat links and one torus link. Every admitted target
preserves the frozen oracle material-piece count.

The 51 torsion-spring crashes now return 22 overlap rejections, 21
`OpUnsupportedError` refusals and eight `OpInternalError` refusals.
The internal refusals report either a face arrangement cycle that
does not turn once or a dangling section edge. The latter affects
`torsion_spring_004946_s20260505` and `torsion_spring_018565_s20260505`.
Both report `kernel bug: the face arrangement is not a subdivision: a section edge of f6 ends at a node nothing else reaches`.
The overlap policy
continues to reject the target. Three representative frozen exports
preserve the exact status and message in the target regression tests.
The two worm-screw timing rows match the same rows in the full replay.
There are zero timeouts and crashes. The slowest full replay target
took 327.09 seconds, below the existing 1,800 s limit.

The canonical digest is
`904f1104cb8de4df6867bf2e7569d281387566743d99574313aa055cd77e9953`.
[Compound replay rows](../../tests/fixtures/benchcad-compound-targets/replay.json) ·
[Target regressions](../../tests/fixtures/regression/compound-target-kernel-failures/README.md) ·
[Arris ADR-0144](https://github.com/arris-labs/arris/blob/v0.15.0/docs/adr/0144-measure-volume-and-moments-in-shell-local-frames.md)

## C4 reconstruction readback

The local Linux x86-64 run used CPython 3.12.3, arris 0.15.0 and
NumPy 2.3.4 with `uv run --locked pytest -q tests/describe`. Each
control was built via `run` and read into a fresh model inside the
isolated probe. Full checking returned zero unchecked items. The
tests compare the directed loops against the constructions and check
that every reported use has a reciprocal opposite with the same edge
and reversed world trim image.

| Body | Regions | Directed uses | World trim images |
| --- | ---: | ---: | --- |
| Cylinder | 3 | 6 | Full-turn rims and both opposite uses of the seam at (2, 0) |
| Turned-seam cylinder | 3 | 6 | Both seam uses move to (0, 2) |
| Angular split cylinder | 4 | 12 | Complementary half turns and two shared generators |
| Axial split cylinder | 4 | 10 | Wall intervals [0, 1] and [1, 3], paired over the full rim at z = 1 |
| Plate-4001 | 8 | 36 | Inward walls and cap holes with the exact spatial centers at x = ±4.001 |
| Plate-4002 | 8 | 36 | Inward walls and cap holes with the exact spatial centers at x = ±4.002 |
| Plate-split-bore | 9 | 42 | Two inward half walls on the left bore, shared generators and complementary cap arcs at x = −4.001 |
| Tied-caps | 0 | 0 | Incomplete, reason `boundary`, entity `Face` 0 |

The native chart controls still observe the rounded radian discrepancy and
the one-representable-value plate cap offset. The decoded world trim images
supply per-face evidence. A proof across regions remains open under
[ADR-0061](../adr/0061-grade-proven-reconstruction-boundary-agreement.md)
and [ADR-0062](../adr/0062-defer-cylinder-grading-with-rounded-angular-trims.md).
The frozen replay has zero readback, native write or worker failures
and grading version 2 credits 0/5.

| Payload | Count | SHA-256 |
| --- | ---: | --- |
| Descriptions | 3 distinct | `954c16b5623f0305d35f9f376e69d5c1e951faf62a4dfefd9d70dbd5577ce418` |
| Outcomes | 4 (3 `ok`, 1 `syntax`) | `2cfed339887ebf2c2ec7810c0410645456daf13ccb88ead35f43731df0029e52` |
| Grades (version 2) | 5 (4 undecided, 1 `syntax`) | `6b57fbe183a936cdd3cc8ffe9fb3545f5afcd557a993eab1b3ae957fb1c8d370` |

[Reconstruction fixtures](../../tests/fixtures/reconstruction/README.md) ·
[Directed-use tests](../../tests/describe/test_grader_evidence.py) ·
[Arris ADR-0152](https://github.com/arris-labs/arris/blob/v0.15.0/docs/adr/0152-decode-cardinal-cylinder-trims.md) ·
[Arris ADR-0153](https://github.com/arris-labs/arris/blob/v0.15.0/docs/adr/0153-certify-cardinal-plate-trims.md)

## Cross-architecture verification

All 26 jobs across the seven workflows passed at
[`2ccfa38b80f0dd14bcf7ae0305a3aa536d2ec71b`](https://github.com/arris-labs/arris-gym/commit/2ccfa38b80f0dd14bcf7ae0305a3aa536d2ec71b)
on `plan/bump-arris-0-15`. They used native Linux x86-64 and aarch64
runners with locked arris 0.15.0 and NumPy 2.3.4. Both gate jobs used
Ubuntu 24.04. C1, C2 and
Vision2Code used four workers. The compound and validation workflows
used one worker and completed their timing jobs before the full replays.

- Both CI gates passed `uv sync --locked` and `tools/gate.sh`, including
  the reconstruction tests. The three [C4 digests](#c4-reconstruction-readback)
  reproduced with four undecided attempts and one syntax failure, for 0/5
  credit under grading version 2.
- `tools/rescore_diff.py` found both [C1 tables](#c1-self-rescore) equal
  to the local candidate table. All 300 programs returned exact self-IoU
  1. Replay wall time was 251.09 s on x86-64 and 191.14 s on aarch64.
- Both [C2 fidelity tables](#local-c1-and-c2-replays), frozen oracle rows
  and reports matched the local evidence. BenchCAD counted 17,900 inputs,
  with reach 15,656 and 13,112 agreements. CAD-Recode counted 968 inputs,
  with reach 968 and 918 agreements. Both had zero timeouts, unclassified
  rows and in-subset `cq_bug` rows.
- All eleven [Vision2Code](#vision2code) Gym and comparison digest pairs
  and their tables matched the local candidate. The [frozen retries](#frozen-retries)
  reproduced the attempt rows and comparison at all four budgets.
- The [compound and validation replays](#compound-step-and-validation-replays)
  matched the local canonical rows and digests, including the timing
  selections. The two worm-screw controls completed in 713.90 s on
  x86-64 and 733.67 s on aarch64. The full compound replays took
  3,333.31 s and 4,037.32 s respectively. The Cadrille timing jobs passed the
  Manifold prism control with at least 3.99 s of headroom across the
  bounded stages. There were zero Gym timeouts.

### Gate concurrency

The initial candidate `b429a871` hit 5 s worker deadlines in all three
x86-64 attempts. The first timed out on CAD-Recode stem `983`. The
second timed out on BenchCAD flanged tee `000436` and the Vision2Code
expansion Terra program `lobed_knob_007894_s20260505`. The third timed
out on stem `983` and the XZ tee case `16.915-16.7-13.85-14.065-XZ`.
The matching aarch64 gate passed. The full CAD-Recode reference replay
imported stem `983` in 3.61 s on x86-64 and 2.94 s on aarch64 under
the calibrated 10 s deadline with the pinned row. All 24 replay and
timing artifacts from the initial candidate matched the corresponding
local outputs.
[x86-64 attempt 1](https://github.com/arris-labs/arris-gym/actions/runs/51328340463/job/158568841538) ·
[x86-64 attempt 2](https://github.com/arris-labs/arris-gym/actions/runs/51328340463/job/158583215572) ·
[x86-64 attempt 3](https://github.com/arris-labs/arris-gym/actions/runs/51328340463/job/158596319937)

The first three affected tests passed locally in sequence, including
with the process pinned to one logical CPU. Running the same three
tests concurrently on one logical CPU reproduced the target timeout
on `983` and a worker timeout on the flanged tee. The x86-64 CI gate
uses the existing `ARRIS_GATE_CAP=1` setting under
[ADR-0056](../adr/0056-split-the-offline-gate-into-fixed-pytest-groups.md)
to run its fixed groups one at a time with the same deadlines. The local
pre-commit gate passed every group and the offline oracle suite at that cap.
The x86-64 CI gate ran all pytest groups in 1,521 s and passed 69 offline
oracle tests with the two recorded xfails.

### Native jobs and artifacts

The job links show whole-job durations. The ZIP hashes include runner
metadata and timings. Each downloaded archive matched its GitHub
artifact hash.

| Check | x86-64 job | aarch64 job |
| --- | --- | --- |
| Locked gate and C4 | [1701 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485172/job/158623918030) | [790 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485172/job/158623917789) |
| C1 self-rescore | [270 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485172/job/158623918237) | [205 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485172/job/158623918157) |
| BenchCAD fidelity | [4573 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485321/job/158623916216) | [2285 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485321/job/158623915875) |
| CAD-Recode fidelity | [82 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485321/job/158623916352) | [70 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485321/job/158623916329) |
| Vision2Code and frozen retries | [447 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485262/job/158623916244) | [368 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485262/job/158623915985) |
| Compound timing | [730 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485167/job/158623915809) | [748 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485167/job/158623915427) |
| Compound targets | [3355 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485167/job/158632564573) | [4058 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485167/job/158632564429) |
| Reference timing | [37 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485261/job/158623915565) | [31 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485261/job/158623916018) |
| CAD-Recode references | [192 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485261/job/158624415754) | [115 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485261/job/158624415706) |
| CAD-Recode model timing | [75 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485285/job/158623916275) | [65 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485285/job/158623915798) |
| CAD-Recode model | [232 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485285/job/158624860088) | [350 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485285/job/158624860179) |
| Cadrille timing and Manifold control | [257 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485180/job/158623916264) | [292 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485180/job/158623915514) |
| Cadrille | [1911 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485180/job/158627353942) | [2200 s](https://github.com/arris-labs/arris-gym/actions/runs/51344485180/job/158627353806) |

| Downloaded artifact | SHA-256 of archive |
| --- | --- |
| [rescore-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/51344485172/artifacts/17667877983) | `6b75d6caaf36d33a5609f64d9a1160ffd1ca96741d235ddbd49d4121e21c8dde` |
| [rescore-ubuntu-latest](https://github.com/arris-labs/arris-gym/actions/runs/51344485172/artifacts/17666539247) | `a33655a194defe4e9da2511f8ad2dc130b816dd24c8d46062aca42fa24a0c6e9` |
| [fidelity-benchcad-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/51344485321/artifacts/17670946163) | `599e18c4f655b687ebc6e94b787a9384cafef8bb7ed32d4ff393cf7a33325733` |
| [fidelity-benchcad-ubuntu-latest](https://github.com/arris-labs/arris-gym/actions/runs/51344485321/artifacts/17674001963) | `4827bed463ca3ebbe2596bf2eb046f22c7891aff72ad1e0609592ec5203190e9` |
| [fidelity-cadrecode-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/51344485321/artifacts/17667981037) | `fe715301a5e98c4919e9dedff9b93f80944932c75f663c061b7e22a38b0b8615` |
| [fidelity-cadrecode-ubuntu-latest](https://github.com/arris-labs/arris-gym/actions/runs/51344485321/artifacts/17668580115) | `377ed0c34c01ffe22472aab971c412fb45df6175ddf90293ae01ab7fada2c853` |
| [arris-0.15.0-replay-ubuntu-24.04](https://github.com/arris-labs/arris-gym/actions/runs/51344485262/artifacts/17667599487) | `e5aecfbe9b01eaf5831b143f37de268d148bd7aeafc3b6fcfe94a9c6c8aaca0c` |
| [arris-0.15.0-replay-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/51344485262/artifacts/17667744144) | `7a885079c9c9206fdabe985ddbf2c4799cf73b95f7520134e742800e554f1cb1` |
| [compound-replay-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/51344485167/artifacts/17675180497) | `e50162bf2fda66f66ea8ffa7b04f8c339c2695bbb8497a3742b7dbb1be3e4711` |
| [compound-replay-ubuntu-latest](https://github.com/arris-labs/arris-gym/actions/runs/51344485167/artifacts/17673098657) | `b070ae0ce752fecd9f6abbcfdbdd4acecef087e1d818e68d0372fe5de152b2f0` |
| [compound-timing-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/51344485167/artifacts/17668027245) | `ab88301bcd007e76c0137b08c60f2c4571664f4455fb2ce6cbb5d5f070ffe06e` |
| [compound-timing-ubuntu-latest](https://github.com/arris-labs/arris-gym/actions/runs/51344485167/artifacts/17668246747) | `b512632958fad081abd734fa2aeada651198478835f810bfe5848176c8d4f05c` |
| [cadrecode-replay-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/51344485261/artifacts/17667317551) | `4a669f04f8a969592cf12be99f08db2662f36b6da31f783a33cb312dc21eadd8` |
| [cadrecode-replay-ubuntu-latest](https://github.com/arris-labs/arris-gym/actions/runs/51344485261/artifacts/17668850044) | `4b863b147d0ec2b33d4bac9aa4e1e139b6e7643de11e479f4415c2ddce0a9c8b` |
| [cadrecode-timing-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/51344485261/artifacts/17668240234) | `41a650925c5aff83534bfeb1cb4d07de48625e16d5ed7be03d97e00ccfd67095` |
| [cadrecode-timing-ubuntu-latest](https://github.com/arris-labs/arris-gym/actions/runs/51344485261/artifacts/17668111278) | `4423530efd6fd175a255b5f26eeb7fa7f4cf9140d3c91e409615a09ba1d86c45` |
| [cadrecode-model-replay-ubuntu-24.04](https://github.com/arris-labs/arris-gym/actions/runs/51344485285/artifacts/17667559270) | `50120ea63faae2ed1082e89388017752cd10d7d8e87b0418508ee20aa20f211e` |
| [cadrecode-model-replay-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/51344485285/artifacts/17668256302) | `0e936dd88ed5148dd240b403c59caa5743e74fcf934781da4f8ac4163af63d7d` |
| [cadrecode-model-timing-ubuntu-24.04](https://github.com/arris-labs/arris-gym/actions/runs/51344485285/artifacts/17667492051) | `82682d4198e2ecb40da7870f41dfce136656f63b0bc1f418eb54a9562efb99e7` |
| [cadrecode-model-timing-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/51344485285/artifacts/17667157191) | `b2fb4e6122d3f3e02b4bc90a8e8e50c71b3aab83ef7fe7188f718518acfc26d4` |
| [cadrille-replay-ubuntu-24.04](https://github.com/arris-labs/arris-gym/actions/runs/51344485180/artifacts/17671350929) | `0160d759afd7dae97ab127d055e1fc13fa63b9a9c3461e8ae631e23a5ac7b000` |
| [cadrille-replay-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/51344485180/artifacts/17671805184) | `4b9c3ee72f360e797da0ab669956e07de16fe7aa66e56646a5e0b26eb9fedac0` |
| [cadrille-timing-ubuntu-24.04](https://github.com/arris-labs/arris-gym/actions/runs/51344485180/artifacts/17668135800) | `a571c03a65d31a7d7cea88fe312ae2136147d3c4b5aae1e7afcd1e0455b5f11c` |
| [cadrille-timing-ubuntu-24.04-arm](https://github.com/arris-labs/arris-gym/actions/runs/51344485180/artifacts/17667981701) | `f5535fd38305496d22f83762cf5de0351a874aa33f315be91fdf82a4bd795996` |
