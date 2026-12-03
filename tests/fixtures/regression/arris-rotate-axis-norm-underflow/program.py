import math

import arris.build as b

source = b.Solid.box((2, 3, 4), (4, 7, 10))
result = source.moved(axis=(0, 0, 1e-162), angle=math.pi / 2)
