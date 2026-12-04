import math

import cadquery as cq

source = cq.Workplane("XZ", origin=(0, 1e308, 0)).rect(2, 4)
moved = source.translate((0, 1e308, 0))
original = [vertex.toTuple() for vertex in source.val().Vertices()]
points = [vertex.toTuple() for vertex in moved.val().Vertices()]
assert len(original) == len(points) == 4
assert all(math.isfinite(y) for _, y, _ in original), original
assert all(math.isinf(y) for _, y, _ in points), points
result = cq.Workplane("XZ").rect(2, 4).extrude(3)
