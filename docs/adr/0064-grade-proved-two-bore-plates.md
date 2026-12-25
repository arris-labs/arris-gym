# ADR-0064: Grade proved two-bore plates

- Status: accepted
- Date: 2026-12-25
- Amends: [ADR-0061](0061-grade-proven-reconstruction-boundary-agreement.md)

## Decision

Admit proved axis-aligned rectangular plates with two vertical through
bores in grading version 4, subject to the native replay requirement
of ADR-0061. Keep the
[vertical solid cylinder proof](0063-grade-proved-cylinder-boundaries.md).
Use the private comparison job and fresh readback models, with Full and
zero unchecked items on each side. Body handles and native IDs identify
incidence within a model. Equality uses exact coordinates in world space
and identifies signed zeros.

## Plate proof

Use the complete bounded world images certified under
[arris ADR-0152](https://github.com/arris-labs/arris/blob/v0.15.0/docs/adr/0152-decode-cardinal-cylinder-trims.md)
and
[arris ADR-0153](https://github.com/arris-labs/arris/blob/v0.15.0/docs/adr/0153-certify-cardinal-plate-trims.md).
Reconcile them with the complete native inventory of one solid shell.
Check every ordered face, loop and coedge occurrence, the referenced
surface and curve kinds, both edge endpoints, and each use's reciprocal
opposite. Apply body, shell and face orientations to the native traversal.
Require two uses of every edge, with the bounded image reversed, including
both uses of a periodic seam. Reject free entities, extra shells, and
unused or unresolved records.

Require exactly two congruent rectangular caps at distinct heights.
The lower cap faces down and the upper cap faces up. The four vertical
planar faces point outward and their directed perimeters meet the cap
perimeters and each other along the same twelve box edges. Each cap has
exactly two inner loops, each winding opposite to the outer loop. On
each circle, a full turn or two consecutive half turns cover its rim once.
The same two circles bound both caps. The cap chart uses a forward binary64
origin subtraction that can map adjacent spatial centers to the same chart
coordinate. Use the certified spatial center in the proof.

For each circle, the center plus and minus radius on each horizontal axis
lies strictly between the appropriate box sides. The squared distance
between centers exceeds the square of the sum of radii. Compute these
tests on exact dyadics, including sums that binary64 would round to
contact. Positive radii and strict separation place two disjoint open
disks inside the rectangle. The two planar cap regions are the rectangle
with those openings.

Each remaining region must be an inward cylindrical wall on one of these
two bore supports. Decode its starting cardinal ray and signed half-turn
count into an angular interval. The directed loop must trace its two rims
and two generators with the corresponding orientation. Compute generator
XY coordinates as exact dyadic sums of the axis coordinates and radial
offsets. Compare the certified world endpoints to those exact sums.
The corresponding heights are certified world coordinates.

For each bore, partition at the cap heights and every wall bound. Within
each open height band, also partition at the cardinal rays. Count the
wall patches covering each open sector in each band and require
multiplicity one throughout the bore. The directed interfaces
complete the proof. A cap rim can meet only its bore's adjacent band.
An interior rim has oppositely directed uses on the adjoining bands.
Generator uses join adjoining sectors or the two sides of one seam.
These follow from the exact patch loops, strict separation of the two
supports, and reciprocal reversed image pairs. Counts and pairs account
for both the open patches and their boundaries across either subdivision
axis and across combined splits.

The six box bounds and the two sorted (X, Y, radius) triples uniquely
identify the proved oriented boundary. The outer planar faces determine
the box, and the complete disjoint circular rims on either cap determine
the unordered pair of bores. Those data fix the extent and material
side of every patch. Distinct tuples therefore prove a difference and
equal tuples prove a match. A proved plate's vertical planar open patch
also proves a difference from any proved collection of solid cylinders.
Their horizontal disks and vertical cylinders intersect that patch only
in sets of dimension at most one.

## Local differences

When only one body has a plate proof, an open horizontal patch of the
other checked body, strictly between the plate's two cap heights, can
prove a difference. The proved plate meets that horizontal plane only
in line segments and circles. The witness needs a reachable solid shell
face and exact evidence for its own nonzero trimmed region. Require
each of the patch's edges to have one opposite use on a separate face
in the same shell.

- The blind-bore floor at z = 0 has a sole positively wound circular loop.
  The finite positive radius, horizontal cardinal plane, coincident
  spatial and chart circles, shared seam vertex and exact range establish
  its disc. The native range `[0, binary64 tau]` is the pinned encoding of
  one complete turn. Use it as a token and check the seam location with
  exact dyadic arithmetic.
- The cavity floor at z = −0.5 has a sole four-use loop. Each bounded line
  has the same spatial and chart support and agrees exactly with its
  native vertices. Applying the stored ranges in exact dyadic arithmetic
  gives four distinct corners at two X and two Y values. The lines are
  nonzero and axis-aligned. Consecutive uses agree in order and at their
  shared vertices. The loop's positive signed area proves the rectangle.
  The face occurrence is reversed relative to its stored plane.

Decode finite native binary64 coefficients as dyadics before lifting
chart coordinates, computing endpoints, testing closure or computing
area. Take a witness height from its stored plane and compare it strictly
to the plate heights. Converting that height back to binary64 is exact
with signed zeros identified. A whole-body proof can run out while this
local patch still proves a difference. Keep the incomplete trim reason
and local entity on the side that reports them, including in its row and
counts. Without a complete comparison or a local witness, leave the grade
undecided.

## Independent proof review

The review of steps 1–5 checked the pinned decoder's guarantees,
inventory reconciliation and the uniqueness argument. It found no
blocking counterexample. The
[inventory controls](../../tests/describe/test_native.py) challenge the
loop roles, native locations, reverse pairs and endpoint identities.
The [shell controls](../../tests/describe/test_plate_exterior.py) cover
angular, axial and combined subdivisions, including reversed wall charts.
One-step changes at an internal rim exercise height-band gaps and
overlaps. Duplicating one complementary half in a single band leaves its
total wall area unchanged and exercises angular multiplicity.

The [comparison controls](../../tests/describe/test_plate_comparison.py)
distinguish adjacent world bore centers with the same rounded cap-chart
encoding in both argument orders. They match reordered cuts and
exercise single-coordinate changes in generated dyadic constructions.
The [local evidence controls](../../tests/describe/test_grader_evidence.py)
challenge both witnesses with one-step chart and vertex edits, collapsed
trims, missing occurrence or opposite use, and coincidence with either
comparison cap. Readback of both authored variants returns incomplete
whole-body evidence and proves its local patch independently.

The single-bore reproducer and mixed-axis cylinder regressions remain
outside the admitted proof. This decision requires both native
replays before recording plate admission in the frozen table.
