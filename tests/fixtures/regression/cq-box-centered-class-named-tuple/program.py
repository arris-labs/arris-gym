import cadquery as cq


class tuple:
    pass


result = cq.Workplane("XY").box(2, 3, 4, centered=tuple())
