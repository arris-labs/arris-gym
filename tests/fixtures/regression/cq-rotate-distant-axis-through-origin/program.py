import cadquery as cq

s = 2**50
result = (
    cq.Workplane("XY", origin=(3, 5, 7))
    .box(2, 4, 6)
    .rotate((s, 3 * s, 7 * s), (2 * s, 6 * s, 14 * s), 180)
)
