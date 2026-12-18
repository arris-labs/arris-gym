import cadquery as cq

plane = cq.Workplane("ZX", origin=(0, -36, 0))
r = (
    plane.sketch()
    .segment((-68, -92), (10, -92))
    .arc((65, -75), (30, -27))
    .segment((56, -27))
    .segment((-68, -22))
    .close()
    .assemble()
    .push([(-29, -57)])
    .circle(17, mode="s")
    .finalize()
    .extrude(-2)
)
