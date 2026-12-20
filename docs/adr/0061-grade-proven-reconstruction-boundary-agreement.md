# ADR-0061: Grade proven reconstruction boundary agreement

- Status: accepted
- Date: 2026-12-20

## Decision

Grade [boundary agreement](../../GLOSSARY.md#programs-and-outcomes)
between a checked candidate and its private target. Compare defining
binary64 coordinates exactly in world space, with signed zeros equal.
Equivalent frames, traversal orders, seams and subdivisions preserve credit
when they preserve the oriented regions. Account for all material sides,
components and cavities. Description v1 and its collision rules stay as
specified by [ADR-0060](0060-preserve-binary64-reconstruction-parameters.md).

Use a private comparison job under the existing sandbox limits. Send checked
body bytes to the comparison worker, which reads each body in a fresh model
and requires the full check on each. Keep the target outside the program
worker. Keep geometry and frozen grading records in `describe/` and worker
dispatch in `sandbox/`. Keep diagnostics verbatim and use diagnostic bodies
only for diagnosis
([ADR-0050](0050-checker-failures-preserve-the-diagnostic-body.md)).
Version the grading rule independently of the reward
([ADR-0021](0021-an-arris-bump-moves-the-recorded-arris-version-not-the-rewards.md)).

Return match when a proof establishes identical oriented regions, proven
difference when evidence establishes different regions, and undecided
when proof runs out. Each attempt earns 1 for a match and 0 otherwise.
Keep execution outcomes and comparison job failures distinct from grades
and count each reason. Retain invalid target rows and block publication
when any target is invalid. Report proven matches divided by all frozen
attempts as a lower bound. Keep exact values and diagnostics in frozen
attempt order and exclude timing.

## Readback evidence on arris 0.14.0

The [evidence tests](../../tests/describe/test_grader_evidence.py) build
programs through `run` and inspect their body bytes in a separate isolated
job. Readback uses a fresh model and passes `check(body, "full")` with no
unchecked rows for these fixtures.

| Construction | Wall evidence after readback |
| --- | --- |
| [Cylinder](../../tests/fixtures/reconstruction/cylinder/program.py) and [changed seam](../../tests/fixtures/reconstruction/cylinder-turned-seam/program.py) | One outward wall spanning a full turn. The generator moves from (2, 0) to (0, 2). The native loop retains both oppositely directed uses while `faces_of` names the wall once. |
| [Split cylinder](../../tests/fixtures/reconstruction/cylinder-split/program.py) | Two outward walls on the same cylindrical support share both generators. Their angular intervals in the common chart are [0, π] and [−π, 0] at chart heights 0 to 3 mm. |
| [Split bore](../../tests/fixtures/reconstruction/plate-split-bore/program.py) | Two inward walls on the left bore share both generators. Their angular intervals are [0, π] and [−π, 0] at chart heights 1 to 3 mm, corresponding to world heights −1 to 1 mm. |

In each split construction, complementary arcs on the same rim share
their world circle and unordered endpoints. `CurveInfo` gives the
support and endpoints. The endpoints alone leave the arc undecided.
Incidence gives neighbors and omits the multiplicity needed to recover
the two uses of a seam.

The documented `Model.write_body_json` binding emits native `ARRISBDY`
version 1 on this wheel. The fixtures expose oriented shell faces,
ordered coedges, their face-chart curves and each shared edge's parameter
range. Applying that range to each coedge's chart curve recovers the
rectangles in these wall fixtures. A local adapter to the pinned
format can use that evidence. It must reject unrecognised records,
invalid references and unsupported curves or orientations. The Python
binding exposes no compatibility guarantee for that internal schema.
Handles serve only for local incidence and never contribute to equality.

A full check establishes kernel validity within its model precision.
In both the [original plate](../../tests/fixtures/reconstruction/plate-4001/program.py)
and the split-bore control, the right bore's cap pcurve has chart center
`14.001000000000001` relative to a plane origin at x = −10 mm. Mapping
that stored value exactly gives x = `4.001000000000001` mm, one
representable value above the 3D circle and cylinder axis at `4.001` mm.
The shared edge establishes incidence. Exact geometry of the two incident
trim images needs independent evidence.

## Proof obligations

For a vertical cylinder prove complete closed disks at two cap heights
and the entire cylindrical wall between them. For the plate prove its
rectangular exterior and both closed circular openings strictly inside
both caps, with disjoint complete inward walls joining their rims.
Prove support, material side, contour role, coverage and closure.
For split walls verify the analytic chart loops and their relation to
the world edges. Account for seam uses and require every generator and
rim use to have the expected incident patches and orientation. Check
coverage in a common angular chart with seam wraps and test for gaps and
overlaps. A full-period wall can disregard its frame's angular phase
once its coverage is proved. Resolve every face, loop, coedge, shell
and free entity before claiming the family form. An additional feature
or a changed coordinate needs evidence of a boundary difference.

Use exact defining coordinates and analytic trim evidence. A checked body,
equal bytes, measures, face counts, adjacency, selector groups and reward
scores cannot certify boundary agreement
([ADR-0001](0001-a-program-runs-on-a-fresh-model-in-a-forked-process.md),
[ADR-0005](0005-the-agreement-tolerance-is-set-from-a-calibration-set.md),
[ADR-0008](0008-the-iou-is-exact-where-the-kernel-answers-and-sampled-on-a-jittered-grid-elsewhere.md),
[ADR-0009](0009-the-surface-term-is-a-seeded-nearest-sample-distance-under-a-tau-five-times-its-noise-floor.md),
[ADR-0022](0022-a-cq-face-key-is-arriss-centre-of-mass-and-faces-of-one-surface-that-share-an-edge-are-one-face.md)).
There is no tolerance, alignment or sampled route for this grade.

### Vertical cylinder proof

The native adapter resolves the body, oriented shells and faces, every
ordered trim use, referenced analytic curve and its endpoints. Free
entities and unused native topology or geometry leave the proof
undecided. A proved shell has two single-loop planar caps and outward
cylindrical walls. Each cap's chart circles map exactly to the shared
world circles by their centers, radii and both basis vectors. The arcs
follow the loop orientation and trace one complete ring in each cap.
The lower cap faces down and the upper cap faces up.

The proof accepts cardinal native frames and angular coordinates that
are exact multiples of the pinned binary64 quarter turn. These angles
identify sectors between successive cardinal rays. Each rectangular
wall chart spans the cap heights. Each generator must agree with the
world line at both trim endpoints. Each rim interval must agree with the
world arc by its support, starting azimuth, direction and length. Every
world sector must be covered once, including across the seam. The two
uses of a generator have opposing directions. A rim has one cap use and
one opposing wall use. The gap, overlap and inconsistent chart controls
exercise the proof in
[test_grader_evidence.py](../../tests/describe/test_grader_evidence.py).

Complete shells give the axis location, radius and cap heights in exact
world coordinates. Opposing chart axes, distinct seams and complementary
patches yield the same coordinates on the cylinder controls. Multiple
outward cylinder shells require exact strict separation of their height
intervals or their planar disks. For two proved bodies, the sorted
collections of cylinders therefore decide the grade. The controls compare
shifted axes, heights, adjacent representable radii and an extra separate
cylinder through the [comparison job](../../tests/describe/test_cylinder_grade.py).

### Plate proof deferred

The [single-bore reproducer](../../tests/fixtures/regression/arris-bore-cap-trim-center/)
reduces the discrepancy to one box and one through-cut. Both caps retain
the world trim center x = `0x1.0010624dd2f1cp+2` mm. Both shared rims
and the cylinder retain x = `0x1.0010624dd2f1bp+2` mm. The full check
passes after fresh readback with no unchecked rows. The
[evidence tests](../../tests/describe/test_grader_evidence.py) retain the
exact equality as a strict expected failure and verify the undecided
grade on the reproducer, same-plate, shifted-bore and split-bore pairs.

The two-bore plate family is deferred on arris 0.14.0. It needs an
exact world-space description of the oriented circular trim regions
with a guarantee that each cap trim and its incident wall use describe
the same curve, or exact chart data from which to prove that equality.
The arris capability idea is
[`exact-planar-bore-trim-images.md`](../../../arris/docs/ideas/exact-planar-bore-trim-images.md).
The diagnostic plate attempts remain in the table with undecided
grades and zero credit.

For later plate admission, prove all four exterior sides and the two
disjoint through bores with their exact extents, centers and radii.
Check reordered cuts and split walls for agreement, and swapped
plates, blind bores and a hidden cavity for differences when proved.
Exercise constructed dimensions and hole placements through `run` with
Hypothesis, for equivalent builds and single-coordinate changes.

## Admission

Rebuild from the description bytes alone and test for collisions between
known distinct targets. Require zero wrong and zero undecided grades on
each admitted family's constructed controls, including changed seams,
splits and differences. Require identical complete graded table digests
on x86-64 and aarch64. Defer a family whose proof is missing, retain a
minimal reproducer as an undecided test, and record the missing evidence
for arris. Keep its frozen diagnostic attempts in the table. The C4
baseline ceiling of 0.9 continues to apply to release.
