import cadquery as cq


class num:
    def __float__(self):
        return 0.0


plane = cq.Plane(origin=(num(), 0, 0), xDir=(1, 0, 0), normal=(0, 0, 1))
result = cq.Workplane(plane).rect(2, 3).extrude(4)
