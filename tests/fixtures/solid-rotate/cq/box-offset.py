import cadquery as cq

source = cq.Workplane("XY", origin=(3, 5, 7)).box(2, 4, 6).val()
result = source.rotate((1, 2, 0), (1, 2, 1), -90)
