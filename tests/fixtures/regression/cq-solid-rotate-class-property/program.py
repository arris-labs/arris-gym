import cadquery as cq


class Endpoint:
    @property
    def __class__(self):
        raise ValueError("class property was read")


result = cq.Workplane("XY").box(1, 1, 1).val().rotate(Endpoint(), (0, 0, 1), 90)
