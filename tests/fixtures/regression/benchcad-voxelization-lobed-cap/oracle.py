import cadquery as cq

plane = cq.Workplane("XY")
body = plane.circle(0.34).extrude(0.56)
first = plane.center(0.28, 0).circle(0.20).extrude(0.56)
second = plane.center(0.14000000000000004, 0.2424871130596428).circle(0.20).extrude(0.56)
result = body.union(first).union(second)
