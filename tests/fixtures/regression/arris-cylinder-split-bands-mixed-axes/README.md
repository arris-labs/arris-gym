# Angularly and axially subdivided cylinder with opposite wall chart axes

This arris program is under the repository's [MIT licence](../../../../LICENSE-MIT).
It extrudes a radius 2 mm outline made of two semicircles up from z = 0 mm
to z = 1 mm and down from z = 3 mm to z = 1 mm. Both workplanes share the
same X direction. The union is a single solid with one shell of genus zero.
It has volume 12π mm³, area 20π mm², centroid (0, 0, 1.5) mm and bounds
of [−2, 2] mm in X and Y and [0, 3] mm in Z. Its boundary matches the
unpartitioned cylinder by construction.

On arris 0.15.0, Full passes after readback with no unchecked items. World
trim evidence is incomplete with reason `support` at Edge 5. The
[comparison tests](../../../describe/test_cylinder_grade.py) verify an
undecided grade and preserve that diagnostic on the affected side in both
argument orders. The desired match is a strict expected failure under
[ADR-0063](../../../../docs/adr/0063-grade-proved-cylinder-boundaries.md).
