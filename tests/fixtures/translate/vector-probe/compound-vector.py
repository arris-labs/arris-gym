import cadquery as cq

left = cq.Workplane("XY").box(2, 2, 2)
right = cq.Workplane("XY", origin=(4, 0, 0)).box(2, 2, 2)
result = left.union(right).translate(cq.Vector(4, -1, 6))
