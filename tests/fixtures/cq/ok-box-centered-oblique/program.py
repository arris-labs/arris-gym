import cadquery as cq

result = (
    cq.Workplane("XY")
    .transformed(offset=cq.Vector(1, 2, 3), rotate=cq.Vector(30, 45, 60))
    .center(2, -1)
    .box(4, 6, 8, centered=(False, True, True))
)
