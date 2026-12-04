import math

import cadquery as cq

source = cq.Workplane("XZ").rect(2, 4)
moved = source.translate((0, -float("inf"), 0))
points = [vertex.toTuple() for vertex in moved.val().Vertices()]
assert len(points) == 4, points
assert all(not math.isfinite(y) for _, y, _ in points), points
result = moved.extrude(3)
