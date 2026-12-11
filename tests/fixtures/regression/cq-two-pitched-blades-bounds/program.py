import cadquery as cq

result = (
    cq.Workplane("XY")
    .cylinder(15.26, 21.06)
    .faces(">Z").workplane()
    .circle(18.954)
    .workplane(offset=9.16)
    .circle(1.5)
    .loft(combine=True)
    .union(
        cq.Workplane("XY")
            .transformed(offset=cq.Vector(0, 0, 5.675), rotate=cq.Vector(0, 0, 0.0))
            .transformed(offset=cq.Vector(6.318, 0, 0), rotate=cq.Vector(39.6, 0, 0))
            .polyline([[0.0, -10.0], [0.0, 10.0], [40.954, 7.15], [56.88, 0.0], [40.954, -7.15]])
            .close()
            .extrude(3.91)
    )
    .union(
        cq.Workplane("XY")
            .transformed(offset=cq.Vector(0, 0, 5.675), rotate=cq.Vector(0, 0, 240.0))
            .transformed(offset=cq.Vector(6.318, 0, 0), rotate=cq.Vector(39.6, 0, 0))
            .polyline([[0.0, -10.0], [0.0, 10.0], [40.954, 7.15], [56.88, 0.0], [40.954, -7.15]])
            .close()
            .extrude(3.91)
    )
)

# Export
show_object(result)
