# ADR-0063: Grade proved cylinder boundaries

- Status: accepted
- Date: 2026-12-25
- Amends: [ADR-0061](0061-grade-proven-reconstruction-boundary-agreement.md)
- Supersedes: [ADR-0062](0062-defer-cylinder-grading-with-rounded-angular-trims.md) for proved vertical cylinders on arris 0.15.0

## Decision

Use grading version 3 to compare proved collections of vertical solid
cylinders under the existing comparison worker limits. After successful
readback into separate fresh models, require Full with no unchecked items.
Use the complete bounded world images returned by
[`Model.world_trim_images`](../ARRIS_API.md#trimevidence) under
[arris ADR-0152](../../../arris/docs/adr/0152-decode-cardinal-cylinder-trims.md).
Native body JSON supplies incidence and inventory. Cardinal rays and
signed integer half turns come from the certified world trim evidence.
The raw radian and rounded pcurve counterexamples in ADR-0062 still apply
to the written chart values.

The adapter reconciles each solid shell, face, edge, vertex and directed
use with the native records. It checks loop order and role, the oriented
endpoints, and reciprocal opposite positions. Each edge has two uses
with reversed bounded images, including both copies of a periodic seam.
Unresolved references, unrecognised records, unused records and free
entities stop the proof. Handles identify local incidence.

Each shell requires two complete disk rims at distinct heights on a common
axis and radius. The lower cap faces down and the upper cap faces up. Every wall
has the same axis and radius and faces outward. Its four ordered uses describe
the same patch as its angular interval and height interval. The signed sweep
distinguishes complementary arcs with the same endpoints. The exact dyadic
sum of the axis coordinate and radial offset locates each generator.

Partition at all wall and cap heights. Each of the four open angular sectors
must have multiplicity one throughout each open band. Reversed paired images
close the rims at the band boundaries and caps, and the generators within
a band. The two disks and tiled walls then describe the complete oriented
boundary of a solid cylinder.

Require pairwise strict separation of these connected boundaries in each
body. Either their closed height intervals are disjoint or the exact
squared XY distance exceeds the square of the sum of their radii.
The sorted nonempty collections of axis locations, radii and cap heights
therefore decide boundary agreement. Compare exact binary64 coordinates
with signed zeros equal. Equality gives a match and inequality gives a
proven difference. Incomplete proof on either side leaves the grade
undecided.

The comparison frame and rows retain a native reason and local entity for
incomplete evidence, and preserve native trim query or native JSON write
refusals by side. Readback and worker failures retain their separate
outcomes. The two-bore plate family remains deferred pending its own proof.
Family admission requires two matching native replays under ADR-0061.

## Independent proof review

- **Topology.** Reachability and loop closure alone accepted a lower rim
  ending at the upper vertex and two endpoint swaps that preserved native
  loop closure. The adapter now requires each native endpoint to map to
  the corresponding oriented model vertex. The
  [inventory regressions](../../tests/describe/test_native.py) exercise
  all three cases.
- **Angular and axial subdivisions.** The
  [shell tests](../../tests/describe/test_cylinder_boundary.py) exercise
  a gap, overlap and wrong incident arc in a single height band. The
  [comparison tests](../../tests/describe/test_cylinder_grade.py) match
  four negative-sweep half walls across two bands against the full-turn
  cylinder in both argument orders. The lower rim of a negative-sweep
  wall starts at the end of the declared interval and travels
  counterclockwise. The pinned evidence leaves the shared axial rim
  between opposite chart axes uncertified under the circle-axis
  requirement of arris ADR-0152.
- **Exact coordinates.** A one-step change to the stored seam column passes
  Full and leaves evidence uncertified. Inexact radial endpoints and
  axial spans also pass Full and remain undecided. The proof checks
  generator locations and component separation with exact dyadic
  arithmetic. A separation control retains a gap that binary64 addition
  would round away. Dyadic cylinder constructions and single-coordinate
  changes exercise comparison in both argument orders.

The [fixture replay](../../tests/fixtures/reconstruction/README.md)
checks three distinct target descriptions, description-only rebuilds and
five ordered attempts. The cylinder rebuild earns one match. The three
plate comparisons remain undecided and the syntax failure has no grade.
