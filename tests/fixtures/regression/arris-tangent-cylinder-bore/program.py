import arris.build as b

stock = b.Solid.box((-2, -3, -2), (2, 3, 2))
tool = b.Solid.cylinder((1, 1, 3), (0, 0, -1), 1, 6)
result = stock.cut(tool)
