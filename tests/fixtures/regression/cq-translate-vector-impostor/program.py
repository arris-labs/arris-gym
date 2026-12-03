import cadquery as cq


class Vector:
    _xyz = (7, -5, 3)

    @property
    def __class__(self):
        return cq.Vector


result = cq.Workplane("XY").box(2, 4, 6).val().translate(Vector())
