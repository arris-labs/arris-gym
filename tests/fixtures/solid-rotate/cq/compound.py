import cadquery as cq

first = cq.Workplane("XY", origin=(3, 5, 7)).box(2, 4, 6).val()
second = cq.Workplane("XY", origin=(11, 5, 7)).box(2, 4, 6).val()
source = first.fuse(second)
result = source.rotate((0, 0, 0), (0, 0, 1), 90)
