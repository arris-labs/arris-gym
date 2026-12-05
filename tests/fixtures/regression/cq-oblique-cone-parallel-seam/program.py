import cadquery as cq

cone = cq.Solid.makeCone(2, 1, 1, cq.Vector(5, -2, 1), cq.Vector(1, 1, 0))
try:
    result = cq.Workplane(obj=cone).edges("|Y").chamfer(0.1)
except ValueError:
    result = cone
