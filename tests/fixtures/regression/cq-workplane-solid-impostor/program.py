import cadquery as cq


class Solid:
    @property
    def __class__(self):
        return cq.Solid


result = cq.Workplane(obj=Solid())
