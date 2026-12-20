import math

from arris.build import Solid

result = Solid.cylinder((0, 0, 0), (0, 0, 1), math.nextafter(2.0, math.inf), 3)
