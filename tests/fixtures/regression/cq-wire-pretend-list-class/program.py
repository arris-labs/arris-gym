import cadquery as cq


class PretendList:
    __class__ = list

    def __iter__(self):
        return iter([cq.Vector(0, 0, 0)])


result = cq.Wire.makePolygon(PretendList())
