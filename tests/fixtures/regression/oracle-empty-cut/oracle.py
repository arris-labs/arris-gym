import cadquery as cq

box = cq.Workplane("XY").box(1, 1, 1).val()
result = box.cut(box)
