# BenchCAD Vision2Code retries

`eligibility.json` records the eleven eligible originals and their verbatim
Gym program diagnostics. The preparation command replays all 300 originals
with four workers, the default 5 s program and target deadlines and a 60 s
scoring deadline. It verifies the six Gym digests and the pinned comparison
digests under the Gym package label for the selected arris pin, and compares the eleven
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
[arris 0.14.0 control](../arris-0.14.0/README.md) ·
[arris 0.15.0 replay](../../../../docs/reports/arris-0.15.0.md#frozen-retries)

## Live retry capture

The 2026-12-16 capture validated three probes and delivered 17 retries
across the eleven eligible IDs. The 20 calls reserved $0.913408 in
total and reported usage priced at $0.037058900 under the Standard rates
in `rates.json`. Every reservation has a recorded delivery. The journal
holds the exact request and raw response bodies, and the per-attempt
files hold the extracted text and Gym execution observations.
[OpenAI API pricing](https://developers.openai.com/api/docs/pricing)

## Retry grades and replay

`upstream.jsonl` and `grades.json` contain the frozen grades from Linux
x86-64 with the locked oracle and BenchCAD checkout pinned in `grades.json`.
To regenerate the grades, run `grade-retries` against that checkout and
compare both files. The offline replay reads the frozen grades and regenerates
the three files for the installed pin. The committed `replay/` holds
the 0.14.0 control. On 0.15.0 check the attempt and comparison digests
against the [native replay](../../../../.github/workflows/vision2code-arris-0.15.0-replay.yml).

```sh
V=tools/benchcad/vision2code.py
R=tests/fixtures/benchcad-vision2code/retries
W=.scratch/vision2code-retries
uv run --locked --offline python "$V" grade-retries \
  --upstream CHECKOUT --capture "$R" --out "$W/grades"
cmp "$W/grades/upstream.jsonl" "$R/upstream.jsonl"
cmp "$W/grades/grades.json" "$R/grades.json"
uv run --locked --offline python "$V" replay-retries --capture "$R" --out "$W/replay"
(cd "$W/replay" && printf '%s  attempts.jsonl\n' \
  1f33c96f706ed1d24cc600c3658f2d9b84b8eb39325cbee45f434593af584a04 | sha256sum -c -)
jq -e '.attempts_sha256 == "1f33c96f706ed1d24cc600c3658f2d9b84b8eb39325cbee45f434593af584a04"
  and .digest == "d6b873ad2f38a4ea805c94f73afc0bb20f2c63e6cd5c8a494011f69fdc5eaf7d"' \
  "$W/replay/comparison.json"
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

The branch replay at `9287a45c63f200c14468f44b64c959e9998a6068` reproduced
all three canonical files byte for byte on Ubuntu 24.04 x86-64 and
aarch64. The downloaded checksums match `replay/SHA256SUMS`. Both jobs
used four CPUs and workers, 5 s program and target deadlines and a 60 s
scoring deadline. Replay took 380.42 s on x86-64 and 230.71 s on aarch64.
[CI run](https://github.com/arris-labs/arris-gym/actions/runs/49894655397) ·
[x86-64 artifact](https://github.com/arris-labs/arris-gym/actions/runs/49894655397/artifacts/17043444960) ·
[aarch64 artifact](https://github.com/arris-labs/arris-gym/actions/runs/49894655397/artifacts/17045650348)

The local replay used arris 0.14.0, four workers, 5 s program and target
deadlines and a 60 s scoring deadline. It produced 317 attempts and retained
300 tasks at each budget. `replay/SHA256SUMS` records the file digests.
The comparison digest is
`40d4f238166db5012a5c7df3001a31c55604aefcd2beae52c43d0e4901c952a8`.

The upstream grader scored 14 retries and recorded three export errors.
All three are attempts 2–4 for matched Luna's `venturi_tube_002867_s20260505`
and report `ValueError: No pending wires present`. Gym refuses the bare
`cq.Workplane()` or the unsupported `cq.Plane` form earlier in each program.
The [first retry file](matched-gpt-6-luna-venturi_tube_002867_s20260505-2.json)
and the [frozen grades](upstream.jsonl) retain the programs' identities and
diagnostics.

Upstream scored five retries that Gym rejected. Gym refused
`Solid.makeLoft` on Luna's [phone stand](matched-gpt-6-luna-phone_stand_003541_s20260505-2.json),
wire-only `Workplane.val` or `Wire.makeCircle` on all three retries of
Luna's [venturi tube](matched-gpt-6-luna-venturi_tube_000483_s20260507-2.json),
and a self-crossing profile on Terra's [phone stand](expansion-gpt-6.1-terra-phone_stand_005044_s20260505-2.json).
The replay had zero Gym timeouts and carried the frozen upstream scoring
timeout for expansion Terra's `lobed_knob_004155_s20260505` through all
budgets. [Original timeout evidence](../expansion/README.md#grading-evidence)
