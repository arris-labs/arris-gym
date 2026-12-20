from arris import Loop, Segment
from arris.build import Sketch, Workplane

outline = Loop.path((2, 0), [Segment.arc((-2, 0), (0, 2)), Segment.arc((2, 0), (0, -2))])
result = Sketch(Workplane.XY(), outline).extrude(3)
