from cadquery import Solid, Vector, Wire

outline = [(0, 0), (3, 0), (3, 1), (1, 1), (1, 4), (0, 4)]
vertices = [Vector(x, 5, z) for x, z in reversed(outline)]
wire = Wire.makePolygon(vertices + vertices[:1])
result = Solid.extrudeLinear(wire, [], Vector(0, -2, 0))
