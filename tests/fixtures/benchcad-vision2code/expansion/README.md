# BenchCAD Vision2Code expansion

The expansion uses the BenchCAD Vision2Code corpus at
`5919f578ab09ec283603a082fab07c7639ab56eb`, published by the BenchCAD
authors under CC BY 4.0. The 90-task manifest carries each task's source
and licence and pins the reference program, STEP and canonical four-view
PNG from the [pilot archive](../baseline/README.md). The pinned BenchCAD
regrader is `77fd16a80a4e5fc39964ee23b6cc3225beefac8f`.
[BenchCAD corpus](https://huggingface.co/datasets/BenchCAD/BenchCAD/tree/5919f578ab09ec283603a082fab07c7639ab56eb) ·
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) ·
[ADR-0035](../../../../docs/adr/0035-expand-the-matched-benchcad-vision2code-comparison.md)

The manifest selects ranks 11–40 by ascending SHA-256 of UTF-8 official
record IDs in each pilot family, breaking ties by ID. It lists the 30
tasks per family in official ID order. The selection is disjoint from
the original 30-task manifest. The offline preparation command checks
the selection and hashes before materializing the targets and renders
from the pilot archive.

```sh
uv run --locked --offline python tools/benchcad/vision2code.py prepare-matched \
  --cohort expansion --out .scratch/benchcad-expansion
```

The tool verifies and materializes the canonical manifest byte for byte.
Both API models consume the same manifest and canonical PNGs through
[capture-matched](../../../../tools/benchcad/README.md#matched-responses-api-capture).

The manifest SHA-256 is `0d388fc9e8260fe62d44522c9545ab7e07817d36054b58200c17b950a455a204`.
