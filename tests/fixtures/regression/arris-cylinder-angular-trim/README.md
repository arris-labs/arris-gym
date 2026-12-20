# Exact seam trim images at the join of two semicircles

This arris program is under the repository's [MIT licence](../../../../LICENSE-MIT).
It extrudes two semicircles of radius 2 mm by 3 mm to make one solid with
volume 12π mm³, area 20π mm² and centroid (0, 0, 1.5) mm. Its bounds are
[−2, 2] mm in X and Y and [0, 3] mm in Z, and its one shell has genus zero.
Expect `ok` and exact boundary agreement with the unpartitioned cylinder.

On arris 0.14.0 the two outward walls pass Full on fresh readback with no
unchecked rows. Their charts meet the shared negative-X generator at
binary64 π and −π. The stored edge has Y = 0 mm while evaluating the raw
chart angles gives opposite nonzero Y. Full checking supplies no proof of
exact trim image equality. The [grade tests](../../../describe/test_cylinder_grade.py)
check undecided and keep the desired match as a strict expected failure.
See [ADR-0062](../../../../docs/adr/0062-defer-cylinder-grading-with-rounded-angular-trims.md).
