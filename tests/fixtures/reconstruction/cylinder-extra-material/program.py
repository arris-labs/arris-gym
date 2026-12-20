from arris.build import Solid

cylinder = Solid.cylinder((0, 0, 0), (0, 0, 1), 2, 3)
extra = Solid.cylinder((8, 0, 0), (0, 0, 1), 1, 3)
result = cylinder.fuse(extra)
