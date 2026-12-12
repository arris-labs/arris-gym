# BenchCAD compound tessellation with a missing face triangulation

The frozen `torsion_spring_015351_s20260505` and
`worm_screw_014874_s20260505` exports represent the two families that
fail before a complete mesh in the full capture. Use the existing
attributed exports and hashes from the cohort bundle.
[Capture evidence and provenance](../../benchcad-compound-targets/README.md#frozen-c2-cohort)

The pinned renderer should produce a four-view PNG, and the pinned
grader should give identical STEP inputs unit voxel IoU. The current
render exits when CadQuery attempts to read a face's missing
triangulation. The grader catches the tessellation exception and
returns 0.0. The strict live regressions exercise both ordinary helper
paths. The capture audit also records the transferred solids and the
separate observer failure on the same bytes.
