# Vision2Code retry eligibility

`eligibility.json` records the eleven eligible originals and their verbatim
Gym program diagnostics. The preparation command replays all 300 originals
with four workers, the default 5 s program and target deadlines and a 60 s
scoring deadline. It verifies the six Gym digests and the pinned comparison
digests under the historical Gym package label, and compares the eleven
eligibility records byte for byte with this file. The staged bundles retain
the original predictions, upstream grades, STEP files and PNGs.

```sh
uv run --locked --offline python tools/benchcad/vision2code.py prepare-retries \
  --out .scratch/vision2code-retries/base
cmp .scratch/vision2code-retries/base/eligibility.json \
  tests/fixtures/benchcad-vision2code/retries/eligibility.json
```

The underlying BenchCAD tasks are by the BenchCAD authors and licensed
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The frozen API
predictions carry OpenAI API terms.
[BenchCAD](https://huggingface.co/datasets/BenchCAD/BenchCAD) ·
[Matched capture](../matched/README.md) · [Expansion capture](../expansion/README.md) ·
[arris 0.14.0 evidence](../arris-0.14.0/README.md)
