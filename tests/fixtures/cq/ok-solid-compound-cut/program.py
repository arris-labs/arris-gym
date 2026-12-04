import cadquery as cq

base = cq.Workplane("XY").box(2, 2, 2).val()
other = base.translate((6, 0, 0))
compound = base.fuse(other)
tool = cq.Solid.makeCylinder(0.5, 4, cq.Vector(0, 0, -2))
result = compound.cut(tool, tool.translate((6, 0, 0)))
