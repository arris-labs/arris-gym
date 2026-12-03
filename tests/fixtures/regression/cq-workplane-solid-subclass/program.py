import cadquery as cq


class Shape(cq.Solid):
    pass


body = Shape.makeCylinder(1, 6, cq.Vector(1, 1, 3))
result = cq.Workplane(obj=body)
