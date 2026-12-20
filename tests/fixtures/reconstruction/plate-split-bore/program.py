from arris import Loop, Segment
from arris.build import Sketch, Solid, Workplane

outline = Loop.path((1, 0), [Segment.arc((-1, 0), (0, 1)), Segment.arc((1, 0), (0, -1))])
left = Sketch(Workplane.of((-4.001, 0, -2), (0, 0, 1), (1, 0, 0)), outline).extrude(4)
plate = Solid.box((-10, -10, -1), (10, 10, 1))
right = Solid.cylinder((4.001, 0, -2), (0, 0, 1), 1, 4)
result = plate.cut(left, right)
