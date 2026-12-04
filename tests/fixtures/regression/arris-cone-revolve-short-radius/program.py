import math

import arris
import arris.build as b

profile = arris.Loop.polygon([(0, 0), (1, 0), (1e-07, 3), (0, 3)])
result = b.Sketch(b.Workplane.XY(), profile).revolve("y", math.tau)
