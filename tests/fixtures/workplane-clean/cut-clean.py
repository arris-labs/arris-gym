import cadquery as cq

result = cq.Workplane("XY").box(4, 4, 4).cut(cq.Workplane("XY").box(1, 1, 6)).clean()
