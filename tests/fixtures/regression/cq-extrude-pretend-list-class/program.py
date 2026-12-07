import cadquery as cq


class PretendList:
    __class__ = list

    def __bool__(self):
        return False


outer = cq.Wire.makePolygon(
    [cq.Vector(0, 0, 0), cq.Vector(2, 0, 0), cq.Vector(0, 0, 3), cq.Vector(0, 0, 0)]
)
result = cq.Solid.extrudeLinear(outer, PretendList(), cq.Vector(0, 2, 0))
