import cadquery as cq

stock = cq.Workplane("XY").box(8, 8, 4)
source = cq.Solid.makeCylinder(0.5, 3, cq.Vector(0, 0, -1.5))
tool = source.scale(2)
assert source.BoundingBox().xlen == 1
assert tool.BoundingBox().xlen == 2
result = stock.cut(tool)
