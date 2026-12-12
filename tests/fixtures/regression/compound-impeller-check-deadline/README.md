# Impeller target reaches the deadline on a replay

The full one-worker x86-64 replay at `fe6a5ea` checked
`impeller_007795_s20260505` successfully in 4.846 seconds of elapsed
preflight time. A six-ID timing replay at the same commit, with the
same worker count, arris 0.14.0 and sandbox defaults, returned
`timeout` in 5.008 seconds. Its diagnostic was
`the body worker ran past the 5.0 s deadline`.

`replay.json` holds the six-ID repeat. `full-replay-row.json` preserves the
impeller row from the original full 5 s replay committed at `a601958`.
The strict regression compares the same frozen STEP across the two saved
5 s runs and expects the target outcomes to match. The repeat uses
BenchCAD code_gen inputs at revision
`5919f578ab09ec283603a082fab07c7639ab56eb`, CC BY 4.0.
[Frozen STEP](../../benchcad-compound-targets/exports/impeller_007795_s20260505.step.gz) ·
[Full replay and timing ID list](../../../../docs/reports/benchcad-compound-step-targets.md#full-replay-comparison) ·
[Regression test](../../../test_benchcad_compound_replay.py)

```sh
git show a601958:tests/fixtures/benchcad-compound-targets/replay.json \
  | jq -S '.rows[] | select(.reference.record_id == "impeller_007795_s20260505")'
```
