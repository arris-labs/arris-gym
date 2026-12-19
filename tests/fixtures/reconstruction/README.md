# Reconstruction fixtures

These programs are original arris-gym constructions under the repository's
[MIT licence](../../../LICENSE-MIT). Source and expected geometry come from
the constructions below.

- [plate-4001](plate-4001/program.py) and [plate-4002](plate-4002/program.py)
  cut two radius 1 mm cylinders along +Z from a centred 20 × 20 × 2 mm
  plate. Their axes pass through (±4.001, 0) mm and (±4.002, 0) mm
  respectively. The six planes and two cylinders yield 12 box-edge
  adjacencies and four between the holes and caps. Each bore adds one
  to the genus. The cylindrical seams add no pair.
- [tied-caps](tied-caps/program.py) extrudes two separate rectangles
  on the same workplane. The lower caps have identical surface records,
  as do the upper caps. The incidence of each cap is with the four sides
  in its own component.

[description-v1.json](description-v1.json) is a hand-authored schema fixture
under the same MIT licence. It pairs a cylinder and a NURBS record to
exercise optional surface fields, signed zero, a local adjacency pair and
whole-body measures. Its measures are synthetic and it represents no
checked target.
