import cadquery as cq

cylinder = cq.Workplane("XY").circle(0.5).extrude(0.5)
result = cylinder.translate((0.5, 0.5, 0.5)).edges(">Z").chamfer(0.125)
