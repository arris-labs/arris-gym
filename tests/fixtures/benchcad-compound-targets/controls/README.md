# BenchCAD compound STEP controls

The six programs exercise the pinned BenchCAD exporter, canonical views
and normalized voxel IoU from ADR-0032. Each gzip file holds that export's
original STEP bytes. The render and grade jobs received those bytes.
`evidence.json` binds each program, STEP file, STEP data section and PNG
with SHA-256 and records the upstream and oracle pins. The C2 oracle STEP
data-section hashes identify separate exports.
[ADR-0032](../../../../docs/adr/0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md)

The worker observes the actual world-coordinate triangles supplied at
normalization in each upstream helper. It matches their coordinate
triples, with multiplicity, against the independently tessellated solids
of the same STEP import. Each mesh record counts imported roots,
triangles from each piece and any triangles left unmatched. It reports
solid bounds and volume and the world bounds of the mesh. Coordinates
and volumes are stored to six decimal places after matching.

The box controls use a unit cube at the origin and a 3 × 2 × 2 box
starting at (4, 0, 0). The occurrence control exports the large box in
its local coordinates and places it at (4, −2, 3) in STEP, leaving the
unit cube fixed. The world bounds of the combined mesh change from
[(0, 0, 0), (7, 2, 2)] to [(0, −2, 0), (7, 1, 5)].

| Target | Candidate | Pinned voxel IoU |
|---|---|---:|
| Both boxes | Both boxes | 1.0000 |
| Both boxes | Unit cube only | 0.0404 |
| Both boxes | Large box only | 0.0924 |
| Both boxes | Boxes with translated occurrence | 0.1017 |
| Ball knob | Same export | 1.0000 |
| Hinge | Same export | 0.0000 |

Voxel IoU centers and scales each mesh independently. The omission
grades therefore measure overlap after normalization. The world bounds
measure placement before normalization.

The ball knob's two pieces and the hinge's four pieces are present in
both helpers' meshes. The hinge reaches both grading meshes and then
hits a `MemoryError` during Trimesh voxelization under the ADR-0032
address-space limit. The uninstrumented upstream score also returns
0.0000. The reduced hinge and lobed cap have strict regressions.
[Hinge regression](../../regression/benchcad-voxelization-compound-hinge/README.md) ·
[Lobed-cap regression](../../regression/benchcad-voxelization-lobed-cap/README.md)

`ball_knob_000027_s20260506` and `hinge_000013_s20260506` reproduce the
unmodified programs from the BenchCAD authors' `code_gen` corpus, revision
`5919f578ab09ec283603a082fab07c7639ab56eb`. The two programs, their exports,
renders and derived evidence carry the corpus's CC BY 4.0 licence.
[BenchCAD source](https://huggingface.co/datasets/BenchCAD/BenchCAD/tree/5919f578ab09ec283603a082fab07c7639ab56eb/code_gen) ·
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) ·
[C2 oracle reports](../../c2/benchcad/README.md#the-table)

The capture used the locked oracle environment on x86-64 with Mesa
software EGL. The [reproduction commands](../../../../tools/benchcad/README.md#compound-step-controls)
exercise the pinned checkout and repeat triangulation and scoring on
the frozen STEP bytes.
