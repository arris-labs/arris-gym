import cadquery as cq


class VertexList(list):
    reads = 0

    def __iter__(self):
        self.reads += 1
        if self.reads == 1:
            return super().__iter__()
        return iter([None])


points = [(0, 5, 0), (3, 5, 0), (3, 5, 4), (0, 5, 4), (0, 5, 0)]
vertices = VertexList(cq.Vector(*point) for point in points)
wire = cq.Wire.makePolygon(vertices)
assert vertices.reads == 0
result = cq.Solid.extrudeLinear(wire, [], cq.Vector(0, -2, 0))
