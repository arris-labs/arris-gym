import cadquery as cq

small = cq.Solid.makeBox(1, 1, 1)
large = cq.Solid.makeBox(3, 2, 2, cq.Vector(4, 0, 0))
result = cq.Compound.makeCompound([small, large])
