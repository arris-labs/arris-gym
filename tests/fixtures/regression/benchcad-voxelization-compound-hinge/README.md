# BenchCAD voxelization of a compound hinge

Reduced from `hinge_000013_s20260506` by removing one of the hinge leaf's
two bores. The reduction keeps the leaf and its three separate barrels.
The pinned BenchCAD scorer should give the export a normalized voxel
IoU of 1 against itself.
[Control and source attribution](../../benchcad-compound-targets/controls/README.md)

The control's mesh trace reaches both complete four-piece meshes before
a `MemoryError` during Trimesh voxelization. The reduced program also
reaches a `MemoryError` there and the scorer returns 0 in the ADR-0032
isolation. Removing both leaf bores gives 1.
[ADR-0032](../../../../docs/adr/0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md#isolation-and-pins)
