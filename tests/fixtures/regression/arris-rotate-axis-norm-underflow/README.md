# arris-rotate-axis-norm-underflow

A quarter turn about +Z maps `(x, y, z)` to `(-y, x, z)` for any
positive axis magnitude. The box preserves volume 48 and area 88 and
has centre `(-5, 3, 7)` and bounds `(-7, 2, 4)` to `(-3, 4, 10)`.

The native turn produces those measures with a unit direction on arris
0.13.0. With `(0, 0, 1e-162)`, it fails on x86-64.
The kernel refuses the nonzero direction with
`degenerate result: rotation axis must be positive, not 0`.

The Gym adapter regression exercises the rescaled direction.
[CadQuery regression](../cq-rotate-underflowing-squared-axis/) ·
[Consumer report](../../../../../arris/docs/ideas/rigid-motion-axis-norm-overflow.md)

On arris 0.14.0 the regression passes with the same axis direction and
the expected quarter-turn measures.
[Pin report](../../../../docs/reports/arris-0.14.0.md)
