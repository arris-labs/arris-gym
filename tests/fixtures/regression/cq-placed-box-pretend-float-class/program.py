import cadquery as cq


class PretendFloat:
    __class__ = float


result = cq.Solid.makeBox(2, 3, PretendFloat(), cq.Vector(0, 0, 0))
