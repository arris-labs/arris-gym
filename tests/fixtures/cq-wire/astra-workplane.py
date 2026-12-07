import cadquery as cq

w = 0.77
profile = [
    (0, 0),
    (0.80, 0),
    (0.80, 0.175),
    (0.75, 0.175),
    (0.75, 0.05),
    (0.04, 0.05),
    (-0.245334, 1),
    (-0.295334, 1),
]
part = cq.Workplane("XZ").polyline(profile).close().extrude(-w).val()
slot = (
    cq.Workplane("XY", origin=(-0.55, (w - 0.16) / 2, 0.025))
    .box(0.65, 0.16, 0.20, centered=(False, False, False))
    .val()
)
part = part.cut(slot)
pocket = (
    cq.Workplane("XY", origin=(0.17, (w - 0.42) / 2, -0.10))
    .box(0.43, 0.42, 0.12, centered=(False, False, False))
    .val()
)
part = part.cut(pocket)
small = (
    cq.Workplane("XY", origin=(0.02, (w - 0.16) / 2, -0.10))
    .box(0.075, 0.16, 0.12, centered=(False, False, False))
    .val()
)
result = part.cut(small).clean()
