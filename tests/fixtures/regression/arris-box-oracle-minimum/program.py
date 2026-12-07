from math import inf, nextafter

from arris.build import Solid

result = Solid.box((0, 0, 0), (nextafter(1e-7, inf), 3, 4))
