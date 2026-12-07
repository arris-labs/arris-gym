from cadquery import Solid, Vector

result = Solid.makeBox(2, 3, 4, Vector(-3, 5, 7))
bounds = result.BoundingBox()
assert (bounds.xmin, bounds.ymin, bounds.zmin) == (-3, 5, 7)
assert (bounds.xmax, bounds.ymax, bounds.zmax) == (-1, 8, 11)
