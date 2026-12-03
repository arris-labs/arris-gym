# cq-retainer-plate-arc-loop-intersection

Reduced from `bearing_retainer_cap_013795_s20260505` of
[BenchCAD](https://huggingface.co/datasets/BenchCAD/BenchCAD) `code_gen`,
revision `5919f578ab09ec283603a082fab07c7639ab56eb`,
[CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/).
The central cylinder and a plate with one nearly tangent arc form
one genus-zero shell. Straight chords replace three arcs, and the later
cuts are omitted.

CadQuery 2.3.0 builds one solid, recorded in `oracle.json` by
`uv run tools/oracle_run.py` on the reduced program. The expected
volume, area, centroid and bounds come from that report. On arris
0.12.0 the checker reports `L5 f10: loop 0 intersects itself` and
`L5 f11: loop 0 intersects itself`. On arris 0.13.0 the body passes
the checker and agrees with those oracle measures.
