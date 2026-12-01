# Workplane val controls

The strict regression programs and their matching oracle reports exercise
the [placed box](../regression/cq-val-placed-box/), [compound](../regression/cq-val-compound/),
[point with parent stock](../regression/cq-val-points-with-stock/),
[curved cut](../regression/cq-val-curved-bounds/) and two frozen Sol
predictions, [007888](../regression/cq-val-centered-knob-007888/) and
[008970](../regression/cq-val-centered-knob-008970/).

The placed box and compound use closed-form expectations. The curved cut
removes a radius-3 cylinder from radius-5 stock. The axes are four units
apart along X. In coordinates relative to the stock's axis, the circles
meet at `(4, ±3)`. The tool removes the stock's positive X tip, leaving
those intersections as its X maximum. After placement of the stock, the
world-space bounds are `(-4, -7, 1)` to `(5, 3, 3)`. The oracle supplies
the remaining measures. The two knob expectations use the oracle's
measures and the through bores establish genus one. Both translated
bodies have their bounding-box center at `(0.5, 0.5, 0.5)`.
[ADR-0041](../../../docs/adr/0041-cq-val-reads-the-current-solid-and-bounds-are-in-world-coordinates.md)

Run from the repository root with the locked oracle.

```sh
uv sync --locked --project tools/oracle
mkdir -p .scratch
uv run --locked python tools/oracle_run.py \
  tests/fixtures/regression/cq-val-*/program.py \
  --workers 4 --out .scratch/workplane-val-oracle.jsonl
```

Each `oracle.json` holds the corresponding report with elapsed seconds
omitted. For each frozen Sol control, the `oracle_before` program keeps
the original text up to the assignment whose right-hand side is
`part.val().BoundingBox()` and appends `result = part` and a newline.
Read the actual bounds from that part with `part.val().BoundingBox()`.
The measured translation in each kernel is `0.5` minus the midpoint
of each bounds interval. The arris comparison uses the wheel's
`Model.tight_bounds` on the sandboxed body before placement and
after `Workplane.translate()` with the measured vector.
[Bounds and placement measurements](bounds-controls.json)

`vision2code.jsonl` identifies all 16 upstream-scored `Workplane.val`
blockers in the cleanup artifacts at `3ba99b17`. The `next` field
records the outcome of an isolated Gym probe that supplied only solid
selection and tight bounds. A null value means the program returned a
valid body. Each row is keyed by arm, official record ID and SHA-256
of the original prediction program. The frozen inputs and replay fixture
verify the rows' provenance.
[Reviewed cleanup control](../../../docs/reports/benchcad-vision2code-workplane-clean.md#cross-architecture-verification) ·
[Frozen input replay](../../../tools/benchcad/README.md#workplane-cleanup-replay)
