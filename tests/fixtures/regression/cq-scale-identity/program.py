import cadquery as cq

source = cq.Workplane("XY", origin=(5, -3, 2)).box(2, 4, 6).val()
result = source.scale(1)
assert result is not source
assert (source.BoundingBox().xmin, result.BoundingBox().xmin) == (4, 4)
