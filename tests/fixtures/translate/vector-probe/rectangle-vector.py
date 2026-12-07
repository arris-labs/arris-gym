import cadquery as cq

source = cq.Workplane("XZ").rect(2, 4)
result = source.translate(cq.Vector(7, -5, 3)).extrude(3)
