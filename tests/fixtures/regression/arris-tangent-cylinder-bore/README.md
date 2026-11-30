# Cylinder bore tangent to the box wall

The radius-1 cylinder from (1, 1, 3) runs 6 units along −Z through
a centered 4 × 6 × 4 box. It meets the wall at x = 2 along one line.
The solid has volume 96 − 4π, area 128 + 6π and centroid
(−4π/V, −4π/V, 0) by subtracting the through bore. The contact opens
the bore to the outside, giving one shell of genus zero. The box
retains its bounds.

The exact arris program returns `OpDegenerateError` on 0.12.0.
The matching [oracle program](../../cq-solid/tangent.py) gives one
valid solid. Its report is in
[the controls](../../cq-solid/oracle.jsonl).
[ADR-0039](../../../../docs/adr/0039-cq-solid-cylinders-are-placed-in-world-coordinates.md).
