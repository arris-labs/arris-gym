# Geometry adapted from CAD-Recode validation stem 366 (CC-BY-NC-4.0).
import cadquery as cq

plane = cq.Workplane("ZX", origin=(0, -1, 0))
triangle = (
    plane.sketch().segment((0, 22), (3, 21)).segment((3, 22)).segment((0, 23)).close().assemble()
)
result = (
    plane.sketch().push([(1, 22)]).circle(2).reset().face(triangle, mode="s").finalize().extrude(51)
)
