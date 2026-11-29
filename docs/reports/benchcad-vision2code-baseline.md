# BenchCAD Vision2Code pilot

One frozen set of 300 Qwen3-VL-4B-Instruct predictions yielded two upstream
voxel IoUs and zero Gym geometry scores. Both upstream scores came from the
same cylinder program, which reached `Workplane.translate` outside Gym's `cq`
subset. The other 298 predictions failed upstream export. The fixed inputs
reproduced the same Gym and comparison digests on x86-64 and AArch64.

Both upstream-scored programs reached paired scoring when the same frozen
inputs were replayed with tuple translation enabled.
[Translation replay](benchcad-vision2code-translate.md)

## Inputs and scoring

BenchCAD's Vision2Code task asks models to generate executable CadQuery from
four orthographic views and uses occupancy IoU as its primary shape metric.
This pilot uses the three single-solid families in the C1 slice, 100 official
record IDs each from `lobed_knob`, `phone_stand` and `venturi_tube`. The slice
was chosen for the low number of CadQuery API forms in its reference programs.
It measures program outcomes and offline replay for one checkpoint and
decoding setting. [BenchCAD paper, §3.2](https://arxiv.org/html/2605.10865v2#S3.SS2)
· [C1 slice selection](../ROADMAP.md#c1--the-vertical-slice)

The manifest was frozen before inference. The pinned prompt builder supplied
its default four camera hints and the canonical four-view PNG rendered from
the frozen STEP. Qwen3-VL-4B-Instruct ran in BF16 on an RTX 5090 with greedy
decoding and a ceiling of 2,048 new tokens. Each grader received the same
UTF-8 program from the pinned upstream extractor and the same target STEP
bytes. All 300 target STEPs passed Gym's single-solid import check before
inference. [Capture and replay instructions](../../tools/benchcad/README.md)
· [Frozen inputs and model snapshot](../../tests/fixtures/benchcad-vision2code/baseline/README.md)

The upstream path uses the export and voxel IoU helpers pinned in ADR-0032
with CadQuery 2.3.0 and cadquery-ocp 7.9.3.0. It tessellates at 0.05, centers
each mesh on its own bounding box and scales each longest side to 1. It
fills voxels at pitch 1/64 and pads them onto a 68³ grid. The grade records
IoU to four decimal places and assigns zero to an export failure. This
protocol removes absolute position and scale from the voxel comparison.
Gym's geometry IoU uses the bodies in their original coordinates, using
the exact route where the kernel answers and the sampled route otherwise.
Gym also records normalized `voxel_iou_64` and `chamfer_x1000` for scored
pairs. Its reward (version 1 here) assigns −1.0 to the program failures in
this pilot. [Pinned regrader and metric](../adr/0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md)
· [Gym reward and field metrics](../ARCHITECTURE.md#the-reward)

## Results

| Measure | Frozen pilot |
|---|---:|
| Recorded, nonempty extracted programs | 300/300 |
| Upstream scored (export and metric return) | 2/300 (0.67%) |
| Upstream `export_error` | 298/300 (99.33%) |
| Upstream mean voxel IoU over all tasks | 0.0042493333 |
| Upstream mean voxel IoU over the two scored rows only | 0.6374 |
| Gym successful program executions | 0/300 |
| Gym invalidity, including program failures | 300/300 (100%) |
| Gym mean reward over all tasks | −1.0 |
| Gym geometry IoU routes, exact / sampled | 0 / 0 |
| Gym scored pairs | 0/300 |
| Scored by both graders | 0/300 |
| Timeouts, upstream / Gym | 0 / 0 |

Gym had zero target-stage and scoring-stage failures. All 300 Gym rows failed
at the program stage. Gym's survivor mean reward, geometry IoU, field voxel
IoU and field Chamfer are undefined at a denominator of zero. Upstream export
failure is the observed outcome for 298 tasks. The pinned wrapper supplies no
independent upstream B-Rep invalidity rate. A scored zero can also mask a
metric error under the pinned helper, though neither scored row here was zero.

| Family (100 tasks each) | Upstream scored | Upstream export error | Gym `syntax` | Gym `unsupported_api` | Gym `runtime` |
|---|---:|---:|---:|---:|---:|
| `lobed_knob` | 2 | 98 | 92 | 6 | 2 |
| `phone_stand` | 0 | 100 | 96 | 3 | 1 |
| `venturi_tube` | 0 | 100 | 76 | 24 | 0 |
| All | 2 | 298 | 264 | 33 | 3 |

## Findings, ranked by frequency of Gym program failure

1. **Syntax, 264 tasks.** The pinned extractor takes the first complete
   matching fence, or falls back to the stripped response when it contains
   recognizable CadQuery text. Of the 264 syntax failures, 248 extracted
   programs begin with an opening Python Markdown fence and have no closing
   fence. A parse-only probe removed the single opening fence line from
   each of those 248 programs. Of these, 247 still failed to parse, including
   148 with an unclosed parenthesis or bracket and 97 with too many nested
   parentheses. For example, `lobed_knob_000072_s20260505` still has an
   unclosed `(` after the removal, and `lobed_knob_000301_s20260505` has a
   deeply nested repeated call chain. The probe identifies malformed
   program text. The frozen rows contain no generated token counts or stop
   reasons, so they cannot establish how much of this came from the token
   ceiling. [Pinned extractor](https://github.com/BenchCAD/BenchCAD-main/blob/77fd16a80a4e5fc39964ee23b6cc3225beefac8f/benchcad_core/scoring/exec_cq.py)
2. **Unsupported API, 33 tasks.** Gym named `cq.Worker` on 25 rows.
   Upstream CadQuery also failed on that absent attribute, for example on
   `phone_stand_000575_s20260507`. Gym named `Workplane.translate` on three
   rows. Two scored upstream and are inspected below. The third,
   `lobed_knob_007531_s20260505`, continues to `.solid()`, which upstream
   CadQuery reports as an absent `Workplane` attribute. The other reported
   symbols were `cq.Plane` (two rows) and `cq.Workplane()`, `Workplane.mirror`
   and `cq.Origin` (one each). All five rows also failed upstream export.
3. **Runtime, three tasks.** `lobed_knob_000135_s20260505`,
   `lobed_knob_003289_s20260505` and `phone_stand_011024_s20260505` use
   `cq.Workplane("XY").box(1, 1, 1).extrude(...)` before creating any
   pending wire. Both graders reported `ValueError: No pending wires present`.
   The phone stand's extracted program ends at that call and directly
   reproduces the failure.

### Two upstream scores, both without a Gym geometry score

The two programs are byte-identical (SHA-256
`3a7099dea904b9c1c1b73ba191c3cc86729e4333f5558f5a66b8dd3d7cf3032e`).
Inspection of the candidate and target STEP dumps and PNGs showed a plain
cylinder against two distinct lobed knobs with through holes. Each candidate
STEP imported as one solid with three faces and genus 0, volume π/8 and
centroid `(0.5, 0.5, 0.75)`. Each target imported as one solid with genus 1.
Their different topology and original dimensions remain visible in the
measures even though the upstream metric normalizes the bounding boxes.

| Official record ID | Frozen and local upstream voxel IoU | Target volume | Target faces | Full target STEP SHA-256 |
|---|---:|---:|---:|---|
| `lobed_knob_001614_s20260505` | 0.6551 | 84,794.8655 | 13 | `578a5f8bd87311ba7e7fd121762e5b477916ed9b229b2d4f357fcd3951d406c8` |
| `lobed_knob_008661_s20260505` | 0.6197 | 81,811.6565 | 12 | `3e7a93ac59ab88cbcc1e0afa4109976a3286a61c1a495dbba36165b75fcb3d31` |

Gym assigned both rows `program/unsupported_api` with message
`Workplane.translate`. The reduction below builds the cylinder without the
translation and reaches that same status with it. The captured upstream
candidate exports share STEP data-section SHA-256
`7a7139d7d83c1a000170602a248d36120a4a0544cb6c8e47c9d87d72485d30c3`.
The `step7-local-regrade` run on 2026-11-28 at 19:59:01 UTC used x86-64,
Gym commit `e2f24eb`, and the SHA-256-verified frozen bundle listed below.
The isolated worker at the ADR-0032 pin reproduced the two voxel IoUs
in the table and the shared candidate data-section hash from fresh exports.
The evidence locates the difference in `cq` subset reach. Ranking numerical
metric gaps would require pairs that reach both scoring paths.

```sh
uv run --locked python - <<'PY'
from arris_gym import dump_text, run

base = 'import cadquery as cq\nresult = cq.Workplane("XY").circle(0.5).extrude(0.5)'
print(dump_text(run(base, dialect="cq")))
print(dump_text(run(base + '.translate((0.5, 0.5, 0.5))', dialect="cq")))
PY
```

The next geometry comparison needs a prediction set with enough executions
on both paths. For another generation run, record generated token counts
and stop reasons to diagnose malformed output. Track the translation form
as a Gym reach candidate on upstream-successful outputs. The pilot also
gives a fixed input bundle for a same-input replay once arris C13 ships.

## Offline reproduction and attribution

From the repository root in the locked Gym environment, run the following
with a new output directory. The CLI verifies the bundle join and hashes.
It replays Gym against the frozen targets and joins the frozen upstream
grades. The 60 s score deadline is the one verified on both CI architectures
using a separate timing set that reached Gym scoring.
[Timing evidence](../../tests/fixtures/benchcad-vision2code/timing/README.md#ci-evidence)

```sh
bundle=$(mktemp -d)
tar -xzf tests/fixtures/benchcad-vision2code/baseline/bundle.tar.gz -C "$bundle"
uv run --locked python tools/benchcad/vision2code.py replay \
  --bundle "$bundle" --out "$bundle/replay" --workers 4 --score-timeout 60
```

The output includes `comparison.json`, `comparison.md`, `rescore.json`
and `rescore.md`. For the cases above, inspect the matching row's `program`
in `predictions.jsonl`, `grade` in `upstream.jsonl` and `score.message` in
Gym's `rescore.json`. The local replay and CI run 46182315148, attempt 1,
matched on both digests and on the canonical comparison JSON and both
rendered tables byte for byte. Neither architecture had any timeout rows.
This verifies offline replay of the frozen bundle on arris 0.12.0 and NumPy
2.3.4. New GPU generations, render captures and upstream grades were outside
the cross-architecture replay. [CI jobs, output hashes and replay evidence](../../tests/fixtures/benchcad-vision2code/baseline/README.md#ci-replay-evidence)

| Artifact | SHA-256 |
|---|---|
| Frozen bundle | `aa0e493237473f381c52f2fad644564eb6fa17217ba3e6629cb49994421a2d05` |
| Manifest | `4491d1e0f6f1d340ce2b04474dcc0fac05bfe97f76af3287ccfcb3fc377cc994` |
| Predictions | `0fa20471dc5fb81b8a57dd681ceb5d8135d8d409a1274094b11fb71f4af56350` |
| Upstream grades | `1a45042a101c0847574acc0f2a3771660eb1087fb66dd76441c0d22fc830c19e` |
| Comparison digest | `63c6626e60116b3ac0eee622a4db118e49a44793475a496db3b1eebc5119dbba` |
| Gym digest | `97da9681dc822f042a87530fc11ff905ea73e8c34ebb65b7ddbf8d6212eed72a` |

To repeat `step7-local-regrade` at `e2f24eb`, use the extracted `$bundle`,
the locked oracle environment and a local BenchCAD checkout at
`.scratch/benchcad-v2c-upstream`. [Oracle setup](../../tools/benchcad/README.md)

```sh
PYTHONPATH=tools uv run --locked python - "$bundle" <<'PY'
import sys
from pathlib import Path

from arris_gym.sandbox._target import step_sha256
from benchcad._bundle import _load
from benchcad.vision2code import open_upstream

_, rows = _load(Path(sys.argv[1]))
with open_upstream(Path(".scratch/benchcad-v2c-upstream")) as upstream:
    for record_id in ("lobed_knob_001614_s20260505", "lobed_knob_008661_s20260505"):
        row = rows[record_id]
        grade, candidate = upstream._grade_capture(
            row.target.encode("utf-8"), row.prediction.program.encode("utf-8")
        )
        assert grade == row.upstream and candidate is not None
        print(record_id, grade.iou, step_sha256(candidate.decode("utf-8")))
PY
```

The reference programs come from the BenchCAD authors' `code_gen` corpus
at `5919f578ab09ec283603a082fab07c7639ab56eb` (CC BY 4.0). The bundled STEP
exports and four-view renders are transformations using the MIT-licensed
BenchCAD helpers at `77fd16a80a4e5fc39964ee23b6cc3225beefac8f`. The model
snapshot is Apache-2.0. The manifest records per-task reference, target and
render hashes. [Corpus and licence](https://huggingface.co/datasets/BenchCAD/BenchCAD/tree/5919f578ab09ec283603a082fab07c7639ab56eb)
· [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
· [MIT helpers and pins](../adr/0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md)
· [Model snapshot](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct/tree/ebb281ec70b05090aa6165b016eac8ec08e71b17)
