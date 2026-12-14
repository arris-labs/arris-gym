# SPDX-License-Identifier: CC-BY-NC-4.0
import cadquery as cq

w0 = cq.Workplane("ZX")
r = (
    w0.sketch()
    .arc((-37, 34), (-49, -12), (-32, -38))
    .segment((5, -39))
    .arc((32, -23), (39, 15))
    .arc((39, 10), (35, -4))
    .arc((28, 37), (-25, 37))
    .arc((-32, 21), (-37, 34))
    .assemble()
    .finalize()
    .extrude(-97)
    .union(w0.sketch().circle(50).finalize().extrude(-94))
)
