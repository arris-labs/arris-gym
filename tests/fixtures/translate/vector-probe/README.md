# Positional Vector translation controls

The constructed programs compare positional Vector and tuple displacements
on the same YZ box, two-cube compound and XZ rectangle. The box moves to
centroid `(8, -3, 6)` with volume 48, area 88 and bounds `(7, -5, 3)` to
`(9, -1, 9)`. The compound has two solids, volume 16, area 48 and centroid
`(6, -1, 6)`. The rectangle's visible centre moves to `(7, -5, 3)`. The
pending wire stays at `(0, 0, 0)`, so extrusion by 3 produces a prism
with volume 24, area 52 and centroid `(0, -1.5, 0)`. The
`rectangle-placement-*.py` controls assert the two wire centres in the
oracle worker. The constructed programs use the repository's licence.

[Oracle evidence](oracle.json) records status, measures and STEP data-section
hashes from CadQuery 2.3.0 with cadquery-ocp 7.9.3.0. Each Vector and tuple
pair has the same STEP digest. The frozen Bonsai prediction's pair also
hashes to `ef94184d5e385508f68bdb469cc5256dfe9e66908439ff2e2a5e3ced65de9a89`.
Both produce two solids, volume 0.15 and area 3.7, with centroid near
`(0, 0.3, 0.15)`.

[Bonsai probe evidence](bonsai.json) identifies the original model capture
(Apache-2.0) and BenchCAD target (CC-BY-4.0). Their original program and
target hashes agree with the frozen prediction, manifest and upstream
grade. The original prediction ends `unsupported_api` at
`Workplane.translate(call)` on the standalone cut control. Removing
`cq.Vector` from the argument of each of the prediction's three
`translate` calls gives the tuple probe. The probe reaches exact IoU
`0.0000016487917877287621`, normalized voxel IoU
`0.00023316817254444768` and reward `0.17481059236581198` under reward
version 1 against the same target. The original upstream voxel IoU is
`0.0002`. The two Gym rows' `target_sha256` hashes the imported body,
and `record.target_sha256` hashes the frozen STEP file bytes.
[Matched capture and licences](../../benchcad-vision2code/matched/README.md)

Prepare the Matched Bonsai bundle and replay its one original record at
the standalone cut control. Extract the exact UTF-8 prediction bytes from
`matched/bonsai/predictions.jsonl` as `bonsai-vector.py` in the scratch
directory. Save its tuple probe there as `bonsai-tuple.py`. Use the tuple
program and original STEP text in a `RescoreEntry` with dialect `cq` and
call `rescore` with four workers and a 60 s scoring deadline.

```sh
root=.scratch/inspect/workplane-translate-vector
uv run --locked --offline python tools/benchcad/vision2code.py prepare-matched \
  --include-api-arms --out "$root/matched"
uv run --locked --offline python tools/benchcad/vision2code.py replay \
  --bundle "$root/matched/bonsai" --out "$root/blocked" \
  --record-id phone_stand_007980_s20260505 --workers 4 --score-timeout 60
uv sync --locked --offline --project tools/oracle
uv run --locked --offline python tools/oracle_run.py --workers 2 \
  --out "$root/oracle.jsonl" tests/fixtures/translate/vector-probe/*.py "$root"/bonsai-*.py
```
