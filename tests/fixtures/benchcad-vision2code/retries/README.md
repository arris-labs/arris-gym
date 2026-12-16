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

## Live retry capture

The 2026-12-16 capture validated three probes and delivered 17 retries
across the eleven eligible IDs. The 20 calls reserved $0.913408 in
total and reported usage priced at $0.037058900 under the Standard rates
in `rates.json`. Every reservation has a recorded delivery. The journal
holds the exact request and raw response bodies, and the per-attempt
files hold the extracted text and Gym execution observations.
[OpenAI API pricing](https://developers.openai.com/api/docs/pricing)

## Retry grades and replay

After freezing a capture, grade the delivered retries on x86-64 with the
locked oracle environment and the local BenchCAD checkout. Copy both grade
files into the capture directory before replay.

```sh
V=tools/benchcad/vision2code.py
R=tests/fixtures/benchcad-vision2code/retries
W=.scratch/vision2code-retries
uv run --locked --offline python "$V" grade-retries \
  --upstream CHECKOUT --capture "$R" --out "$W/grades"
cp "$W/grades/upstream.jsonl" "$W/grades/grades.json" "$R/"
uv run --locked --offline python "$V" replay-retries --capture "$R" --out "$W/replay"
```

The grade manifest binds the dispatch journal, dated rates, observed
attempts and upstream grades to the original pins. Each grade identifies
the raw output, independently checked extraction and target. Offline
replay checks the extraction rules against the delivered text, verifies
the grade hashes and runs Gym on the original targets. It writes
`attempts.jsonl`, `comparison.json` and `comparison.md`. A reservation
without a recorded delivery remains in dispatch accounting and leaves the
last evaluated attempt in the comparison. A recorded delivery without an
observation gets an empty-program row and retains the original response in
the journal.
