# CAD-Recode compound contact classification

These reduced STEP targets derive from the frozen CAD-Recode validation
references, CC-BY-NC-4.0, revision
`17d554bbc50a23de6cf6a742a3e0ed867f000153`.
[CAD-Recode attribution and capture](../../cadrecode-references/README.md)

| Reduced target | Source stem | Reduction | Native refusal on arris 0.14.0 |
|---|---|---|---|
| `arc-cut` | `394` | Keep the extrusion of the two-arc profile cut by a rectangle. Remove the separated cylinder and box. 4 solids and 19 faces become 2 solids and 10 faces. | `OpDegenerateError` on tangent contact |
| `cylinder-in-ring` | `81` | Remove the notch from the cylinder and use the XY plane at the origin. Unite a radius-12 cylinder extruded to Z = −100 with a radius-48 ring extruded to Z = −64 and a 24 × 42 rectangular through-hole. 16 faces become 12. | `OpUnsupportedError` on a cylinder surface and line curve |

The arc pieces are tangent. In the ring pair, the cylinder's diameter
equals the hole's 24 mm width, so it touches two opposing walls without
interior overlap. In the locked CadQuery 2.3.0 and Open CASCADE 7.9.3.0
oracle workers, both reduced shapes pass the checker. For each pair
`Shape.distance` is 0 mm and `Shape.intersect(...).Volume()` is 0 mm³.
Each `oracle.json` records the successful oracle check and the STEP DATA
hash for the adjacent `target.step.gz`.

The isolated step worker should classify each pair as touching and return
the ordinary ADR-0048 `runtime` exclusion. The two strict expected
failures exercise this policy through `read_target` under the library
default deadline.
[ADR-0048](../../../../docs/adr/0048-admit-verified-compound-step-targets.md)

```sh
uv run --locked --offline pytest -rx tests/test_cadrecode_reference_regressions.py
```
