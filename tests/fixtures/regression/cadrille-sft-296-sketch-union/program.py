import cadquery as cq

plane = cq.Workplane("XY", origin=(0, 0, -4))
curved_prism = (
    plane.sketch()
    .arc((6, 68), (31, 58), (22, 34))
    .segment((59, 57))
    .segment((62, 80))
    .segment((6, 68))
    .assemble()
    .finalize()
    .extrude(44)
)
cylinder = plane.moveTo(-48, -4).circle(1).extrude(68)
r = curved_prism.union(cylinder)
