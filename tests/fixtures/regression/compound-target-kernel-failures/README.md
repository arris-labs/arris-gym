# Kernel failures on checked BenchCAD compound targets

The longer replay deadline exposes three kinds of kernel failure after the
original 5 s run timed out. The frozen STEP files below come from BenchCAD
code_gen revision `5919f578ab09ec283603a082fab07c7639ab56eb`, CC BY 4.0.
[Manifest and attribution](../../benchcad-compound-targets/README.md#frozen-c2-cohort)

| Target | Observed on arris 0.14.0 | Expected |
|---|---|---|
| [`torsion_spring_011508_s20260505`](../../benchcad-compound-targets/exports/torsion_spring_011508_s20260505.step.gz) | Step worker crashes with a failed memory allocation under its 512 MiB address-space limit | A target verdict within the worker limits |
| [`worm_screw_016605_s20260505`](../../benchcad-compound-targets/exports/worm_screw_016605_s20260505.step.gz) | `OpInternalError` from the NURBS/cylinder section query | A target verdict without an internal refusal |
| [`flat_link_009653_s20260505`](../../benchcad-compound-targets/exports/flat_link_009653_s20260505.step.gz) | Volume changes when combining the separated pieces | Checked combined body preserving component measures and piece count |
| [`knob_008648_s20260505`](../../benchcad-compound-targets/exports/knob_008648_s20260505.step.gz) | Volume changes when combining the separated pieces | Checked combined body preserving component measures and piece count |
| [`torus_link_017596_s20260505`](../../benchcad-compound-targets/exports/torus_link_017596_s20260505.step.gz) | Centroid changes when combining the seven separated pieces | Checked combined body preserving component measures and piece count |

All five cases reproduced in the two 600 s CI timing jobs. The strict
regressions use the saved replay in the gate. To exercise the original
STEP bytes after a kernel change, run the same assertions on a fresh replay.
[Timing evidence](../../../../docs/reports/benchcad-compound-step-targets.md#deadline-calibration)

```sh
out=.scratch/compound-target-kernel-failures
uv run --locked --offline python tools/benchcad/compound_targets.py replay \
  --bundle tests/fixtures/benchcad-compound-targets --out "$out" --target-timeout 1800 \
  --stem torsion_spring_011508_s20260505 --stem worm_screw_016605_s20260505 \
  --stem flat_link_009653_s20260505 --stem knob_008648_s20260505 \
  --stem torus_link_017596_s20260505
BENCHCAD_COMPOUND_REPLAY="$out" uv run --locked --offline \
  pytest --runxfail tests/test_benchcad_compound_replay.py -k 'test_compound_target_'
```
