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

## Frozen capture

The dated Standard rate snapshot is in `rates.json`. The `probes/` directory
holds the synthetic PNG, both response records and the probe reservation
journal. Both probes answered “Red” and returned the requested model ID,
Standard processing and 31 input tokens. The probe reservations were
$0.0256 for Terra and $0.2048 for Astra.

The official capture used eight workers. Both arms completed all 90
attempts, and the pinned extractor returned a program for every response.
The largest input was 584 tokens in each arm. `reservations.jsonl` records
all 180 official reservations. The total reservation including probes was
$20.9664 against the approved $22 cap. At the snapshot rates, the usage
reported by the API for the 182 requests corresponds to $1.960504.

`capture.json` binds the manifest, prompt, rate snapshot, journals, probe
files, response archives and predictions by SHA-256. Each arm contains
`responses.jsonl.gz` and `predictions.jsonl` in official record ID order.
