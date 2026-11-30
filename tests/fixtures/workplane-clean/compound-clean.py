import cadquery as cq

cube = cq.Workplane("XY").box(1, 1, 1)
result = cube.union(cube.translate((2, 0, 0))).clean()
