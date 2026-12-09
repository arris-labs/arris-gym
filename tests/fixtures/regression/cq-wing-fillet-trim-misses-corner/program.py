import cadquery as cq

result = (
    cq.Workplane("XY")
    .circle(7.0)
    .workplane(offset=8.0)
    .circle(5.418)
    .loft(combine=True)
    .union(
        cq.Workplane("XZ")
            .moveTo(0.0, 0.0)
            .lineTo(7.0, 0.0)
            .lineTo(17.5, 10.5)
            .threePointArc((16.052, 14.373), (12.25, 16.0))
            .lineTo(5.5, 8.0)
            .lineTo(0.0, 8.0)
            .close()
            .extrude(0.853, both=True)
    )
    .cut(
        cq.Workplane("XY")
            .transformed(offset=cq.Vector(0, 0, -1), rotate=cq.Vector(0, 0, 0))
            .circle(3.2)
            .extrude(18.0)
    )
    .edges("|Y")
    .fillet(0.793)
)

# Export
show_object(result)