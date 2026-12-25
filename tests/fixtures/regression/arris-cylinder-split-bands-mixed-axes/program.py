from arris import Loop, Segment
from arris.build import Sketch, Workplane

outline = Loop.path((2, 0), [Segment.arc((-2, 0), (0, 2)), Segment.arc((2, 0), (0, -2))])
lower = Sketch(Workplane.of((0, 0, 0), (0, 0, 1), (0, 1, 0)), outline).extrude(1)
upper = Sketch(Workplane.of((0, 0, 3), (0, 0, -1), (0, 1, 0)), outline).extrude(2)
result = lower.fuse(upper)
