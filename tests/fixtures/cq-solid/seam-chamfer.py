import cadquery as cq

stock = cq.Workplane("XY").moveTo(1, 1).cylinder(4, 3)
tool = cq.Solid.makeCylinder(1, 6, cq.Vector(0.5, 1, 3), cq.Vector(0, 0, -1))
result = stock.cut(tool).edges("<X").chamfer(0.1)
