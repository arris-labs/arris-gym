# STEP sphere bounded by one vertex loop

`oracle.py` reproduces the sphere construction of the ball-knob
control on its own. `part.step.gz` holds the pinned BenchCAD exporter
output, whose single spherical face has one `VERTEX_LOOP` and radius
11.27 mm. The STEP and its data section are identified by their hashes
in the geometry record. The source of this reduced construction is
arris-gym under MIT OR Apache-2.0.
[Export and oracle pins](../../benchcad-compound-targets/controls/README.md)

Arris 0.14.0 reports `Unsupported` for face bound #18. The desired
result is a sphere with volume 4πr³/3, area 4πr² and centroid at the
origin. The test measures it inside the geometry worker.
[Geometry test](../../../test_benchcad_compound_geometry.py)
