# arris-rotated-cylinder-cap-bounds

A radius-2, height-4 cylinder about world Z is invariant under a turn
about Z. The bounds are ±2 in X and Y and 0 to 4 in Z. Integrating a
disc over the height gives volume 16π. The wall and two caps give area
24π, and the centroid is halfway up the axis at (0, 0, 2).

On arris 0.13.0 the rotated cylinder passes the checker and has those
measures except for X and Y bounds near ±2√2. The same overestimate
comes from the planar caps of a cylinder drawn by a CadQuery revolve
and then rotated about its axis. It appears before any edge selection
or chamfer. The constructed control and locked oracle report are in
[Workplane.rotate controls](../../workplane-rotate/).
