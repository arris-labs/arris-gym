import cadquery as cq

source = (
    cq.Workplane("XY")
    .polyline([(0, -2), (2, -2), (2, 2), (0, 2)])
    .close()
    .revolve(360, (0, -2, 0), (0, 2, 0))
)
turned = source.rotate((0, 0, 0), (0, 1, 0), 45)
result = turned.edges("<X").chamfer(0.25)
