import cadquery as cq

source = cq.Workplane("XY").rect(4, 6).extrude(2, taper=-30)
result = source.translate((5, -3, 4)).edges(">Z").chamfer(0.125)
