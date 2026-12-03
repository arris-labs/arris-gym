import cadquery as cq

result = cq.Workplane("XY", origin=(3, 5, 7)).box(2, 4, 6).rotate((0, 0, 0), (0, 0, 1e-160), 90)
