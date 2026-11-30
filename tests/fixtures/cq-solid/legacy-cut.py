import cadquery as cq

stock = cq.Workplane("XY").box(4, 6, 4)
tool = cq.Workplane("XY", origin=(0.5, 1, 0)).cylinder(6, 1)
result = stock.cut(tool)
