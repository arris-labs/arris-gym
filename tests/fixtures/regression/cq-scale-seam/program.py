import cadquery as cq

stock = cq.Workplane("XY").moveTo(0.5, 1).cylinder(4, 3)
source = cq.Solid.makeCylinder(0.5, 3, cq.Vector(0.25, 0.5, 1.5), cq.Vector(0, 0, -1))
result = stock.cut(source.scale(2)).edges("<X").chamfer(0.1)
