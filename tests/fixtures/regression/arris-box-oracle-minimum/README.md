# Thin native box at the oracle boundary

The origin-anchored box has dimensions `nextafter(1e-7, inf)`, 3 and 4.
The locked oracle gives one six-face solid. Its report covers the public
`Solid.makeBox` call in [oracle.py](oracle.py). For the first dimension *h*,
the closed-form volume is 12*h*, area is 24 + 14*h* and centroid is
(*h*/2, 1.5, 2). On arris 0.13.0 the native min/max construction in [program.py](program.py)
returns a body whose checker reports zero signed area on four faces.
[Oracle report](oracle.json) · [Boundary probe](../../cq-wire/)

On arris 0.15.0 the native and CadQuery entry points pass Full validation for this box. The expected topology is one shell and genus zero.
