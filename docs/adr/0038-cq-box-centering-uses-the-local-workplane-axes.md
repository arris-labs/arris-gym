# ADR-0038: `cq` box centering uses the local workplane axes

- Status: accepted
- Date: 2026-11-30

## Context

The frozen Vision2Code translation replay has 32 upstream-scored arm
records whose first blocker is `Workplane.box(num, num, num; centered=tuple)`.
They cover 22 official `phone_stand` IDs. Their programs contain 88
literal tuple calls and five explicit `centered=True` calls. Both C2
censuses contain only the plain three-number form. The C3 predictions
supply the demand for this lift. The human accepted the boolean and
tuple forms in `0a5fb75`.
[Translation replay](../reports/benchcad-vision2code-translate.md) ·
[C2 censuses](../../tests/fixtures/c2/)

## Decision

`Workplane.box(length, width, height, *, centered=True)` accepts a
boolean or a tuple of exactly three booleans. A scalar applies the
same flag to all three axes. The flags apply in order to the drawing
plane's x, y and normal. For dimension `d`, a true flag gives the local
interval `[-d/2, d/2]` and a false flag gives `[0, d]`. The intervals
are relative to the drawing plane's origin, including an origin moved
by `center`, or to the point left by a lone `moveTo`.

Use a rectangle shifted by half the corresponding side for each false
in-plane flag. Offset the profile by minus half the height for a true
normal flag and extrude by the height. The all-true case uses the
original box construction, including when the keyword is omitted.
Fuse the result with any stock further up the chain. Dimensions and
stack contexts retain their existing rules. The adapter uses
`arris.build`. CadQuery runs in the oracle worker.
[Pinned arris API](../ARRIS_API.md#workplane)

The subset declaration recognizes the keyword's outer kind under
[ADR-0012](0012-reach-is-decided-statically-from-the-subsets-declarations.md).
The method checks the tuple's arity and member types and refuses a
malformed value with `UnsupportedApi` naming `Workplane.box` and the
argument. Positional flags, `combine` and `clean` remain outside the
subset. This supersedes the `centered=bool` refusal example in
[ADR-0007](0007-a-cq-workplane-is-a-frozen-stack-over-arris-build.md)
and resolves the `centered=False` deferral for this form.

## Checked controls

The x86-64 run at `aa87a49` used Python 3.12.3 with CadQuery 2.3.0
and cadquery-ocp 7.9.3.0 in the oracle and arris 0.12.0 and NumPy
2.3.4 in the Gym worker. All three oracle controls and the three
`arris.build` equivalents returned `ok`. Both sides agreed with
the closed forms under [ADR-0005](0005-the-agreement-tolerance-is-set-from-a-calibration-set.md).
The body worker found one solid of genus zero without checker
violations in each arris control.

| Control | Volume | Area | Centroid | Tight bounds, min to max | Faces, oracle / arris |
|---|---:|---:|---|---|---:|
| Shifted `XZ` | 192 | 208 | (11, 16, 35) | (9, 12, 32) to (13, 20, 38) | 6 / 6 |
| Oblique, then `center` | 192 | 208 | (3.026585998069, 5.580280297142, 2.726975850287) | (−2.346065214951, 1.932033892043, −2.317157118254) to (8.399237211089, 9.228526702242, 7.771108818829) | 6 / 6 |
| Fused `XY` stock | 168 | 188 | (0, 0, 1.5) | (−2, −3, −2) to (2, 3, 5) | 6 / 14 |

The `XZ` frame maps `(u, v, w)` to `(10 + u, 20 - w, 30 + v)`.
The point `(1, 2)` and flags `(True, False, False)` give local
intervals `[-1, 3]`, `[2, 8]` and `[0, 8]`. The oblique
control maps drawing coordinates to `(1, 2, 3) + R p`, where
`R = Rx(30°) Ry(45°) Rz(60°)`. After `center(2, -1)`, the flags
`(False, True, True)` give intervals `[2, 6]`, `[-4, 2]`
and `[-4, 4]` in the frame before `center`. Take the extrema of
the eight transformed corners and transform the midpoint
`(4, -1, 0)` for the centroid. Both controls are 4 × 6 × 8
rectangular prisms.

The fused control shares a 4 × 6 footprint and joins the height
intervals `[-2, 2]` and `[1, 5]` into `[-2, 5]`. Its volume
is `4 * 6 * 7` and its exterior area is
`2 * (4 * 6 + 4 * 7 + 6 * 7)`. The oracle count of six faces
is the exterior rectangle count. The arris count of fourteen
includes the coplanar splits retained by fusion under ADR-0005.

The text dump for the shifted `XZ` reduction reported volume
`192.00000000000006`, area `208.00000000000009`, centroid
`(11, 16, 35)` and six planar faces. Its bounds extend by
`2e-7` on each side under the kernel's padding convention. The
four-view dumps of the arris result and the imported oracle STEP
showed the same prism. The bounds and centroid check its placement.

The oracle reports reproduced on a second run. The pre-lift
body SHA-256 values use each control with its `centered` keyword
omitted under `dialect="cq"`.

| Control | Oracle report digest | Before-lift omitted body SHA-256 |
|---|---|---|
| Shifted `XZ` | `ff73cd451eeba8824a6d2a661d6b809ab1dd61285a3e03044975d1ccb8209f56` | `8dac36844bc2d9ec44fa919f4e75ecc4572ddb4ef909e56a668cfdff23ad213f` |
| Oblique, then `center` | `eb5cd3b4570f29f65aa29163cdc7fa6ee3af380b32f771ff8fb75fab0c76a6c9` | `e8f9563e09f3e29b6a1eb583547edec6a8bd914b7c5e0ab4c9bf68ba85aca54f` |
| Fused `XY` stock | `9076fb1efff96597fb7b000f6c7fa262a70e7fbc9b8c562865542289bb159e61` | `66c99e26e58d390dfb7c404b6aa5653cca0e87d55583685f427ef46a2b8c5453` |

## Consequences

- The frozen C2 references use the unchanged omitted form. The
  Vision2Code replay measures which predictions reach paired scoring.
- The change supplies candidate bodies to the existing version 1
  reward calculation under
  [ADR-0021](0021-an-arris-bump-moves-the-recorded-arris-version-not-the-rewards.md).

## Alternatives considered

- Admit tuple flags alone. Two of the affected programs contain a
  scalar `True` call that could still block scoring. The boolean case
  uses the same placement rule as the uniform tuple.
- Defer the keyword. This retains the 32 first blockers in the frozen
  Vision2Code replay.

## Reproduction

Run these controls from the repository root with the locked oracle
environment. The omitted body digests in the table were measured on
`aa87a49` before the lift.

```sh
uv sync --locked --project tools/oracle
probe=.scratch/inspect/workplane-box-centered
mkdir -p "$probe/oracle" "$probe/arris"
cat > "$probe/oracle/shifted-xz.py" <<'PY'
import cadquery as cq

result = (
    cq.Workplane("XZ", origin=(10, 20, 30))
    .moveTo(1, 2)
    .box(4, 6, 8, centered=(True, False, False))
)
PY
cat > "$probe/oracle/oblique.py" <<'PY'
import cadquery as cq

result = (
    cq.Workplane("XY")
    .transformed(offset=cq.Vector(1, 2, 3), rotate=cq.Vector(30, 45, 60))
    .center(2, -1)
    .box(4, 6, 8, centered=(False, True, True))
)
PY
cat > "$probe/oracle/fused.py" <<'PY'
import cadquery as cq

result = (
    cq.Workplane("XY")
    .box(4, 6, 4)
    .workplane(offset=1)
    .box(4, 6, 4, centered=(True, True, False))
)
PY
cat > "$probe/arris/shifted-xz.py" <<'PY'
import arris.build as b

plane = b.Workplane.of((10, 20, 30), (0, -1, 0), (1, 0, 0))
result = plane.rect(4, 6, center=(1, 5)).extrude(8)
PY
cat > "$probe/arris/oblique.py" <<'PY'
import math

import arris.build as b

# The local x and normal columns of Rx(30°) Ry(45°) Rz(60°).
a, c, s = math.sqrt(2) / 2, math.sqrt(3) / 2, 0.5
x = (a * s, c * c + s * a * s, s * c - c * a * s)
z = (a, -s * a, c * a)
plane = b.Workplane.of((1, 2, 3), z, x)
base = b.Workplane.of(plane.point(2, -1, -4), z, x)
result = base.rect(4, 6, center=(2, 0)).extrude(8)
PY
cat > "$probe/arris/fused.py" <<'PY'
import arris.build as b

stock = b.Workplane.XY(-2).rect(4, 6).extrude(4)
new = b.Workplane.XY(1).rect(4, 6).extrude(4)
result = stock.fuse(new)
PY
uv run --locked python tools/oracle_run.py --workers 2 \
  --out "$probe/oracle.jsonl" "$probe"/oracle/*.py
uv run --locked python - "$probe" <<'PY'
import json
import re
import sys
from pathlib import Path

from arris_gym import dump_text, run
from arris_gym.fidelity import FidelityOutcome, OracleReport, compare

root = Path(sys.argv[1])
for line in (root / "oracle.jsonl").read_text().splitlines():
    row = json.loads(line)
    source = Path(row["path"])
    oracle = OracleReport.model_validate(row["report"])
    arris = run((root / "arris" / source.name).read_text(), dialect="arris")
    omitted = re.sub(r", centered=\([A-Za-z, ]+\)", "", source.read_text())
    baseline = run(omitted, dialect="cq")
    assert compare(arris, oracle).outcome is FidelityOutcome.AGREE
    assert baseline.body is not None
    print(source.stem, oracle.digest(), baseline.body.sha256)
    print(dump_text(arris))
PY
```
