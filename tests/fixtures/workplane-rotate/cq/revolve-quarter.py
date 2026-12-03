import cadquery as cq

source = (
    cq.Workplane("XY")
    .polyline([(0, -2), (2, -2), (2, 2), (0, 2)])
    .close()
    .revolve(360, (0, -2, 0), (0, 2, 0))
)
turned = source.rotate((1, 0, 0), (1, 0, 1), 90)
result = turned.edges("<Y").chamfer(0.25)
