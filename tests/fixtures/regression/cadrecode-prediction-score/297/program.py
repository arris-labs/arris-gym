# SPDX-License-Identifier: CC-BY-NC-4.0
import cadquery as cq

w0 = cq.Workplane("XY")
r = (
    w0.sketch()
    .arc((-26, -22), (-22, -27), (-9, -36))
    .segment((-9, -40))
    .arc((-11, -1), (-14, -12))
    .segment((-26, -22))
    .assemble()
    .reset()
    .face(w0.sketch().segment((-9, -50), (-8, -50)).segment((-9, 0)).close().assemble(), mode="s")
    .reset()
    .face(
        w0.sketch()
        .segment((-9, -350), (-8, -36))
        .segment((-6, -39))
        .arc((-1, -40), (26, -22))
        .segment((-9, -22))
        .close()
        .assemble()
    )
    .finalize()
    .extrude(-59)
)
