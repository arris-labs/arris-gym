import cadquery as cq

part = cq.Workplane("XY").box(2, 4, 6).translate((5, -3, 2))
result = part.val()
bounds = result.BoundingBox()
actual = (
    bounds.xmin, bounds.ymin, bounds.zmin,
    bounds.xmax, bounds.ymax, bounds.zmax,
    bounds.xlen, bounds.ylen, bounds.zlen,
    bounds.center.x, bounds.center.y, bounds.center.z,
)
expected = (4, -5, -1, 6, -1, 5, 2, 4, 6, 5, -3, 2)
# ADR-0005's absolute bounds tolerance.
BOUNDS_ABS = 1e-6
assert all(abs(a - b) <= BOUNDS_ABS for a, b in zip(actual, expected, strict=True))
