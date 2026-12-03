import cadquery as cq

source = cq.Workplane("XY", origin=(5, -3, 2)).box(2, 4, 6).val()
scaled = source.scale(2)
assert scaled is not source
assert (source.BoundingBox().xmin, source.BoundingBox().xmax) == (4, 6)
assert (scaled.BoundingBox().xmin, scaled.BoundingBox().xmax) == (8, 12)
result = source
show_object(scaled)
