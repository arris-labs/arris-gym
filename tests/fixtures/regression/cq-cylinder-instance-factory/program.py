import cadquery as cq

tool = cq.Solid.makeCylinder(1, 2, cq.Vector(0, 0, 0))
result = tool.makeCylinder(1, 2, cq.Vector(0, 0, 0))
