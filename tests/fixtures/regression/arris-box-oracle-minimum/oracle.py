from math import inf, nextafter

import cadquery as cq

result = cq.Solid.makeBox(nextafter(1e-7, inf), 3, 4, cq.Vector(0, 0, 0))
