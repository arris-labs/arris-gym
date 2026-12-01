import cadquery as cq
result = cq.Workplane("XY").box(8, 10, 2).workplane(offset=1).moveTo(1, -3).polygon(6, 4.25).extrude(1)
