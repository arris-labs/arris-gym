import cadquery as cq


class InnerWires(list):
    def __bool__(self):
        return False


outer = cq.Wire.makePolygon(
    [cq.Vector(0, 0, 0), cq.Vector(2, 0, 0), cq.Vector(0, 0, 3), cq.Vector(0, 0, 0)]
)
result = cq.Solid.extrudeLinear(outer, InnerWires([outer]), cq.Vector(0, 2, 0))
