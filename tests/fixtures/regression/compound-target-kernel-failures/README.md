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

All five cases reproduced in the two 600 s CI timing jobs. The gate
replays each frozen STEP through the isolated workers with one replay
worker and the calibrated 1,800 s deadline from ADR-0049. When a case
meets its desired assertion, its strict expected failure becomes an
unexpected pass and fails the gate.
[Timing evidence](../../../../docs/reports/benchcad-compound-step-targets.md#deadline-calibration)

```sh
uv run --locked --offline pytest -rx tests/test_benchcad_compound_replay.py \
  -k 'test_compound_target_'
```

`BENCHCAD_COMPOUND_REPLAY` supplies the directory for the separate
fresh-artifact comparison of the full 827-target replay.
