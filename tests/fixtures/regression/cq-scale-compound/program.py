import cadquery as cq

left = cq.Workplane("XY").box(1, 1, 1)
right = left.translate((3, 0, 0))
result = left.union(right).val().scale(2)
