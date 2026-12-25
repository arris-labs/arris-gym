from arris.build import Solid

lower = Solid.cylinder((0, 0, 0), (0, 0, 1), 2, 1)
upper = Solid.cylinder((0, 0, 3), (0, 0, -1), 2, 2)
result = lower.fuse(upper)
