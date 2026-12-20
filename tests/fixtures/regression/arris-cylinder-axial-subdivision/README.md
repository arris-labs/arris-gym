# Exact cylinder wall across a shared interior rim

This arris program is under the repository's [MIT licence](../../../../LICENSE-MIT).
It fuses coaxial radius 2 mm cylinders over z in [0, 1] and [1, 3] mm.
Expect `ok`, one solid with one shell of genus zero, volume 12π mm³,
area 20π mm², centroid (0, 0, 1.5) mm and bounds of [−2, 2] mm in X
and Y and [0, 3] mm in Z. The union has the boundary of the unpartitioned
3 mm cylinder by construction.

On arris 0.14.0 Full passes on fresh readback with no unchecked rows.
One shell keeps two outward wall patches. Their charts span [0, τ]
with local heights [0, 1] and [0, 2] mm respectively, and their shared
3D circle at z = 1 mm has opposing uses. The
[grade tests](../../../describe/test_cylinder_grade.py) check undecided
and keep the desired match as a strict expected failure.
See [ADR-0062](../../../../docs/adr/0062-defer-cylinder-grading-with-rounded-angular-trims.md).
