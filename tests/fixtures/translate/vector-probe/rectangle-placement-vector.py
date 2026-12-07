import cadquery as cq

source = cq.Workplane("XZ").rect(2, 4)
moved = source.translate(cq.Vector(7, -5, 3))
assert moved.val().Center().toTuple() == (7.0, -5.0, 3.0)
assert source.val().Center().toTuple() == (0.0, 0.0, 0.0)
assert moved.ctx.pendingWires[0].Center().toTuple() == (0.0, 0.0, 0.0)
result = moved.extrude(3)
