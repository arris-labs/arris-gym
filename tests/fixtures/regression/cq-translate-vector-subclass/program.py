import cadquery as cq


class Displacement(cq.Vector):
    pass


stock = cq.Workplane("XY").moveTo(0.75, 0.5).cylinder(4, 3)
source = cq.Solid.makeCylinder(0.5, 3, cq.Vector(0.25, 0.5, 1.5), cq.Vector(0, 0, -1))
tool = source.scale(2).translate(Displacement(0.25, -0.5, 0))
result = stock.cut(tool).edges("<X").chamfer(0.1)
