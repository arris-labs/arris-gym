import cadquery as cq

result = cq.Workplane("XY").circle(0.5).extrude(0.5).translate((0.5, 0.5, 0.5))
