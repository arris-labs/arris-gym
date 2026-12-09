import cadquery as cq

result = (
    cq.Workplane("XZ")
    .cylinder(4, 8)
    .faces(">Y").workplane()
    .circle(4)
    .cutThruAll()
    .edges(">Y")
    .fillet(1)
    .edges("<Y")
    .fillet(1)
    .cut(
        cq.Workplane("XZ")
            .transformed(offset=cq.Vector(0.0, 0.0, 2), rotate=cq.Vector(90.0, 0.0, 0.0))
            .cylinder(20, 1.1)
    )
)

# Export
show_object(result)