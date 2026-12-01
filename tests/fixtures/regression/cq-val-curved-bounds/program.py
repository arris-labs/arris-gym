import cadquery as cq

stock = cq.Workplane("XY", origin=(1, -2, 1)).circle(5).extrude(2)
tool = cq.Workplane("XY", origin=(5, -2, 0)).circle(3).extrude(4)
part = stock.cut(tool)
result = part.val()
bounds = result.BoundingBox()
actual = (
    bounds.xmin, bounds.ymin, bounds.zmin,
    bounds.xmax, bounds.ymax, bounds.zmax,
    bounds.xlen, bounds.ylen, bounds.zlen,
    bounds.center.x, bounds.center.y, bounds.center.z,
)
expected = (-4, -7, 1, 5, 3, 3, 9, 10, 2, 0.5, -2, 2)
# ADR-0005's absolute bounds tolerance.
BOUNDS_ABS = 1e-6
assert all(abs(a - b) <= BOUNDS_ABS for a, b in zip(actual, expected, strict=True))
