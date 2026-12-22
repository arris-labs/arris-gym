import cadquery as cq

result = (
    cq.Workplane("XY")
    .polyline(
        [(6.59, 0), (15.19, 0), (15.19, 2), (14.38, 2), (8.5, 4), (12, 6), (15.19, 8), (6.59, 8)]
    )
    .close()
    .revolve(360, (0, 0, 0), (0, 1, 0))
    .faces(">Y")
    .workplane()
    .polarArray(14.825, 0, 360, 4)
    .circle(1.015)
    .cutBlind(-2)
    .faces("<Y")
    .workplane()
    .polarArray(14.825, 0, 360, 4)
    .circle(1.015)
    .cutBlind(-2)
)
