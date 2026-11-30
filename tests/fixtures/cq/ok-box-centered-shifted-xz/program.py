import cadquery as cq

result = (
    cq.Workplane("XZ", origin=(10, 20, 30))
    .moveTo(1, 2)
    .box(4, 6, 8, centered=(True, False, False))
)
