# CAD-Recode prediction tessellation during scoring

All three reduced programs use dialect `cq`. Each should produce a checked
body that scores exact IoU and reward of 1 against itself. On arris 0.14.0
each passes execution and validation, then scoring returns `runtime` with
the native diagnostic below.
[Strict regression test](../../../test_reward_scoring.py)

- [26](26/program.py) keeps the first two extrusions and their union.
  It removes the inner circle, replaces two arcs with a straight segment,
  and uses the default workplane origin.
  `arris.MeshFaceError: f9: polygon 0 segment 36 crosses polygon 0 segment 2`
- [297](297/program.py) keeps the first extrusion with its first thin
  subtraction and its added profile. It drops the second subtraction and
  the later unions, replaces three sides of the added profile with one
  segment, and uses the default workplane origin.
  `arris.MeshFaceError: f1: polygon 0 segment 19 crosses polygon 0 segment 4`
- [954](954/program.py) drops the detached extrusion and joins the two-arc
  extrusion to the annular extrusion. It centers the annulus at the default
  workplane origin and translates the arc coordinates with it.
  `arris.MeshFaceError: f7: polygon 1 segment 1 crosses polygon 0 segment 2`

The programs adapt the frozen CAD-Recode model predictions for validation
stems 26, 297 and 954 from corpus revision
`17d554bbc50a23de6cf6a742a3e0ed867f000153`.
The original model and validation data are by Danila Rukhovich, Elona
Dupont, Dimitrios Mallis, Kseniya Cherenkova, Anis Kacem and Djamila Aouada.
These reductions and their recorded diagnostics are licensed CC-BY-NC-4.0.
[Frozen predictions](../../cadrecode-model/predictions/manifest.json) ·
[Paper](https://arxiv.org/abs/2412.14042) ·
[Licence](https://creativecommons.org/licenses/by-nc/4.0/)

On arris 0.15.0 each of the three checked bodies scores against itself successfully with exact IoU and reward 1.
