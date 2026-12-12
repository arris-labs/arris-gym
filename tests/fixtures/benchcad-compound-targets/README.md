# BenchCAD compound STEP targets

The six frozen [upstream controls](controls/README.md) exercise BenchCAD's
export, renders and grades. `geometry.json` records the pinned arris
wheel's product trees, solid and placement refusals, measures, interference
and body worker results for those same STEP bytes and the constructed
controls. Run the [geometry command](../../../tools/benchcad/README.md#compound-step-controls)
to regenerate the record. The test replays the record offline.

Each geometry worker reads the STEP text into a fresh model. When every
pair is `apart`, it combines the bodies with `fuse_many` in the
`StepRead.solids` order and serializes the result. A fresh body worker
reads those bytes, runs the full check and measures the body under the
same deadline. The tool records the product tree for every case and
establishes how much evidence a successful combination provides.

| Control | Wheel observation |
|---|---|
| `boxes` | One root, two identity leaves and one solid index per leaf. |
| `boxes-reordered` | Exchanging the B-Rep instance IDs reverses the solid order. The leaves still visit the small box before the large box, with indices 1 and 0. The fused measures agree in both orders. |
| `box-occurrence` | The translated ancestor places the large box at [(4, −2, 3), (7, 0, 5)] in the returned body. Its leaf reports identity. Applying the ancestor displacement to that body again would move it twice. |
| `reuse` | Both leaf occurrences reference STEP instance #60. The two world-space bodies have indices 0 and 1 and `StepSolid.instance` values 0 and 1. Both bodies are apart and survive combination. |
| `refused-placement` | The translation refers to a point where an axis placement belongs. The occurrence and its second solid carry the same `Malformed` refusal, with entity #20. |
| `missing-placement` | Removing the second representation relationship leaves two independent roots. Both bodies and the separation verdict match `boxes`. |
| `mixed-placement` | Removing only the transformation puts the second box directly on the root, alongside its surviving child. |
| `two-cubes` | The arris export puts both body indices on one root with no children. The body worker checks two pieces, volume 2, area 12 and centroid (2, 0.5, 0.5). |
| `touching`, `overlap`, `duplicate` | Face contact, positive common volume 0.5 and positive common volume 1, respectively. |
| `bounds-overlap` | A cube fits in the missing corner of an L-shaped prism with a gap of 1, even though its bounding box lies inside the prism's. |
| `sealed-cavity` | A cubical shell and a separate box give two material pieces and three shells, volume 68 and area 152. |
| Ball knob | The rod's world bounds agree with upstream. The sphere leaf has a rotation and solid #154 is refused for its vertex loop at #157. |
| Hinge | All four identity leaves cover the four world-space bodies. Two plate/tube pairs report point contact and the middle plate/tube pair receives an `OpUnsupportedError`. |

For all combinations with body readback, the worker measures were equal
before and after serialization. The absolute residuals against component
volume and area sums, weighted centroid and union of padded bounds were
each at most 10⁻¹² in these controls. The record reports this upper bound
in units of `residual_unit` and displays measures to nine decimal
places. Tight bounds are recorded separately for comparison with the
constructed dimensions and the upstream world bounds. The kernel's
padded bounds grow by twice its model tolerance at the faces of the
tested axis-aligned boxes. These observations measure the controls.
Admission tolerances still depend on the replay evidence.
[Compound centroid background](../../../docs/adr/0016-a-cq-compound-is-one-solid-whose-body-holds-a-shell-per-piece.md)

The [sphere](../regression/step-sphere-vertex-loop/README.md) and
[hinge tangent pairs](../regression/step-hinge-tangency/README.md) have
strict regressions with analytic expectations.
