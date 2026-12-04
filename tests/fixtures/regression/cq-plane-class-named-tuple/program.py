import cadquery as cq


point = (0, 0, 1)


class tuple:
    __class__ = type(point)

    def __len__(self):
        return len(point)

    def __iter__(self):
        return iter(point)


plane = cq.Plane(origin=(0, 0, 0), xDir=(1, 0, 0), normal=tuple())
result = cq.Workplane(plane).rect(2, 3).extrude(4)
