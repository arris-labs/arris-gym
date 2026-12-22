import cadquery as cq

result = (
    cq.Workplane("YZ")
    .box(40, 30, 10)
    .faces(">X")
    .workplane()
    .pushPoints([(0, 7.9)])
    .hole(5)
    .faces(">X")
    .workplane()
    .rect(20, 11)
    .cutThruAll()
    .faces(">X")
    .chamfer(0.7)
)
