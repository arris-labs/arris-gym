import cadquery as cq

axis = cq.Vector(0, 0, 1)
a = cq.Solid.makeCylinder(0.25, 0.74, cq.Vector(0.25, 0, 0), axis)
b = cq.Solid.makeCylinder(0.25, 0.74, cq.Vector(-0.25, 0, 0), axis)
c = cq.Solid.makeCylinder(0.25, 0.74, cq.Vector(0, 0.25, 0), axis)
result = a.fuse(b).fuse(c)
