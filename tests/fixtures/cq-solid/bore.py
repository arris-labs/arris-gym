import cadquery as cq

stock = cq.Workplane("XY").box(4, 6, 4)
tool = cq.Solid.makeCylinder(1, 6, cq.Vector(0.5, 1, 3), cq.Vector(0, 0, -1))
result = stock.cut(tool)
