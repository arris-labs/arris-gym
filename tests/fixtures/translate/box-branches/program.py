import cadquery as cq

source = cq.Workplane("YZ", origin=(1, 2, 3)).box(4, 6, 2)
moved = source.translate((7, -5, 3))
result = source.union(moved)
