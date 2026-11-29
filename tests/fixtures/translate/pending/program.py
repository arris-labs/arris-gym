import cadquery as cq

source = cq.Workplane("XY").box(4, 4, 4).center(0.75, 0).circle(0.5).center(1.5, 0).box(1, 1, 1)
result = source.translate((0.5, 0, 0.5)).cutThruAll()
