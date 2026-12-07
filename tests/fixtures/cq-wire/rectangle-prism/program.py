from cadquery import Solid, Vector, Wire

vertices = [Vector(x, 5, z) for x, z in [(0, 0), (3, 0), (3, 4), (0, 4), (0, 0)]]
wire = Wire.makePolygon(vertices)
vertices.clear()
upward = Solid.extrudeLinear(wire, [], Vector(0, 2, 0)).BoundingBox()
assert (upward.ymin, upward.ymax) == (5, 7)
result = Solid.extrudeLinear(wire, [], Vector(0, -2, 0))
