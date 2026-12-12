# STEP hinge plate and tube tangency

Each gzip keeps the plate and one tube from the frozen hinge export,
including their original surface, placement and solid IDs. The removed
tubes' records and their references in the root representation are
deleted. `middle.step.gz` keeps B-Reps #324 and #841.
`end.step.gz` keeps #45 and #324. The geometry record binds the two
reductions by both STEP hashes.
[Original export and provenance](../../benchcad-compound-targets/controls/README.md)

The planar plate has its positive x face at 23.235 mm. The exterior
cylinder axis is at x = 28.465 mm and its radius is 5.23 mm. The plate
and outer cylinder are tangent along the tube's extent in the plate's
face. Arris 0.14.0 reports `OpUnsupportedError` on the middle pair and
point contact on the end pair. The desired interference for each
reduction is `touching` with `curve` contact.
[Geometry test](../../../test_benchcad_compound_geometry.py)

The reductions derive from BenchCAD code_gen
`hinge_000013_s20260506`, revision
`5919f578ab09ec283603a082fab07c7639ab56eb`, CC BY 4.0.
[BenchCAD source](https://huggingface.co/datasets/BenchCAD/BenchCAD/tree/5919f578ab09ec283603a082fab07c7639ab56eb/code_gen) ·
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
