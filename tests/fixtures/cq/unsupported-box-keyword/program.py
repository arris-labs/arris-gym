import cadquery as cq

result = cq.Workplane("XY").box(1, 2, 3, combine=False)
show_object(result)
