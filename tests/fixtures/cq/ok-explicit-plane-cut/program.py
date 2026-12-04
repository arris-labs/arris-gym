import cadquery as cq

plane = cq.Plane(origin=(2, 3, 5), xDir=(0, 2, 0), normal=(3, 0, 4))
stock = cq.Workplane(plane).center(2, -1).rect(4, 6).extrude(5, both=True)
tool = cq.Workplane(plane).center(2, -1).rect(2, 2).extrude(6, both=True)
result = stock.cut(tool)
