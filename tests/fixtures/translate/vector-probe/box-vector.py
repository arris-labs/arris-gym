import cadquery as cq

source = cq.Workplane("YZ", origin=(1, 2, 3)).box(4, 6, 2)
result = source.translate(cq.Vector(7, -5, 3))
