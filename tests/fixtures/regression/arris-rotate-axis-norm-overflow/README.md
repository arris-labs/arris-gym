# arris-rotate-axis-norm-overflow

A quarter turn about world +Z maps (x, y, z) to (−y, x, z). The
rotation direction's magnitude has no effect on that motion. The
2 × 4 × 6 box preserves volume 48 and area 88. Its centre moves
from (3, 5, 7) to (−5, 3, 7), with the corresponding change in bounds.

With arris 0.13.0 the same native call with direction (0, 0, 1)
rotates correctly. With direction (0, 0, 1e300) the original box
passes the checker and its placement does not change. The
[rotation controls](../../workplane-rotate/) show how the adapter
scales an overflowing finite direction before binding it.

On arris 0.14.0 the regression passes with the same axis direction and
the expected quarter-turn measures.
[Pin report](../../../../docs/reports/arris-0.14.0.md)
