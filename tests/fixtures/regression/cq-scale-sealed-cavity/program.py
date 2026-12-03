import cadquery as cq

outer = cq.Workplane("XY").box(4, 4, 4)
inner = cq.Workplane("XY").box(2, 2, 2)
result = outer.cut(inner).val().scale(2)
