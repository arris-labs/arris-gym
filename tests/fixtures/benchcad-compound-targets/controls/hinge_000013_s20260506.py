import cadquery as cq

result = (
    cq.Workplane("XZ")
    .box(46.47, 81.33, 2.9)
    .faces(">Y").workplane()
    .pushPoints([[-11.617, -13.555], [-11.617, 13.555]])
    .hole(3.14)
    .union(
        cq.Workplane("XZ")
            .transformed(offset=cq.Vector(28.465, -26.143, 0.0), rotate=cq.Vector(-90.0, 0.0, 0.0))
            .cylinder(23.24, 5.23)
    )
    .union(
        cq.Workplane("XZ")
            .transformed(offset=cq.Vector(28.465, -0.001, 0.0), rotate=cq.Vector(-90.0, 0.0, 0.0))
            .cylinder(23.24, 5.23)
    )
    .union(
        cq.Workplane("XZ")
            .transformed(offset=cq.Vector(28.465, 26.141, 0.0), rotate=cq.Vector(-90.0, 0.0, 0.0))
            .cylinder(23.24, 5.23)
    )
    .cut(
        cq.Workplane("XZ")
            .transformed(offset=cq.Vector(28.465, -26.143, 0.0), rotate=cq.Vector(-90.0, 0.0, 0.0))
            .cylinder(25.24, 2.615)
    )
    .cut(
        cq.Workplane("XZ")
            .transformed(offset=cq.Vector(28.465, -0.001, 0.0), rotate=cq.Vector(-90.0, 0.0, 0.0))
            .cylinder(25.24, 2.615)
    )
    .cut(
        cq.Workplane("XZ")
            .transformed(offset=cq.Vector(28.465, 26.141, 0.0), rotate=cq.Vector(-90.0, 0.0, 0.0))
            .cylinder(25.24, 2.615)
    )
)

# Export
show_object(result)