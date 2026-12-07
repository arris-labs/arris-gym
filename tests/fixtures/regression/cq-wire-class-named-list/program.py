import cadquery as cq


class list:
    def __iter__(self):
        return iter([cq.Vector(0, 0, 0)])


result = cq.Wire.makePolygon(list())
