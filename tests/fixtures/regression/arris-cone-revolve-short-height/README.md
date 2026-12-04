# arris-cone-revolve-short-height

Found in the [cone and fuse probe](../../solid-fuse/README.md). Revolve a
profile of base radius 1, top radius 0 and height 1e-07 about +Y.
arris 0.13.0 refuses because one axial segment is shorter than the tolerance.

The locked CadQuery 2.3.0 oracle builds the same solid with `makeCone`.
`oracle.json` records the report for `oracle.py`. The expected values use
the frustum integral with radius linear in height. Volume is
πh(1 + r + r²)/3, area is π(1 + r² + (1 + r)√(h² + (1 − r)²)),
and the centroid lies h(1 + 2r + 3r²)/(4(1 + r + r²)) from the base.

At this height the oracle's reported volume is `1.0471975501240034e-7`
against the closed form `1.0471975511965977e-7`. The relative difference
is `1.0243e-9` and exceeds the ADR-0005 volume tolerance. The fixture's
expected volume stays at the closed form.
