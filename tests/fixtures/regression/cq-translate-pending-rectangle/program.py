import cadquery as cq

result = cq.Workplane("XZ").rect(2, 4).translate([7, -5, 3]).extrude(3)
