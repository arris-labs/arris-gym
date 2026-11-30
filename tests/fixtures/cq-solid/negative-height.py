import cadquery as cq

result = cq.Solid.makeCylinder(1, -6, cq.Vector(1, 1, 3))
result.Volume()
