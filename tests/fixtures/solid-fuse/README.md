# Solid fuse probe

The three frozen Vision2Code predictions each stop at `Solid.makeCone` in
an unchanged `vision2code.py replay --record-id` run. The offline recorder
verifies their extracted program and full-file target hashes against the
arm bundles and archived grades. The targets are from BenchCAD revision
`5919f578ab09ec283603a082fab07c7639ab56eb` under CC-BY-4.0. The frozen
predictions are attributed to the respective API captures.
[Matched arm](../benchcad-vision2code/matched/README.md) ·
[Expansion arm](../benchcad-vision2code/expansion/README.md)

The probe prepends `native.py` to each Gym program inside the worker. It
keeps the existing Workplane, cylinder, result and body-check paths. The
locked CadQuery 2.3.0 and cadquery-ocp 7.9.3.0 oracle runs the frozen
programs and the prefixes that expose each construction or Boolean stage.
The cone is a full revolution of an axial profile. The fuse calls pass the
tools in argument order to arris 0.13.0's binary and multi-operand
operations. The Terra fuse prediction uses the multi-operand cut.

All 24 frozen geometry stages return `ok` and one solid on both workers.
Volume, area, centroid and bounds agree under ADR-0005. The inspected
four-view renders of the three final bodies match their oracle STEP imports.
The program and target deadlines are 5 s. The scoring deadline is 60 s.
[Stage evidence](stages.jsonl) ·
[Agreement tolerances](../../../docs/adr/0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)

| Frozen prediction | Final volume | Upstream voxel IoU | Gym `voxel_iou_64` | Gym reward |
|---|---:|---:|---:|---:|
| Matched Sol `venturi_tube_009069_s20260505` | 0.04025526661127576 | 0.4924 | 0.5524585029752583 | 0.17183036206860075 |
| Expansion Terra `venturi_tube_005998_s20260505` | 35812.58545459686 | 0.0658 | 0.06657420249653259 | 0.17001138042540545 |
| Expansion Terra control `venturi_tube_001778_s20260505` | 26358.28071167394 | 0.0310 | 0.030817610062893082 | 0.1722029781049254 |

Both fuse paths and the cone-only control reach `ok` scoring with reward
version 1. Their original-coordinate IoU is zero. Sol's body spans 1 in Y
against approximately 519 for its target. The two Terra candidates run
along X while their targets run along Y. The scores are for the transient
substitutions. The two evidence files bind the exact program, target, body
and score hashes and retain the untouched baselines.
[Score evidence](scores.jsonl) ·
[Reward and field metrics](../../../docs/ARCHITECTURE.md#the-reward)

## Constructed controls

- At `(5, -2, 1)`, a frustum of radii 2 and 1 and height 3 has volume
  `7π` in either direction of X and Y, including nonunit direction
  vectors. A radius-1 cylinder of length 2 on its small end brings the
  volume to `9π` in one solid. An oblique frustum also agrees with the
  oracle. Standalone cones and the Boolean values check tight bounds.
  The Workplane results keep their padded bounds.
- The disjoint binary and four-tool fuses yield two solids at volumes
  `9π` and `15π`. The final cuts on the frozen programs preserve one
  solid and agree with the oracle on the cut volumes and other measures.
- The cone meridian matches the oracle on the four axial controls and
  the oblique `(1, 2, 3)` control. The seam centre is the frustum's axial
  midpoint displaced by `1.5` along the meridian's radial direction. In
  a conical and cylindrical fused tool, keeping the cylinder record lets
  `edges("<X")` reach the same seam-only chamfer refusal on both workers.
  Clearing the records makes Gym refuse the selection. Conical seams
  retain the bounded selection behavior of ADR-0020. The `(1, 1, 0)`
  regression records a different oracle meridian and the corresponding
  parallel selection refusal.
  [Parallel seam regression](../regression/cq-oblique-cone-parallel-seam/)
  [Seam rules](../../../docs/adr/0020-a-cq-edge-selection-ranks-edges-by-their-centre-of-mass-and-a-blend-passes-over-seams-in-one-call.md)
- Both placements of a single zero radius produce a tip. The locked
  oracle rejects equal radii and a positive radius, height or change of
  radius below `1e-7`. A negative radius or height and zero direction
  produce `runtime`. The measured direction controls also reject finite
  components whose squared norm underflows to zero or overflows.
- The oracle accepts the exact `1e-7` radius and height controls and the
  `2e-7` thin cone. The native revolve refuses those three profiles. The
  same constructions are strict regressions with closed forms and their
  own locked oracle reports.
  [Short radius](../regression/arris-cone-revolve-short-radius/) ·
  [Short height](../regression/arris-cone-revolve-short-height/) ·
  [Thin profile](../regression/arris-cone-revolve-thin-profile/)

## Reproduction

`bundle_root` contains the two materialized arm directories
`matched/gpt-6.2-sol` and `expansion/gpt-6.1-terra` from the offline replay.
The recorder invokes `vision2code.py replay --record-id` for each baseline
and `tools/oracle_run.py --out` for the geometry reports. It writes the
intermediate oracle programs and their raw reports to the scratch output.
[Offline arm bundles](../../../tools/benchcad/README.md#translation-replay)

```sh
uv sync --locked --project tools/oracle
probe=.scratch/inspect/solid-fuse/reproduce
PYTHONPATH=tools uv run --locked --offline python \
  tests/fixtures/solid-fuse/record.py "$bundle_root" "$probe" --pictures
for name in stages scores; do
  cmp "tests/fixtures/solid-fuse/$name.jsonl" "$probe/$name.jsonl"
done
uv run --locked --offline pytest tests/test_solid_fuse_probe.py tests/test_regression.py
```
