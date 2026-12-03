# Solid scale controls

[ADR-0042](../../../docs/adr/0042-cq-solid-scale-copies-about-the-world-origin.md)
records the decision and measured controls. The nine constructed
programs are under [regression](../regression/). Their `expected.json`
files hold closed-form measures. The scale and standalone translation
controls exercise the live subset. The wrapper control retains a
strict expected failure while its form is outside the subset.
`oracle.jsonl` binds each exact program's SHA-256 to a locked
CadQuery 2.3.0 and cadquery-ocp 7.9.3.0 report. Only wall-clock seconds have been removed from the command's
JSONL. `factors.json` holds the exact pair of programs and observations
for each native and oracle boundary case. The oracle's oversized-int
diagnostic embeds process-specific addresses.

`native.py` is a temporary probe loaded inside the program worker. It
supplies only the proposed transforms and wrapper so existing geometry,
body checks, measurements and the result path still run. The separate
`provenance.py` control asserts source bytes, its face tags and the
native maps at factors one and two. The [strict lookup regression](../regression/arris-scale-provenance-lookup/)
asserts that enumerated handles can look up their image in the map.

`vision2code.jsonl` measures the three stages of the 14 affected
predictions. The original source is pinned by arm, official record ID
and program SHA-256 in the [val records](../workplane-val/vision2code.jsonl),
with the original BenchCAD CC-BY-4.0 attribution. The original program
runs on the locked oracle for the placement stage. The first two stages
use an isolated hook that passes the solid before scale and after scale
to `show_object`. The Gym hook applies the same observation to the
native operation. These worker runs measure execution and geometry.
The full replay measures scoring.

From the repository root, reproduce the constructed reports and the
frozen stage measurements with the locked oracle.

```sh
uv sync --locked --project tools/oracle
probe=.scratch/inspect/solid-scale
mkdir -p "$probe"
uv run --locked python tools/oracle_run.py --workers 2 \
  --out "$probe/oracle.jsonl" tests/fixtures/regression/cq-scale-*/program.py
PYTHONPATH=tests:tools uv run --locked python \
  tests/fixtures/solid-scale/record_vision2code.py "$probe"
uv run --locked pytest tests/test_cq_solid_scale.py tests/test_regression.py \
  -k 'solid_scale or cq-scale or arris-scale'
```

The Python tests compare the native controls with the recorded oracle
reports at ADR-0005's tolerance. To reproduce the boundary oracle runs,
write each `oracle_program` value from `factors.json` verbatim to its
own file and pass those files to the same oracle command. Its default
30 s deadline applies to the NaN control.
