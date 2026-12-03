# Internal edge on a box cap

The oracle program constructs a centered box with dimensions 4 × 6 × 8.
A wire strictly inside the upper cap carries an edge with Open CASCADE
`TopAbs_INTERNAL` orientation. This edge is an imprint on the cap. The
boundary integral follows the cap's closed trim, so the box has volume
`4 × 6 × 8 = 192`, area `2 × (4 × 6 + 4 × 8 + 6 × 8) = 208`, centroid
`(0, 0, 0)` and bounds `(-2, -3, -4)` to `(2, 3, 4)`.

The previous probe interpreted the imprint as a forward trim edge and
integrated volume 180 and area 199. CAD-Recode validation stem `614` at
`17d554bbc50a23de6cf6a742a3e0ed867f000153` exposed the same error on a
planar cap. The synthetic box uses no corpus program text.
