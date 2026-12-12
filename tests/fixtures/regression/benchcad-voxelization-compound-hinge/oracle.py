import cadquery as cq


def barrel(z, height, radius):
    return (
        cq.Workplane("XZ")
        .transformed(offset=cq.Vector(28.465, z, 0), rotate=cq.Vector(-90, 0, 0))
        .cylinder(height, radius)
    )


result = (
    cq.Workplane("XZ")
    .box(46.47, 81.33, 2.9)
    .faces(">Y")
    .workplane()
    .pushPoints([[-11.617, -13.555]])
    .hole(3.14)
)
for offset in (-26.143, -0.001, 26.141):
    result = result.union(barrel(offset, 23.24, 5.23))
for offset in (-26.143, -0.001, 26.141):
    result = result.cut(barrel(offset, 25.24, 2.615))
