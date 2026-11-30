# Bounds of an oblique through bore

A radius-1 cylinder follows the line through (0, −1, −3) in direction
(0, 1, 4). Its axis crosses the stock's top and bottom at a distance
of √17 along the line. The removed volume is π√17, and the removed
material's centroid is (0, −1/4, 0), the midpoint of the two openings.
The wall adds 2π√17 to the surface area and the two elliptical
openings subtract π√17/2 in total.

The bore clears the sides, so the result keeps the stock's bounds of
(−4, −4, −2) to (4, 4, 2). The conservative `Model.bounds` query
reaches about 0.485071 past each Z extreme on arris 0.12.0. The
same bounds appear when the Workplane cut uses an oblique standalone
cylinder. [ADR-0039](../../../../docs/adr/0039-cq-solid-cylinders-are-placed-in-world-coordinates.md)
