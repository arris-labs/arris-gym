import cadquery as cq

tool = cq.Workplane("XY").box(6, 12, 20).translate((0, -5, 0))
source = cq.Workplane("YZ").cylinder(4, 5).cut(tool).val().clean()
turned = source.rotate((0, 0, 0), (0, 0, 1), 90)
result = cq.Workplane(obj=turned).edges("|Y").chamfer(0.25)
