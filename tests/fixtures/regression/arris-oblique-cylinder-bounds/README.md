# Bounds of an oblique cylinder

The radius-1 cylinder from (1, 1, 3) runs 6 units along (2, −3, 6)/7.
Its centroid lies 3 units along that direction. Its bounds extend
from the extrema of the two ends of the axis by a projected disc
radius of (√45, √40, √13)/7. The caps and wall give three faces,
one shell and genus zero.

`Measures.bounds` reads `Model.bounds`, whose conservative box
overestimates the Y and Z extents. `Model.tight_bounds` and the
[oracle report](../../cq-solid/oracle.jsonl) for the corresponding
[CadQuery program](../../cq-solid/oblique.py) agree with the analytic
bounds. [ADR-0039](../../../../docs/adr/0039-cq-solid-cylinders-are-placed-in-world-coordinates.md).
