# Translation of a pending rectangle

The regression builds a 2 × 4 rectangle on XZ, translates its visible
wire by `[7, -5, 3]`, and extrudes the pending wire by 3 along −Y. The
prism has volume 24, area 52, centroid `(0, -1.5, 0)`, bounds
`(-1, -3, -2)` to `(1, 0, 2)`, six planar faces and one solid.

`oracle.json` records the report for the exact regression program.
The [oracle controls](oracle-controls/) record the following on CadQuery
2.3.0 with cadquery-ocp 7.9.3.0.

| Control | Observation |
|---|---|
| `placements.py` | The moved visible wire is centered at `(7, -5, 3)`. The source and pending wire stay centered at the origin. The drawing plane keeps its origin and the child keeps the source as its parent. |
| `untranslated.py` | The untranslated prism has the same STEP digest as the regression and placement control. |
| `zero.py` | Zero displacement keeps the visible center and yields the same prism. |
| `nan.py`, `positive-infinity.py`, `negative-infinity.py` | The moved wire's four vertices have nonfinite Y coordinates. Extrusion still uses the original pending wire and yields the same prism. |
| `overflow.py` | A rectangle drawn at Y = 1e308 has four finite vertex Y coordinates. Moving it by +1e308 along Y gives four infinite vertex Y coordinates. The program returns the control prism to record the assertions in the oracle. |

On arris 0.13.0, sketch relocation retains the shifted plane. Validating
the relocated sketch with `Sketch.profile()` accepts zero displacement
and raises `OpDegenerateError` with
`degenerate result: profile plane is not finite` for NaN, either
infinity, and the overflowing origin. The rectangle receiver uses this
refusal at translation. [ADR-0037](../../../../docs/adr/0037-cq-translate-moves-the-current-solid-in-world-coordinates.md)

`guarded-contexts.json` supplies other operations for both a standalone
translated rectangle and one drawn on stock. The Gym refuses these
operations with `unsupported_api` naming the translated rectangle,
including as a boolean operand. Running the same 88 programs on the
pinned oracle gives 47 `ok`, 16 `no_result` and 25 `runtime` reports.

```sh
fixture=tests/fixtures/regression/cq-translate-pending-rectangle
mkdir -p .scratch/inspect/workplane-translate-pending-rectangles
uv run --locked python tools/oracle_run.py --workers 2 \
  --out .scratch/inspect/workplane-translate-pending-rectangles/oracle.jsonl \
  "$fixture/program.py" "$fixture"/oracle-controls/*.py
```

```sh
uv run --locked python - <<'PY'
import json
from pathlib import Path

fixture = Path("tests/fixtures/regression/cq-translate-pending-rectangle")
out = Path(".scratch/inspect/workplane-translate-pending-rectangles/guarded-contexts")
out.mkdir(parents=True, exist_ok=True)
operations = json.loads((fixture / "guarded-contexts.json").read_text())
for name, source in (
    ("plain", 'cq.Workplane("XZ").rect(2, 4)'),
    ("stock", 'cq.Workplane("XY").box(4, 4, 2).faces(">Z").workplane().rect(2, 2)'),
):
    for index, (expression, _) in enumerate(operations):
        (out / f"{name}-{index:02}.py").write_text(
            f"import cadquery as cq\nmoved = {source}.translate([7, -5, 3])\nresult = {expression}\n"
        )
PY
uv run --locked python tools/oracle_run.py --workers 4 \
  --out .scratch/inspect/workplane-translate-pending-rectangles/guarded-contexts.jsonl \
  .scratch/inspect/workplane-translate-pending-rectangles/guarded-contexts/*.py
```
