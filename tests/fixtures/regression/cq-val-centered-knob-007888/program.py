import cadquery as cq
import math

body_height = 0.448
boss_height = 0.184
boss_radius = 0.162
bore_radius = 0.078
lobe_count = 7
lobe_offset = 0.232
lobe_radius = 0.270
phase = math.radians(0.5)

body = None
for i in range(lobe_count):
    angle = phase + 2 * math.pi * i / lobe_count
    x = lobe_offset * math.cos(angle)
    y = lobe_offset * math.sin(angle)
    lobe = (
        cq.Workplane("XY")
        .center(x, y)
        .circle(lobe_radius)
        .extrude(body_height)
    )
    body = lobe if body is None else body.union(lobe)

boss = cq.Workplane("XY").circle(boss_radius).extrude(-boss_height)
bore = (
    cq.Workplane("XY", origin=(0, 0, -boss_height - 0.01))
    .circle(bore_radius)
    .extrude(body_height + boss_height + 0.02)
)

part = body.union(boss).cut(bore).clean()
bbox = part.val().BoundingBox()
result = part.translate((
    0.5 - (bbox.xmin + bbox.xmax) / 2,
    0.5 - (bbox.ymin + bbox.ymax) / 2,
    0.5 - (bbox.zmin + bbox.zmax) / 2,
))