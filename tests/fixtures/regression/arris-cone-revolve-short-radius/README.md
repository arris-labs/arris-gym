# arris-cone-revolve-short-radius

Found in the [cone and fuse probe](../../solid-fuse/README.md). Revolve a
profile of base radius 1, top radius 1e-07 and height 3 about +Y.
arris 0.13.0 refuses because one radial segment is shorter than the tolerance.

The locked CadQuery 2.3.0 oracle builds the same solid with `makeCone`.
`oracle.json` records the report for `oracle.py`. The expected values use
the frustum integral with radius linear in height. Volume is
πh(1 + r + r²)/3, area is π(1 + r² + (1 + r)√(h² + (1 − r)²)),
and the centroid lies h(1 + 2r + 3r²)/(4(1 + r + r²)) from the base.
