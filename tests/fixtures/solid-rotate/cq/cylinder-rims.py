import cadquery as cq

source = cq.Solid.makeCylinder(2, 4, cq.Vector(0, 0, 0)).clean()
turned = source.rotate((0, 0, 1), (0, 1, 1), 90)
result = cq.Workplane(obj=turned).edges(">Z").chamfer(0.25)
