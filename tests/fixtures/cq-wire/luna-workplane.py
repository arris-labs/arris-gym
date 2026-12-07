import cadquery as cq

# Two broad, thin panels meet along a central ridge.  Their outer edges
# flare apart toward the bottom.
height = 1.0
thickness = 0.018
half_width = 0.88
flare = 0.32
z_top = 0.48
z_bottom = -0.48

left_panel = [
    (-0.015, 0, z_top),
    (-half_width, 0, z_top),
    (-(half_width - flare), 0, z_bottom),
    (-0.015, 0, z_bottom),
]
right_panel = [
    (0.015, 0, z_top),
    (half_width, 0, z_top),
    (half_width - flare, 0, z_bottom),
    (0.015, 0, z_bottom),
]


def make_panel(points, direction):
    profile = [(x, z) for x, _, z in points]
    return cq.Workplane("XZ").polyline(profile).close().extrude(-direction[1]).val()


# Panels are angled about the vertical axis, giving the open V-shaped form.
left = (
    cq.Workplane(obj=make_panel(left_panel, (0, thickness, 0)))
    .rotate((0, 0, 0), (0, 0, 1), -42)
    .val()
)
right = (
    cq.Workplane(obj=make_panel(right_panel, (0, thickness, 0)))
    .rotate((0, 0, 0), (0, 0, 1), 42)
    .val()
)

result = left.fuse(right)
