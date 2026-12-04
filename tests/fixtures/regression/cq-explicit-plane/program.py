import cadquery as cq

plane = cq.Plane(origin=(2, 3, 5), xDir=(0, 2, 0), normal=(3, 0, 4))
result = cq.Workplane(plane).center(2, -1).rect(4, 6).extrude(5)
