from arris.build import Workplane

plane = Workplane.XY()
left = plane.rect(2, 2, center=(-3, 0)).extrude(2)
right = plane.rect(2, 2, center=(3, 0)).extrude(2)
result = left.fuse(right)
