import math

import cadquery as cq

base = cq.Vector(0.5, 1, 3)
q = 1 / math.sqrt(5)
directions_and_sides = (
    ((0, 0, 1), (1, 0, 0)),
    ((0, 0, -1), (-1, 0, 0)),
    ((1, 0, 0), (0, 0, 1)),
    ((-1, 0, 0), (0, 0, -1)),
    ((0, 1, 0), (0, 0, 1)),
    ((0, -1, 0), (0, 0, -1)),
    ((2, -3, 6), (0, 2 * q, q)),
)
for direction, side in directions_and_sides:
    solid = cq.Solid.makeCylinder(1, 6, base, cq.Vector(*direction))
    (seam,) = [edge for edge in solid.Edges() if edge.geomType() == "LINE"]
    actual = (seam.Center() - solid.Center()).toTuple()
    assert math.dist(actual, side) < 1e-9, (direction, actual)

stock = cq.Workplane("XY").box(4, 6, 4)
tool = cq.Solid.makeCylinder(1, 6, base, cq.Vector(0, 0, -1))
result = stock.cut(tool)
(seam,) = result.faces("%CYLINDER").edges("<X").vals()
assert seam.geomType() == "LINE"
assert math.dist(seam.Center().toTuple(), (-0.5, 1, 0)) < 1e-9
