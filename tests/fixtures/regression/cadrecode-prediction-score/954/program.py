# SPDX-License-Identifier: CC-BY-NC-4.0
import cadquery as cq

w0 = cq.Workplane("ZX")
r = (
    w0.sketch()
    .arc((3, -4), (-22, -8), (23, 4))
    .arc((-5, 11), (3, -4))
    .assemble()
    .finalize()
    .extrude(-57)
    .union(w0.sketch().circle(23).circle(1, mode="s").finalize().extrude(-57))
)
