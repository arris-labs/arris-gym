# Translation controls

The controls cover the positional tuple and list API forms in ADR-0037.
Each recorded report comes from CadQuery 2.3.0 and cadquery-ocp 7.9.3.0
running the exact program beside it through `tools/oracle_run.py`. The
tests also hold the Gym result to the construction.

- The `YZ` box has world dimensions 2 × 4 × 6. Its moved and source
  branches keep volume 48 and area 88 each. Their union is disjoint,
  with twice the volume and the midpoint of the two centroids. The
  zero displacement keeps the source measures. The three-number list
  moves the box to the same location as the tuple. CadQuery moves the
  two-number list by zero in Z, keeping the source's Z bounds and
  centroid height. Gym returns `unsupported_api` for that list.
- The compound's two cubes have volume 8 and area 24 each. Their
  midpoint moves by the same displacement as their bounds with
  either the tuple or the list.
- The pilot cylinder and chamfered rim have the closed forms in ADR-0037.
  A chamfer on the seam alone fails on the cylinder and in the separate
  full-revolve control. Each selection depends on the seam placement.
- The drawing-plane control makes a second cube at (8, 2, 3). The
  current drawing plane projects its original origin to the moved box's
  x coordinate. The two bodies are disjoint and their combined centroid
  is the volume-weighted sum.
- The pending profile cuts a radius-0.5 cylinder of height 4 at x = 0.75,
  where it was drawn. The stock is a 4-unit cube with a 0.75-unit-long
  rectangular addition at x = 2.375 before the shift. After the move by
  (0.5, 0, 0.5) the stock still contributes 64.75 units of volume. The
  addition exposes 3 units of area and the bore changes area by 3.5π.
- The pending rectangle cuts a 1 × 1 column of height 4 through the
  same translated stock at x = 0.75. Its four walls add 16 units
  of area, and the two openings remove 2. The stock contributes
  volume 64.75 before the cut and 60.75 after. The box contributes
  64 units of volume centred at x = 0.5, the addition contributes
  0.75 centred at x = 2.875, and the column removes 4 centred at
  x = 0.75. Their signed first moments give net centroid x at
  31.15625 / 60.75.
- The rounded draft control chamfers the cap rim. It compares the
  result's measures both to the pinned oracle and to the same chamfer
  before translation, with the displacement applied to the centroid
  and bounds. Rim fragments introduced by the analytic pieces of the
  draft would otherwise reach the blend.
