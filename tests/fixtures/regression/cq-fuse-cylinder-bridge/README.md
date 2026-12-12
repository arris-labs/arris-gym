# cq-fuse-cylinder-bridge

The second fuse in frozen Matched Luna prediction
`lobed_knob_008476_s20260505` joins a compound of two tangent cylinders with
a third cylinder that overlaps both. This program retains the three
cylinders and both fuses. arris 0.13.0 refuses the second fuse with
`OpInternalError`, “kernel bug: one curve entered twice on a face was not
found”. The locked CadQuery 2.3.0 oracle builds one solid and records its
measures in `oracle.json`.
[Frozen prediction](../../benchcad-vision2code/matched/gpt-6-luna/predictions.jsonl)

The two positive-area lens overlaps each have area
`r² × (π/2 − 1)`, where `r = 0.25`. There is no triple overlap of positive
area. The union has volume `0.74 × r² × (2π + 2)`. Its bounds come from the
extrema of the three cylinders.

On arris 0.14.0 the two fuses build one solid with the closed-form volume
and bounds. Each lens hides a quarter-circle on both of its disks, leaving
an exposed perimeter of `4πr`. The exterior area is twice the union section
area plus the height times that perimeter.

The raised disk contributes `πr³` to the first moment about `y = 0`.
Each overlap lens is symmetric about the midpoint of its two disk centres,
at `y = r/2`. Subtracting the two lens moments gives
`r³ × (π/2 + 1)`. Dividing by the union section area gives the centroid
coordinate `Y = r × (π/2 + 1) / (2π + 2)`. Symmetry gives `X = 0` and
`Z = 0.37`.
[Pin report](../../../../docs/reports/arris-0.14.0.md)
