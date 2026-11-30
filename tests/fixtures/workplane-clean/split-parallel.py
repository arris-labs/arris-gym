import cadquery as cq

tool = cq.Workplane("XY").box(6, 12, 20).translate((0, -5, 0))
base = cq.Workplane("YZ").cylinder(4, 5).cut(tool)
result = base.clean().edges("|X").chamfer(0.25)
