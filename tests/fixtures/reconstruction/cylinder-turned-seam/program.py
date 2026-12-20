from arris.build import Workplane

result = Workplane.of((0, 0, 0), (0, 0, 1), (0, 1, 0)).circle(2).extrude(3)
