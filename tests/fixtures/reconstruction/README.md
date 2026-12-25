# Reconstruction fixtures

These programs are original arris-gym constructions under the repository's
[MIT licence](../../../LICENSE-MIT). Source and expected geometry come from
the constructions below.

- [plate-4001](plate-4001/program.py) and [plate-4002](plate-4002/program.py)
  cut two radius 1 mm cylinders along +Z from a centred 20 × 20 × 2 mm
  plate. Their axes pass through (±4.001, 0) mm and (±4.002, 0) mm
  respectively. The six planes and two cylinders yield 12 box-edge
  adjacencies and four between the holes and caps. Each bore adds one
  to the genus. The cylindrical seams add no pair.
- [tied-caps](tied-caps/program.py) extrudes two separate rectangles
  on the same workplane. The lower caps have identical surface records,
  as do the upper caps. The incidence of each cap is with the four sides
  in its own component.

- [cylinder](cylinder/program.py) starts at the origin and runs 3 mm along
  +Z with radius 2 mm. The two planar caps each meet the curved face.
- [cylinder-split](cylinder-split/program.py) extrudes the same disk from
  two complementary semicircles. The two outward wall patches share both
  generators and have different trim intervals.
- [cylinder-split-bands](cylinder-split-bands/program.py) fuses two
  extrusions of a two-semicircle disk at z = 1 mm. Each of the two bands
  has half walls with generators on world +Y and −Y. One half starts on
  −Y and passes through +X before reaching +Y.
- [cylinder-turned-seam](cylinder-turned-seam/program.py) extrudes the
  same disk with the sketch X axis pointing along world +Y. The seam
  moves from (2, 0) mm to (0, 2) mm.
- [cylinder-reversed-axis](cylinder-reversed-axis/program.py) builds the
  same cylinder downwards from z = 3 mm and supplies a signed zero for y.
- [cylinder-shifted](cylinder-shifted/program.py) moves the axis to
  (1, −2) mm. [cylinder-shorter](cylinder-shorter/program.py) lowers only
  the top cap to 2 mm. [cylinder-next-radius](cylinder-next-radius/program.py)
  increases the radius by one representable value.
- [cylinder-extra-material](cylinder-extra-material/program.py) adds
  a separate radius 1 mm cylinder centered at (8, 0) mm with the same cap
  heights. Both full outward boundaries must be accounted for.
- [plate-split-bore](plate-split-bore/program.py) cuts the plate-4001
  left bore with a two-semicircle tool. Two inward wall patches share
  both generators in the finished plate.
- [plate-blind-bore](plate-blind-bore/program.py) stops the plate-4001 left
  bore at z = 0 mm and leaves the right bore through the full plate.
- [plate-cavity](plate-cavity/program.py) adds an enclosed 2 × 2 × 1 mm
  rectangular cavity between the two through bores of plate-4001.
- [syntax](syntax/program.py) is the original one-token input `if`. Its
  `syntax` outcome occupies the fourth row of the frozen outcome table.

The [grader evidence tests](../../describe/test_grader_evidence.py) read
back the split-wall and changed-seam bodies in isolation and check the
oriented records, shared edges and chart intervals. They also verify the
one-representable-value gap between the right bore's cap chart center and
3D circle in plate-4001 and the split-bore variant. See
[ADR-0061](../../../docs/adr/0061-grade-proven-reconstruction-boundary-agreement.md).
The [cylinder grade tests](../../describe/test_cylinder_grade.py)
compare the cylinder and the [angular](../regression/arris-cylinder-angular-trim/)
and [axial](../regression/arris-cylinder-axial-subdivision/) subdivision
reproducers in both argument orders. They match the original, turned
seam, reversed axis, angular split, axial split and combined split. They
prove a difference for a shifted or shortened cylinder, a one-step
radius change and an added separate cylinder. The raw chart regressions
still exercise rounded angles. Grading version 3 uses the certified
world trim images and proves coverage and closure across the patches
under [ADR-0063](../../../docs/adr/0063-grade-proved-cylinder-boundaries.md).

The [single-bore reproducer](../regression/arris-bore-cap-trim-center/)
isolates the different cap and rim centers. The evidence tests verify an
undecided grade for the reproducer on arris 0.15.0. Grading version 4
uses the plate proof in
[ADR-0064](../../../docs/adr/0064-grade-proved-two-bore-plates.md).
The same-plate and split-bore comparisons match and shifted bores prove
a difference.

The [grading tests](../../describe/test_grading.py) keep five ordered
attempts. They compare the rebuilt plate-4001, plate-4002 and cylinder to
their own targets, then the rebuilt plate-4002 against plate-4001, then
the syntax fixture against the cylinder. Four builds succeed and one
returns `syntax`. The three rebuilds match, the cross-plate attempt
proves a difference and the syntax attempt has no grade. The lower
bound is 3/5. The comparison controls retain the incomplete trim reason
`boundary` and entity `Face` 0 for tied-caps by side. The witnessed
differences retain and count the blind-bore and cavity trim diagnostics
by side. Fault controls exercise native readback, JSON write and trim
query refusals, worker failure and recovery. The table keeps one row
per attempt for arbitrary program text.

## Interior horizontal witnesses

The [isolated readback tests](../../describe/test_grader_evidence.py) build
the authored plate and both variants through `run` on arris 0.15.0. Each
passes Full with zero unchecked items in a fresh model. The whole-body
trim query gives `boundary` with zero regions for both variants. The local
Linux x86-64 run reports face 6 for the blind bore and face 4 for the cavity.

| Construction | Patch in the checked native body |
| --- | --- |
| Blind bore | The floor at z = 0 has one positively wound full circle of radius 1 mm about (−4.001, 0). The spatial circle and chart circle agree exactly in the horizontal plane frame. The native range is the full-turn encoding and both endpoints reference its exact seam vertex. The wall uses the same edge with the opposite orientation. |
| Enclosed cavity | The lower cavity face at z = −0.5 has four directed axis-aligned line segments forming a rectangle with corners (±1, ±1). The native ranges carry the exact spatial and chart endpoints. Consecutive segments share their endpoint vertices and every segment has an opposite side-face use in the same shell. The face occurrence is reversed relative to its stored plane. |

Both patches are reached from the solid through an oriented shell and
face occurrence. The stored chart boundary winds positively and encloses
a nonzero area. The disc uses the pinned
[cardinal trim encoding](https://github.com/arris-labs/arris/blob/v0.15.0/docs/adr/0152-decode-cardinal-cylinder-trims.md)
of two half turns with matching spatial and chart bases. Plate-4001's
complete trim regions place all its horizontal
patches at z = −1 or z = 1. Its vertical faces and cylindrical walls
intersect each strict interior height in curves, so they cannot contain
either open horizontal patch.

The tests challenge each witness with a collapsed trim, an unreferenced
face, an absent opposing use and equality with each cap of the comparison
interval. The witness runs even when whole-body trim images are incomplete.

The [plate comparison controls](../../describe/test_plate_comparison.py)
exercise the plate proof through the private worker in both candidate
and target orders.
They match reordered cuts and a split bore, and distinguish the shifted
plate, a proved solid cylinder and the two witnessed variants. Each
witness preserves the incomplete trim reason and face on the side that
reports it. The single-bore reproducer and mixed-axis cylinder controls
remain undecided. Generated quarter-millimetre constructions exercise
reordered cuts and a change to each bound, bore coordinate and radius.

## Frozen tables

[description-v1.json](description-v1.json) is a hand-authored schema fixture
under the same MIT licence. It pairs a cylinder and a NURBS record to
exercise optional surface fields, signed zero, a local adjacency pair and
whole-body measures. Its measures are synthetic and it represents no
checked target.

The [fixture test](../../describe/test_rebuild.py) rebuilds the two plates
and the cylinder using only the description bytes. Box planes supply the
plate extents. Cylindrical surfaces supply bore centers and radii or the
solid cylinder's axis and radius. The two cap positions supply height.
The test checks the authored dimensions and adjacencies against the
rebuilt surfaces. Plane positions and hole offsets are compared exactly.
Volume and area are checked against the analytic values.

[digests.json](digests.json) pins the results of
`uv run --locked pytest -q tests/describe` after the analytic assertions
pass. The description digest uses three compact UTF-8 documents in
plate-4001, plate-4002, cylinder order. The outcome digest uses four compact
JSON rows in the same order followed by syntax. The rows contain the
fixture source and licence, program digest, dialect, status, message,
dependency versions, whole-body measures and rebuilt adjacency. Syntax
has null measures and adjacency. Each document and row ends in one LF
for the digest.

The grade digest covers the five ordered attempts above. The test checks
the grades and counts from construction before hashing compact UTF-8 JSON
rows with sorted keys and one LF per row. The rows record versions for both
executions. Per [ADR-0011](../../../docs/adr/0011-a-target-is-the-oracles-step-read-in-a-step-worker-and-committed.md),
only the arris-gym version is omitted from each side's version fields
for hashing. A second replay starts fresh program, description and
comparison workers, checks that the three target descriptions are
distinct, and must reproduce the grade digest.

## Grade verification

Grading version 4 reproduces all three pins locally on Linux x86-64.
The Ubuntu 24.04 CI gates for v4 on x86-64 and aarch64 are pending.

### Grading version 3 on arris 0.15.0

Both Ubuntu 24.04 jobs ran `uv sync --locked` and `tools/gate.sh` at
revision `a919e26f151b53655b070e4a62ce4f97d4eda499`. The reconstruction
suite in each gate checked all three pins and replayed the grade table
twice in fresh workers. The cylinder controls pass in both argument
orders with zero wrong and zero undecided grades. Grading version 3
admits proved vertical solid cylinders under ADR-0063.

- [x86-64 on Ubuntu 24.04](https://github.com/arris-labs/arris-gym/actions/runs/51785398190/job/160094252339)
- [aarch64 on Ubuntu 24.04](https://github.com/arris-labs/arris-gym/actions/runs/51785398190/job/160094251910)

The [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/51792071827/job/160115501527)
and [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/51792071827/job/160115501507)
gates reproduced the same three pins at `4727f244` with the mixed-axis
regressions included.

All five targets build `ok`. The candidates yield four `ok` builds and
one `syntax` failure. The grades in order are undecided, undecided, match
and undecided, followed by the syntax attempt with no grade. There are
zero proven differences, readback failures, native write refusals, trim
query refusals or worker failures. The lower bound is 1/5. The three
target descriptions are distinct.

| Payload | Count | SHA-256 |
| --- | ---: | --- |
| Descriptions | 3 | `954c16b5623f0305d35f9f376e69d5c1e951faf62a4dfefd9d70dbd5577ce418` |
| Outcomes | 4 (3 `ok`, 1 `syntax`) | `2cfed339887ebf2c2ec7810c0410645456daf13ccb88ead35f43731df0029e52` |
| Grades (version 3) | 5 | `1e596b22e422b91679bfb9ac6f874c559a7b258c1bec65acae941125868d70bd` |

### Grading version 2 on arris 0.14.0

Grading version 2 reproduces the grade pin in fresh workers on x86-64
and aarch64.
All five targets build `ok`. The five candidates yield four `ok` builds
and one `syntax` failure. The comparisons return four undecided grades
with zero matches, proven differences, readback failures, native write
refusals or worker failures. The lower bound is 0/5. The three target
descriptions are distinct. Grading version 2 admits zero families.
Grader acceptance remains open with vertical cylinders and two-bore
plates deferred.

Both Ubuntu 24.04 jobs checked all three pins at revision
`cb5d9f9e86449e47e391b8d1f45781170127c84c` using `uv sync --locked` and
`tools/gate.sh`. The grouped gate includes the reconstruction suite,
which can also run via `uv run --locked pytest -q tests/describe`. Both
jobs used CPython 3.12.3, arris 0.14.0, NumPy 2.3.4, Pydantic 2.14.3,
pydantic-core 2.50.4, Hypothesis 6.170.15 and pytest 9.2.0.

- [x86-64 on Ubuntu 24.04](https://github.com/arris-labs/arris-gym/actions/runs/50569052721/job/156036452658)
- [aarch64 on Ubuntu 24.04](https://github.com/arris-labs/arris-gym/actions/runs/50569052721/job/156036452383)

| Payload | Count | SHA-256 |
| --- | ---: | --- |
| Descriptions | 3 | `1bf4a0b2d87f417ec3218306f45ec59738d7632e15f531f909605d9beae5b15e` |
| Outcomes | 4 (3 `ok`, 1 `syntax`) | `cfbd29785f63fe65d3c49857768bf930b889c2e8a62399936ac67db534a39057` |
| Grades (version 2) | 5 | `ea53907a8a0ea03f8b363794151812edc02a6c1fe5d6838b996c98ce79b508ae` |

### Grading version 2 on arris 0.15.0

The [version 2 replay](../../../docs/reports/arris-0.15.0.md#c4-reconstruction-readback)
produced three distinct descriptions, four outcomes and five attempts.
Four attempts were undecided and one had a syntax failure. The lower
bound was 0/5. The grade digest was
`6b57fbe183a936cdd3cc8ffe9fb3545f5afcd557a993eab1b3ae957fb1c8d370`.

### Cylinder evidence on arris 0.15.0

The [isolated readback probe](../../describe/test_grader_evidence.py) checks
all admitted cylinder controls and all three two-bore plates after Full checking
with zero unchecked items. Every cylinder control returns complete world
trim images. The probe checks the supports and directed loops against
construction and checks that every use has a reciprocal opposite with
the same edge and reversed world trim image. The reversed-axis wall is
outward with start ray −X and sweep −2, with cap normals down at z = 0
and up at z = 3. The next-radius control retains the binary64 value
one step above 2 mm in its disks, wall and rim images.

| Cylinder controls | Shells | Regions | Directed uses | Vertices | Edges |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original, turned seam, reversed axis, shifted, shorter, next radius | 1 | 3 | 6 | 2 | 3 |
| Split cylinder and angular reproducer | 1 | 4 | 12 | 4 | 6 |
| Axial reproducer | 1 | 4 | 10 | 3 | 5 |
| Combined angular and axial splits | 1 | 6 | 20 | 6 | 10 |
| Extra material | 2 | 6 | 12 | 4 | 6 |

Each cylinder control has one native solid body with forward shell
occurrences and empty free edge and vertex lists. The probe resolves the
references to the native shells, faces, edges, vertices, surfaces, curves
and face-chart curves. Tied-caps also has one native solid body and two
shells. Its trim evidence is incomplete with reason `boundary` and entity
`Face` 0. The raw chart counterexamples remain in the suite.
The [mixed-axis regressions](../../../docs/BACKLOG.md#mixed-axis-cylinder-trims)
exercise two additional constructions outside the admitted controls.
Both pass Full but lack complete evidence and remain undecided.

The [inventory tests](../../describe/test_native.py) check the adapter
against a cylinder whose handles the native writer compacts. They
exercise missing and duplicate seam uses, wrong loop roles, incorrect
opposites and directed images, unresolved references, duplicate
occurrences, unused records and free entities. The isolated probe runs
the same adapter on every cylinder control after checked readback. The
shell proof checks the directed disk and wall loops against their analytic
supports and requires one wall per angular sector in each height band.
The [shell tests](../../describe/test_cylinder_boundary.py) exercise
one-step gaps and overlaps at the join and changes to individual trim
images.

### Grading version 1

Both Ubuntu 24.04 jobs checked the three pins at revision
`1fd28c0c8e921575f093da15d60b1d264582f43e` using `uv sync --locked` and
`tools/gate.sh`. Grading version 1 at that revision produced one match,
three undecided comparisons and one syntax failure with grade digest
`10bd7ab058f09f9691ad7997856656bf10784e78f165b8f774341139f7b49980`.
[ADR-0062](../../../docs/adr/0062-defer-cylinder-grading-with-rounded-angular-trims.md)
supersedes the cylinder proof used in that replay.

- [x86-64 on Ubuntu 24.04](https://github.com/arris-labs/arris-gym/actions/runs/50563881507/job/156020355129)
- [aarch64 on Ubuntu 24.04](https://github.com/arris-labs/arris-gym/actions/runs/50563881507/job/156020354872)

### Description and outcome baseline

Both native CI jobs passed at revision
`7590a0b83f542849b354cce92a21511124e772d6`. Each ran `uv sync --locked`
and `tools/gate.sh`, whose grouped pytest run includes the reconstruction
suite and checks both pins. To run the suite by itself, use
`uv run --locked pytest -q tests/describe` (36 tests).

- [x86-64 on Ubuntu 24.04](https://github.com/arris-labs/arris-gym/actions/runs/50543064354/job/155955059329)
- [aarch64 on Ubuntu 24.04](https://github.com/arris-labs/arris-gym/actions/runs/50543064354/job/155955059384)

The locked environment uses CPython 3.12.3, arris 0.14.0, NumPy 2.3.4,
Pydantic 2.14.3, pydantic-core 2.50.4, Hypothesis 6.170.15 and pytest 9.2.0.
Both jobs matched these SHA-256 pins.

| Payload | Count | SHA-256 |
| --- | ---: | --- |
| Descriptions | 3 | `1bf4a0b2d87f417ec3218306f45ec59738d7632e15f531f909605d9beae5b15e` |
| Outcomes | 4 (3 `ok`, 1 `syntax`) | `cfbd29785f63fe65d3c49857768bf930b889c2e8a62399936ac67db534a39057` |
