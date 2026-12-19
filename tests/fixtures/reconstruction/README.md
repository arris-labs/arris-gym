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

- [cylinder](cylinder/program.py) starts at the origin and runs 3 mm along
  +Z with radius 2 mm. The two planar caps each meet the curved face.
- [syntax](syntax/program.py) is the original one-token input `if`. Its
  `syntax` outcome occupies the fourth row of the frozen outcome table.

[description-v1.json](description-v1.json) is a hand-authored schema fixture
under the same MIT licence. It pairs a cylinder and a NURBS record to
exercise optional surface fields, signed zero, a local adjacency pair and
whole-body measures. Its measures are synthetic and it represents no
checked target.

The [fixture test](../../describe/test_rebuild.py) rebuilds the two plates
and the cylinder using only the description bytes. Box planes supply the
plate extents. Cylindrical surfaces supply bore centers and radii or the
solid cylinder's axis and radius. The two cap positions supply height.
The test checks the authored dimensions and adjacencies against the
rebuilt surfaces. Plane positions and hole offsets are compared exactly.
Volume and area are checked against the analytic values.

[digests.json](digests.json) pins the results of
`uv run --locked pytest -q tests/describe` after the analytic assertions
pass. The description digest uses three compact UTF-8 documents in
plate-4001, plate-4002, cylinder order. The outcome digest uses four compact
JSON rows in the same order followed by syntax. The rows contain the
fixture source and licence, program digest, dialect, status, message,
dependency versions, whole-body measures and rebuilt adjacency. Syntax
has null measures and adjacency. Each document and row ends in one LF
for the digest.
