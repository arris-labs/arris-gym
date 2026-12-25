from arris.build import Solid

plate = Solid.box((-10, -10, -1), (10, 10, 1))
left = Solid.cylinder((-4.001, 0, -2), (0, 0, 1), 1, 4)
right = Solid.cylinder((4.001, 0, -2), (0, 0, 1), 1, 4)
cavity = Solid.box((-1, -1, -0.5), (1, 1, 0.5))
result = plate.cut(left, right).cut(cavity)
