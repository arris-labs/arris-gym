import arris.build as b

stock = b.Solid.box((-4, -4, -2), (4, 4, 2))
tool = b.Solid.cylinder((0, -1, -3), (0, 1, 4), 1, 8)
result = stock.cut(tool)
