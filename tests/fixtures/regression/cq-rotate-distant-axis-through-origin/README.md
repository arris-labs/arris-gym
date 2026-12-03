# cq-rotate-distant-axis-through-origin

The line goes through `p = (0, 0, 0)`.
The direction `d = (1, 3, 7)` has squared length 59. A half turn sends
`p + q` to `p + 2 * dot(d, q) * d / 59 - q`. Applied to the centre
`(3, 5, 7)`, this gives `(-43, 107, 525) / 59`. Applied to the eight
corners, it gives bounds `(-154, -107, 310) / 59` to `(68, 321, 740) / 59`.
Volume 48 and area 88 are preserved.
