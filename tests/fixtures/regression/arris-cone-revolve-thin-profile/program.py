import math

import arris
import arris.build as b

profile = arris.Loop.polygon([(0, 0), (1, 0), (0, 2e-07)])
result = b.Sketch(b.Workplane.XY(), profile).revolve("y", math.tau)
