import cadquery as cq

scale = 1.0 / 232.0
lobe_radius = 68.0 * scale
body_height = 111.0 * scale
boss_radius = 37.0 * scale
boss_height = 49.0 * scale
bore_radius = 18.0 * scale

centers = [(55.0, -1.0), (-25.0, 45.0), (-29.0, -50.0)]

body = None
for x, y in centers:
    lobe = (
        cq.Workplane("XY")
        .center(x * scale, y * scale)
        .circle(lobe_radius)
        .extrude(body_height)
    )
    body = lobe if body is None else body.union(lobe)

boss = cq.Workplane("XY").circle(boss_radius).extrude(-boss_height)
bore = (
    cq.Workplane("XY", origin=(0, 0, -boss_height))
    .circle(bore_radius)
    .extrude(body_height + boss_height)
)
part = body.union(boss).cut(bore).clean()

box = part.val().BoundingBox()
result = part.translate((
    0.5 - (box.xmin + box.xmax) / 2,
    0.5 - (box.ymin + box.ymax) / 2,
    0.5 - (box.zmin + box.zmax) / 2,
))