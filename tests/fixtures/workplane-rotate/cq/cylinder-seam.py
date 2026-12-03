import cadquery as cq

source = cq.Workplane("XY").circle(2).extrude(4)
turned = source.rotate((0, 0, 1), (0, 1, 1), 90)
result = turned.edges("<Z").chamfer(0.25)
