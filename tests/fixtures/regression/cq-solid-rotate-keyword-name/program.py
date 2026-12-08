import cadquery as cq


class Keyword(str):
    def __format__(self, spec):
        raise ValueError("keyword format override")


source = cq.Workplane("XY").box(1, 1, 1).val()
result = source.rotate((0, 0, 0), (0, 0, 1), **{Keyword("angleDegrees"): 90})
