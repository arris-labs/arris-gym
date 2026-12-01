# Chamfer the straight edges of a cut cylinder cap

The cutter leaves the segment at Y ≥ 1 of a radius-5, length-4 cylinder
along X. A 0.25 chamfer along X should bevel the two straight edges where
the cylindrical surface meets the cutter plane. The result has one
solid, one shell and genus zero.

The pinned CadQuery 2.3.0 and OCP 7.9.3.0 run in step 1 of the
`Workplane.clean` plan (`a697ddf`) built the chamfer for this exact
program. [The control report](../../workplane-clean/oracle.jsonl) records
it as `split-plain-parallel.py`. Its report is copied to `oracle.json`
and supplies the desired volume, area, centroid and bounds.
[ADR-0040](../../../../docs/adr/0040-cq-workplane-clean-unifies-selection-on-the-current-solid.md#selector-controls)
records the companion control with an explicit cleanup and the
inspection of the resulting solids.

The arris 0.12.0 cut retains two faces on the same cylindrical surface.
Raw parallel-edge selection includes the interior edge between them.
Arris returns `OpDegenerateError` with
`degenerate result: the edge's faces meet at a tangent dihedral, which has no corner to blend (+e26, +f17, +f18)`.
The regression requires the chamfered solid under a strict expected
failure.

```sh
uv run --locked pytest --runxfail tests/test_regression.py -k cq-split-cylinder-cap-chamfer
```
