import cadquery as cq

base = cq.Workplane("XY").box(2, 2, 1, centered=(True, False, False))
upright = cq.Workplane("YZ", origin=(-1, 0, 0)).polyline([(1, 1), (2, 0), (3, 2)]).close().extrude(2)
result = base.union(upright)
