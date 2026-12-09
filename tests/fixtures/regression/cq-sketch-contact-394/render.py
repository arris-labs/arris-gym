# Geometry adapted from CAD-Recode validation stem 394 (CC-BY-NC-4.0).
import cadquery as cq

section = cq.Workplane("XY", origin=(0, 0, -9)).sketch()
section.arc((24, 17), (28, -3), (25, 17)).arc((25, 18), (24, 17)).assemble()
result = section.push([(26.5, 7.5)]).rect(5, 19, mode="s").finalize().extrude(26)

result = cq.Workplane("XY", origin=(0, -100, 0)).box(1, 1, 1).union(result)
