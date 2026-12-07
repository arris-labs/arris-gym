# The second point is a straight-through corner on the rectangle's bottom edge.
from cadquery import Vector, Wire

vertices = [Vector(x, 5, z) for x, z in [(0, 0), (1, 0), (3, 0), (3, 4), (0, 4), (0, 0)]]
result = Wire.makePolygon(vertices)
