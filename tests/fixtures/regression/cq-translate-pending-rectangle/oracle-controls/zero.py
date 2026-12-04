import cadquery as cq

source = cq.Workplane("XZ").rect(2, 4)
moved = source.translate((0, 0, 0))
assert moved.val().Center().toTuple() == source.val().Center().toTuple()
result = moved.extrude(3)
