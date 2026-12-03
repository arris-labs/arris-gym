import cadquery as cq
from OCP.BRep import BRep_Builder
from OCP.TopAbs import TopAbs_INTERNAL
from OCP.TopoDS import TopoDS_Wire

r = cq.Workplane("XY").box(4, 6, 8)
cap = r.faces(">Z").val()
edge = cq.Edge.makeLine(cq.Vector(-1, 1, 4), cq.Vector(1, 2, 4))
cap.wrapped.Free(True)
builder = BRep_Builder()
wire = TopoDS_Wire()
builder.MakeWire(wire)
builder.Add(wire, edge.wrapped.Oriented(TopAbs_INTERNAL))
builder.Add(cap.wrapped, wire)
