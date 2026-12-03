import math

import arris.build as b

source = b.Solid.cylinder((0, 0, 0), (0, 0, 1), 2, 4)
result = source.moved(axis=(0, 0, 1), angle=math.pi / 4)
