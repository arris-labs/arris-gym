# Fuse an offset hexagonal prism to the top of a slab

The slab has dimensions 8 × 10 × 2 and is centred at the origin. A regular
hexagon of circumradius 2.125 is centred at (1, −3) in the top plane,
at Z = 1. Its extrusion to Z = 2 lies entirely over the slab.

The prism has volume `P = (3√3/2) × 2.125²`. The union has volume `160 + P`
and centroid `P/(160 + P) × (1, −3, 1.5)`. The prism's top replaces the
covered patch on the slab's top, so the union area is the slab's 232 plus
the prism's perimeter times its height, 12.75. Five other slab faces, the
top face with the hexagonal opening, six prism walls and the prism top
make 13 plane faces on a single solid of genus zero. The pinned CadQuery
2.3.0 / OCP 7.9.3.0 oracle agrees, as recorded in `oracle.json`.

On arris 0.12.0 both the subset and a native `arris.build.Solid.fuse`
return `OpUnsupportedError` with
`no closed form for +f1 (plane surface) against +e13 (line curve)`.
`test_regression.py` requires the desired solid under a strict expected
failure. The polygon property also checks the native fuse for its
original 40 × 40 slab when the subset returns a kernel refusal.
