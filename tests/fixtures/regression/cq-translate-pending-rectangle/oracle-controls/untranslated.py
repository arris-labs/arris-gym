import cadquery as cq

source = cq.Workplane("XZ").rect(2, 4)
result = source.extrude(3)
