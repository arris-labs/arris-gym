import cadquery as cq

source = cq.Workplane("XY", origin=(3, 5, 7)).box(2, 4, 6)
result = source.rotate((0, 0, 0), (0, 0, float("inf")), 90)
