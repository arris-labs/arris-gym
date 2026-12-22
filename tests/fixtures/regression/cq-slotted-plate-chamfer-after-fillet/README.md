# Slotted plate chamfer after fillet

From `slotted_plate_010849_s20260505` in [BenchCAD](https://huggingface.co/datasets/BenchCAD/BenchCAD), `code_gen` revision `5919f578ab09ec283603a082fab07c7639ab56eb` ([CC-BY-4.0](https://creativecommons.org/licenses/by/4.0)). The fixture retains the operations that reproduce the blend refusal and the oracle's invalid result.

The rim has existing radius-1.31 blends, with three rectangular through cuts and four bores in the plate. The 1.42 chamfer asks arris to blend into those existing rounded corners. Arris refuses the corner arrangement. The pinned oracle builds an invalid shape for this fixture, recorded in `oracle.json`.

The corpus row remains a refusal on arris 0.15.0. The reduction and
the corpus program now report the same diagnostic:

```text
degenerate result: the blend does not fit its faces: it leaves its face through an edge that is not the corner's own, a trim misses or consumes a corner edge, or two blends' contacts on one face cross or swap order (+e22, +f60)
```
