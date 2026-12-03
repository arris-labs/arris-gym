# Workplane.rotate controls

[ADR-0043](../../../docs/adr/0043-cq-workplane-rotate-turns-the-current-solid-about-a-world-line.md)
records the stack, axis and selector decisions. The programs in `cq/`
are the exact inputs to the locked CadQuery 2.3.0 and cadquery-ocp
7.9.3.0 oracle. The `oracle.jsonl` reports bind their SHA-256 values
and omit wall-clock seconds.

`native.py` is the preliminary rotation probe loaded into the sandbox
worker ahead of each control. It uses the wheel's `Solid.moved`, the
ordinary Workplane derivation and selectors, and the worker's body path.
It also lets the cylindrical placement rule recognize perpendicular
axes within the model's angular tolerance during the probe.

## Closed forms

The box has volume 48 and area 88 from side lengths 2, 4 and 6. The
centres and tight bounds follow from rotating the corner coordinates.
The union contains both disjoint boxes, so its centroid is their mean
and its area and volume are their sums.

| Control | Centroid | Min bound | Max bound |
| --- | --- | --- | --- |
| `box-axis`, +90° about Z | (−5, 3, 7) | (−7, 2, 4) | (−3, 4, 10) |
| `box-axis-reversed`, +90° about −Z | (5, −3, 7) | (3, −4, 4) | (7, −2, 10) |
| `box-offset`, −90° about the Z-parallel line through (1, 2, 0) | (4, 0, 7) | (2, −1, 4) | (6, 1, 10) |
| `box-oblique`, +120° about (1, 1, 1) | (7, 3, 5) | (4, 2, 3) | (10, 4, 7) |
| `box-source-reuse`, source and `box-axis` | (−1, 4, 7) | (−7, 2, 4) | (4, 7, 10) |
| `box-zero` | (3, 5, 7) | (2, 3, 4) | (4, 7, 10) |
| `box-large-axis`, `box-overflowing-difference` | (−5, 3, 7) | (−7, 2, 4) | (−3, 4, 10) |

The last two Gym controls are the same world turn as `box-axis`. Their
oracle reports give a construction error and a timeout, respectively.

The offset quarter-turned cylinder has a radius of 2 and a length of
4. Its centre is (1, 0, 1), with tight bounds from (−1, −2, −1) to
(3, 2, 3). The volume is 16π and area 24π. Its seam lies on the −Z
side of the rotated axis. Ranking `>Z` gives the two rims. Ranking
`<Z` gives just the seam and the chamfer has no suitable edges.

A cylinder with both rims chamfered by 1/4 consists of a radius-2
cylinder of length 7/2 and two frustums of height 1/4 with radii 2 and
7/4. The volume is 1513π/96. The wall, two end discs and two frustum
walls give area π(161 + 15√2)/8. Symmetry preserves the centre and the
bounds. This construction applies to `cylinder-rims`, `revolve-quarter`
and `revolve-azimuth`. The quarter-turned revolve has centre (1, −1, 0)
with bounds (−1, −3, −2) to (3, 1, 2). The azimuth turn leaves its
Y axis and centre fixed and the tight bounds are ±2 in all coordinates.
It reproduces the [native cap bounds regression](../regression/arris-rotated-cylinder-cap-bounds/)
after the correct pair of rims is chamfered.

The cleaned cylinder segment rotates the
[existing split-face control](../workplane-clean/split-parallel.py)
by +90° about Z, so its centroid moves to (−2.6751751775215973, 0, 0)
and the two straight boundary edges lie along Y. The volume and area
match the previously checked blend. The exact locked oracle report
for this rotated program records the projected bounds. The extremal
`>Y` blend requires joining rim fragments and exercises the existing
Gym refusal.

## Reproduction

```sh
uv sync --locked --project tools/oracle
fixture=tests/fixtures/workplane-rotate
probe=.scratch/inspect/workplane-rotate
mkdir -p "$probe"
uv run --locked python tools/oracle_run.py --workers 4 \
  --out "$probe/oracle-raw.jsonl" "$fixture"/cq/*.py
```

Normalize the rows with Python's sorted JSON keys, remove
`report.seconds` and make each path relative to the fixture directory.
Run the probe in the program worker and dump each outcome.

```sh
uv run --locked python - <<'PY'
import json
from pathlib import Path

from arris_gym import dump_png, dump_text, run

root = Path("tests/fixtures/workplane-rotate")
scratch = Path(".scratch/inspect/workplane-rotate")
native = (root / "native.py").read_text()
rows = []
for line in (scratch / "oracle-raw.jsonl").read_text().splitlines():
    row = json.loads(line)
    path = Path(row["path"])
    row["path"] = str(path.relative_to(root))
    del row["report"]["seconds"]
    rows.append(json.dumps(row, sort_keys=True))
    result = run(native + "\n" + path.read_text(), dialect="cq")
    (scratch / f"{path.stem}.arris.txt").write_text(dump_text(result))
    if path.stem in ("cylinder-rims", "revolve-quarter", "revolve-azimuth", "clean-parallel"):
        dump_png(result, scratch / f"{path.stem}.arris.png")
(scratch / "oracle.jsonl").write_text("\n".join(rows) + "\n")
PY
```
