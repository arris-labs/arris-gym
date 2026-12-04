import cadquery as cq

result = cq.Solid.makeCone(1, 1e-07, 3, cq.Vector(0, 0, 0), cq.Vector(0, 1, 0))
