import cadquery as cq

left = cq.Workplane("XY").box(1, 1, 1, centered=(False, False, False))
right = cq.Workplane("XY").box(1, 1, 1, centered=(False, False, False)).translate((3, 0, 0))
result = left.union(right).val()
bounds = result.BoundingBox()
actual = (
    bounds.xmin, bounds.ymin, bounds.zmin,
    bounds.xmax, bounds.ymax, bounds.zmax,
    bounds.xlen, bounds.ylen, bounds.zlen,
    bounds.center.x, bounds.center.y, bounds.center.z,
)
expected = (0, 0, 0, 4, 1, 1, 4, 1, 1, 2, 0.5, 0.5)
# ADR-0005's absolute bounds tolerance.
BOUNDS_ABS = 1e-6
assert all(abs(a - b) <= BOUNDS_ABS for a, b in zip(actual, expected, strict=True))
