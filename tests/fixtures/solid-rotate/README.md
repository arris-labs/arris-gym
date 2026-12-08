# Standalone rotation controls

The programs in `cq/` exercise the positional tuple form of `Solid.rotate`.
The locked oracle reports in `oracle.jsonl` identify the exact programs by
SHA-256 and omit wall-clock seconds. `record.py` regenerates the boundary
programs from the existing Workplane controls and regressions by inserting
`.val()` before `.rotate()`. The axis endpoints and angle stay the same.
[Rotation and native validation](../../../docs/adr/0043-cq-workplane-rotate-turns-the-current-solid-about-a-world-line.md)

## Closed forms

The 2 × 4 × 6 box has volume 48 and area 88. The signed quarter turn
about the Z-parallel line through (1, 2, 0) swaps the radial spans and sends
its centre (3, 5, 7) to (4, 0, 7). The compound adds an equal box at
(11, 5, 7). The two boxes stay disjoint through the +90° turn about +Z.
Their centres become (−5, 3, 7) and (−5, 11, 7).

| Control | Volume | Area | Centroid | Min bound | Max bound |
| --- | ---: | ---: | --- | --- | --- |
| `box-offset` | 48 | 88 | (4, 0, 7) | (2, −1, 4) | (6, 1, 10) |
| `compound` | 96 | 176 | (−5, 7, 7) | (−7, 2, 4) | (−3, 12, 10) |
| `cylinder-rims` | 1513π/96 | π(161 + 15√2)/8 | (1, 0, 1) | (−1, −2, −1) | (3, 2, 3) |

`cylinder-rims` turns a cleaned radius-2, length-4 cylinder onto +X
about the Y-parallel line through (0, 0, 1). The rotated seam lies on
its −Z side. The two rims selected by `>Z` each lose a quarter-unit
chamfer. The result is a length-7/2 cylinder with two height-1/4
frustums of radii 2 and 7/4. The central sidewall, two frustum walls
and two end discs give the area. The symmetry and central cylinder
preserve the centre and bounds. `clean-parallel` turns the cleaned
cylinder segment and chamfers the two straight boundary edges now
parallel to Y. Its rounded boundary measures come from the locked
oracle and agree with the existing Workplane control.
[Workplane controls](../workplane-rotate/) · [Agreement tolerance](../../../docs/adr/0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)

## Numeric boundaries

The standalone and Workplane oracle reports have the same statuses,
diagnostics and successful geometry for all 14 boundary cases. The
Workplane rows for the four regression programs are in `oracle.jsonl`.
The other ten Workplane rows are in the earlier control directory.
[Workplane oracle reports](../workplane-rotate/oracle.jsonl)

| Case | Locked oracle | Gym Workplane control under ADR-0043 |
| --- | --- | --- |
| Valid zero angle | Original placement | Original placement |
| Coincident endpoints at 90°, zero or infinite angle | `gp_Dir()` construction error | `OpDegenerateError` for a zero axis |
| Infinite endpoint, or NaN start with zero angle | Timeout at 30 s | `OpDegenerateError` for a nonfinite axis |
| NaN or infinite angle with a finite axis | Timeout at 30 s | `OpDegenerateError` for a nonfinite angle |
| Axis of length `1e300` | `gp_XYZ::Normalized()` construction error | +90° about Z |
| Endpoint difference overflows binary64 | Timeout at 30 s | +90° about Z |
| Axis of length `1e-160` | +90° about Z | +90° about Z |
| Axis of length `1e-162` | `gp_Dir()` construction error | +90° about Z |
| Two distant oblique axes | `ok`, with centroids off the closed forms | Closed-form placements |

The distant turns preserve volume and area in the oracle. On the line
through the origin, the oracle's Y centroid is about `1.3135593220`,
compared with the closed-form `1.8135593220`. For the offset line the
oracle's Z centroid is about `7.8983050847`, compared with the closed-form
`8.6610169492`. The closed forms use the exact line direction `(1, 3, 7)`
and the point `(0, 0, 0)` or `(1, 0, 0)` on that line. The Gym regressions
assert those placements. The rotated circular-cap bounds regression
continues to cover its native bounds discrepancy.
[Distant line through origin](../regression/cq-rotate-distant-axis-through-origin/) · [Distant offset line](../regression/cq-rotate-distant-offset-axis/) · [Native cap bounds](../regression/arris-rotated-cylinder-cap-bounds/)

## Frozen Matched Luna phone stand

`luna.json` records the task, capture and grading pins, the one-record
frozen replay and the rotation-only edit. The recorder verifies the
original program and raw target against the archived upstream grade and
loads the entire frozen bundle before scoring. The original stopped at
`Solid.rotate` with `unsupported_api` and reward −1 in that replay. The edit wraps
both standalone receivers in `Workplane(obj=...)` and unwraps each
rotated copy with `.val()`. It retains the original panel construction,
rotation arguments and final fuse. The upstream grade is from the frozen
original. The diagnostic Gym score uses the same original target.
[Archived program and grade](../benchcad-vision2code/matched/gpt-6-luna/) · [Attribution](../benchcad-vision2code/matched/README.md)

Both oracle programs give one solid with 14 faces. The edited Gym body
has 14 planar faces and agrees with both under ADR-0005. Its exact IoU
against the frozen target is `1.876292898954676e-7` and its reward is
`0.20218979850253974` under version 1. Its normalized voxel IoU at 64
and the frozen upstream voxel IoU are both 0. The four-view dumps show
the two V-shaped panels on the edited Gym and imported oracle bodies.
The frozen target has a flat base and an angled back.

With standalone rotation, the original produces the same body SHA-256,
exact IoU and reward as the Workplane substitution. The offline test
checks the frozen program, raw STEP target and imported target body
hashes, and both graders report normalized voxel IoU of zero.
[Eleven-arm replay and CI evidence](../../../docs/reports/benchcad-vision2code-solid-rotate.md)

## Reproduction

Run from the checkout at `005f569` to reproduce the original
blocker. The Gym worker uses a 5 s program and target deadline and a
60 s score deadline. The oracle worker uses 30 s per program to match
the Workplane controls. The optional four-view dumps use imported oracle
STEP and the equivalent Gym Workplane turns for the two curved controls.

```sh
root=$(mktemp -d)
fixture=tests/fixtures/solid-rotate
uv sync --locked --offline --project tools/oracle
uv run --locked --offline python tools/benchcad/vision2code.py prepare-matched \
  --include-api-arms --out "$root/matched"
uv run --locked --offline python tools/benchcad/vision2code.py replay \
  --bundle "$root/matched/gpt-6-luna" --record-id phone_stand_007788_s20260505 \
  --out "$root/original" --workers 4 --score-timeout 60
PYTHONPATH=tools uv run --locked --offline python "$fixture/record.py" \
  "$root/matched/gpt-6-luna" "$root/original/comparison.json" "$root/evidence" --pictures
```

The recorder checks exact program hashes, the frozen replay's provenance,
closed forms and Luna's geometry. Fresh successful oracle reports can
vary in STEP ordering and last-bit measures. Compare them by exact
program hash, versions, status and counts and by measures under ADR-0005.
[Oracle replay policy](../../../docs/adr/0030-c2-fidelity-replays-committed-oracle-reports.md)
