# STEP compound volume differs after combining separated plates

The frozen `hollow_tube_013566_s20260505` export holds two separated
135.26 × 31.21 × 13.525 mm plates. Each of the four long edges in
each plate has a 0.52 mm chamfer. The closed form for their combined
volume is `2 × 135.26 × (31.21 × 13.525 − 2 × 0.52²)`, or
`114044.320214` mm³.

On arris 0.14.0, the integrated volume sum before combination is
`114044.32024271811` mm³. The checked combined body gives
`114044.32016395734` mm³. Skipping the interference query and reversing
the operands give the same result. Serialization preserves it exactly.
One of the imported plates combined with a native unit box also shows
the discrepancy. As a diagnostic on a copy, replacing the eight
`−67.6300002` X coordinates with `−67.63` restores volume additivity
and the closed form. The regression uses the original STEP bytes.

On arris 0.15.0 the sum and combined volume agree exactly, within
7.28e−11 mm³ of the closed form. The target passes checked readback.

Regenerate the observations with the compound geometry command. The
test asserts the desired closed form for the original combined body.
The frozen input and captured evidence derive from BenchCAD code_gen
revision `5919f578ab09ec283603a082fab07c7639ab56eb`, CC BY 4.0.
[Frozen export](../../benchcad-compound-targets/exports/hollow_tube_013566_s20260505.step.gz) ·
[Geometry test](../../../test_benchcad_compound_geometry.py) ·
[Reproduction](../../../../tools/benchcad/README.md#compound-step-controls) ·
[BenchCAD source](https://huggingface.co/datasets/BenchCAD/BenchCAD/tree/5919f578ab09ec283603a082fab07c7639ab56eb/code_gen)
