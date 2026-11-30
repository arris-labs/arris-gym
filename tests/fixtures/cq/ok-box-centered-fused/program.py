import cadquery as cq

result = (
    cq.Workplane("XY")
    .box(4, 6, 4)
    .workplane(offset=1)
    .box(4, 6, 4, centered=(True, True, False))
)
