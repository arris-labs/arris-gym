import cadquery as cq

source = cq.Workplane("XY").polyline([(0, -2), (2, -2), (2, 2), (0, 2)]).close().revolve(360, (0, -2), (0, 2))
result = source.translate((5, -3, 4)).edges(">X").chamfer(0.125)
