import cadquery as cq

source = cq.Workplane("XY", origin=(5, -3, 2)).box(2, 4, 6).val()
result = cq.Workplane(obj=source.scale(2)).translate((-10, 6, -4))
