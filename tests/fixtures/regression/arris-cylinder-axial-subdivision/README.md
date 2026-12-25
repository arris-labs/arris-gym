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
3D circle at z = 1 mm has opposing uses. On arris 0.15.0 the certified
world trim evidence gives reversed images on that rim. The
[grade tests](../../../describe/test_cylinder_grade.py) prove both wall
bands cover every sector and join at the exact shared height. Comparison
to the unpartitioned cylinder matches in both argument orders under
[ADR-0063](../../../../docs/adr/0063-grade-proved-cylinder-boundaries.md).
