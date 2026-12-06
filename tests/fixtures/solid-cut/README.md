# Standalone cut and cleanup probe

The two frozen Matched Luna predictions and their full target files match
the program and target SHA-256 values in the archived grades. Both
`vision2code.py replay --record-id` baselines end `unsupported_api` at
`Solid.cut(Solid)`. The terminal cut reaches scoring with binary
subtraction alone. The second prediction then stops at `Solid.clean`.
The targets come from BenchCAD revision
`5919f578ab09ec283603a082fab07c7639ab56eb` under CC-BY-4.0. The frozen
predictions come from the Matched Luna API capture under OpenAI API terms.
[Frozen arm](../benchcad-vision2code/matched/gpt-6-luna/) ·
[Baseline and integrity records](baselines.jsonl)

The native probe calls the pinned wheel's binary cut and keeps the existing
standalone Boolean result path. The transient cleanup makes a new value with
the original body, seam records and bounds policy. Wrapping that value with
`Workplane(obj=solid)` uses the unified boundary selector from ADR-0040.
Translated and scaled copies carry the selector. A new Boolean result uses
ordinary selection. The Gym programs run inside the program worker. The
locked CadQuery 2.3.0 and cadquery-ocp 7.9.3.0 oracle measures the same
programs and prefixes. The program and target deadlines are 5 s. The
scoring deadline is 60 s.
[Workplane cleanup](../../../docs/adr/0040-cq-workplane-clean-unifies-selection-on-the-current-solid.md) ·
[Standalone Booleans](../../../docs/adr/0045-cq-solid-cones-revolve-a-world-space-profile.md#amendment-2026-12-05--standalone-booleans)

All seven frozen stages finish `ok` with a checked single solid on both
workers. The judged measures agree under ADR-0005 and solid counts under
ADR-0016. The second model's cut and cleanup give identical Gym body hashes,
oracle STEP data hashes, counts and score digests. Both terminal candidates
have original-coordinate IoU zero and both frozen upstream scores are zero.
Four-view renders of each terminal candidate match the oracle STEP render.
[Stage reports and scores](stages.jsonl) ·
[Agreement tolerance](../../../docs/adr/0005-the-agreement-tolerance-is-set-from-a-calibration-set.md) ·
[Compound solid counts](../../../docs/adr/0016-a-cq-compound-is-one-solid-whose-body-holds-a-shell-per-piece.md#amendment-2026-11-25--solid-counts-include-pieces-with-sealed-cavities)

| Frozen prediction | Final operation | Final volume | Gym `voxel_iou_64` | Gym reward |
|---|---|---:|---:|---:|
| `lobed_knob_002911_s20260505` | cut | 0.40040222274688747 | 0.5630769001356973 | 0.19101170129952666 |
| `lobed_knob_008970_s20260505` | clean | 0.6508940155266549 | 0.3812350738678741 | 0.20683249939755344 |

## Constructed controls

- The radius-1 bore in the 4 × 4 × 4 box gives volume `64 − 4π`, area
  `96 + 6π`, genus one and one solid. The 2 × 4 × 4 centered slab leaves
  two solids of volume eight each and combined area 48. A disjoint tool
  leaves the original box with volume 64 and area 96. The three agree with
  the locked oracle. Complete removal gives arris `OpDegenerateError`,
  `degenerate result: the result has no material (+b0, +b1)`. CadQuery's
  subtraction gives an empty compound and the oracle worker crashes when it
  tries to measure its void box. The worker's desired `no_result` report is
  a strict regression. [Empty-cut regression](../regression/oracle-empty-cut/)
- The split-cylinder construction from ADR-0040 keeps volume
  117.34792265819117 and the same body bytes in Gym. The oracle merges the
  split cylindrical face, moving from five faces to four. The planar
  cuts and remaining cylindrical side keep the same judged measures.
  [Topology regression](../regression/cq-solid-clean-split-topology/)
- Wrapping the cleaned value and calling `edges("|X").chamfer(0.25)` bevels
  the two straight boundary edges on both workers. The original branch
  still selects Gym's interior tangent edge and reaches its existing
  `OpDegenerateError`. The locked oracle chamfers the raw branch. The moved
  control translates by `(2, 1, 3)`. The scaled control doubles both the
  body and the chamfer size, making the resulting volume eight times as
  large. Both copies agree with the oracle. The inspected parallel chamfer
  renders show the bevel at the ends of the curved side.
  [Raw-branch regression](../regression/cq-split-cylinder-cap-chamfer/)
- A chamfer on `edges(">X")` needs a joined rim, as does a chamfer without
  an edge filter. CadQuery builds both blends. Gym retains the ADR-0040
  `unsupported_api` outcome when the selection requires joined fragments.
  [Rim regression](../regression/cq-solid-clean-joined-rim/) ·
  [Unfiltered blend regression](../regression/cq-solid-clean-unfiltered-blend/)
- A new cut trims the cleaned split cylinder at X = 1. The raw Gym selection
  again includes the interior tangent edge. The oracle retains the earlier
  face merge and chamfers with volume 87.82666238875672. Explicitly cleaning
  the new solid in Gym gives the same judged measures. The oracle exports
  the same STEP data with or without the second cleanup.
  [New Boolean regression](../regression/cq-solid-clean-after-new-cut/)
- The placed cylinder tool's seam reaches the seam-only `runtime` outcome
  on both workers after cut, cleanup and wrapping. Clearing the native
  seam records causes Gym to refuse the edge selection before it reaches
  the chamfer. [Seam selection](../../../docs/adr/0020-a-cq-edge-selection-ranks-edges-by-their-centre-of-mass-and-a-blend-passes-over-seams-in-one-call.md)

## Reproduction

The live tests run the constructed programs through the public
`Solid.cut` and `Solid.clean` forms and compare them with the locked
oracle reports in `stages.jsonl`. The live Luna replay also checks the
terminal body hashes and score terms against the probe.
[Constructed controls](../../test_solid_cut_probe.py) ·
[Frozen replay tests](../../test_benchcad_cq_solid_replay.py)

Run the recorder at the commit that introduces this directory to reproduce
its unsupported baseline comparisons. The recorder writes the intermediate
programs, raw oracle reports and inspection dumps to the scratch output.
Committed crash evidence keeps the oracle exception and normalizes the
checkout path in worker tracebacks.

```sh
probe=.scratch/inspect/solid-cut/reproduce
uv sync --locked --project tools/oracle
uv run --locked --offline python tools/benchcad/vision2code.py prepare-matched \
  --include-api-arms --out "$probe/matched"
PYTHONPATH=tools uv run --locked --offline python tests/fixtures/solid-cut/record.py \
  "$probe/matched/gpt-6-luna" "$probe" --pictures
for name in stages baselines; do
  cmp "tests/fixtures/solid-cut/$name.jsonl" "$probe/$name.jsonl"
done
uv run --locked --offline pytest tests/test_solid_cut_probe.py tests/test_regression.py
uv run --locked --offline pytest -m oracle tests/test_oracle_worker.py \
  -k 'empty_boolean or complete_subtraction'
```
