import cadquery as cq

source = cq.Workplane("XY").circle(0.5).extrude(0.5)
result = source.translate((0.5, 0.5, 0.5)).edges(">X").chamfer(0.125)
