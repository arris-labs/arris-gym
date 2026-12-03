import cadquery as cq

outer = cq.Workplane("XY").cylinder(3, 2)
inner = cq.Workplane("XY").cylinder(5, 1)
result = outer.cut(inner).val().scale(0.5)
