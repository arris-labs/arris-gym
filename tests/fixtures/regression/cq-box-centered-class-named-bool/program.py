import cadquery as cq


class bool:
    pass


result = cq.Workplane("XY").box(2, 3, 4, centered=bool())
