import cadquery as cq

stock = cq.Workplane("XY").box(2, 4, 6)
result = stock.faces(">Z").workplane().pushPoints([(1, 2)]).val()
