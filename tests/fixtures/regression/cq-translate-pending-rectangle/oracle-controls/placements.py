import cadquery as cq

source = cq.Workplane("XZ").rect(2, 4)
moved = source.translate([7, -5, 3])
assert source.val().Center().toTuple() == (0, 0, 0)
assert moved.val().Center().toTuple() == (7, -5, 3)
assert moved.plane.origin.toTuple() == (0, 0, 0)
assert moved.parent is source
(pending,) = moved.ctx.pendingWires
assert pending.isSame(source.val())
assert pending.Center().toTuple() == (0, 0, 0)
result = moved.extrude(3)
