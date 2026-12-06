# Retain the cleaned side after a new cut

The first cut makes a split cylindrical side. After cleanup a second cut
shortens the cylinder from length four to length three. CadQuery keeps the
merged side and bevels the two straight boundaries. The oracle report
supplies the volume and measures for the one chamfered solid.

The pinned Gym path retains the split side. The ordinary edge selection
on the new Boolean result includes the tangent edge and arris refuses the
chamfer. A second explicit cleanup selects the boundary edges and builds
the oracle's chamfer under ADR-0005.
[Standalone probe](../../solid-cut/)
