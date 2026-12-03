# cq-rotate-distant-offset-axis

The line goes through `p = (1, 0, 0)`. Its offset is real even though
it is small relative to the endpoint coordinates.
The direction `d = (1, 3, 7)` has squared length 59. A half turn sends
`p + q` to `p + 2 * dot(d, q) * d / 59 - q`. Applied to the centre
`(3, 5, 7)`, this gives `(73, 101, 511) / 59`. Applied to the eight
corners, it gives bounds `(-38, -113, 296) / 59` to `(184, 315, 726) / 59`.
Volume 48 and area 88 are preserved.
