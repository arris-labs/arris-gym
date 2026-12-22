# CAD-Recode validation model replay

[Comparative report and regeneration command](../../../docs/reports/cadrecode-validation-model-rescoring.md)

The [frozen validation inputs](../cadrecode-references/README.md) use the
world transform and seeded clouds from ADR-0051. The original model and the
validation data are by Danila Rukhovich, Elona Dupont, Dimitrios Mallis,
Kseniya Cherenkova, Anis Kacem and Djamila Aouada under CC-BY-NC-4.0.
[Paper](https://arxiv.org/abs/2412.14042) ·
[Source pins and attribution](../../../PROVENANCE.md#benchmark-inputs-and-scorers) ·
[Licence](https://creativecommons.org/licenses/by-nc/4.0/)

## Local capture

From the repository root on x86-64 Linux, use CPython 3.12.3 and a CUDA
12.8-capable NVIDIA driver. Sync the locked decoder and download and verify
the pinned weights, configuration and tokenizer in `.scratch/`.

```sh
uv sync --locked --project tools/cadrecode_inference --python /usr/bin/python3.12
uv run --locked --project tools/cadrecode_inference python tools/cadrecode_inference/worker.py \
  --fetch --assets .scratch/cadrecode-model-assets
uv run --locked python tools/cadrecode_model.py capture \
  --bundle tests/fixtures/cadrecode-references --c2 tests/fixtures/c2/cadrecode \
  --out .scratch/cadrecode-model-smoke --stem 0
```

Repeat `--stem` to select distinct stems, or omit it to capture all
validation inputs. The command verifies all clouds before selection and
verifies existing records before making new attempts. The output's
`manifest.json` stores the complete decoder response and extracted UTF-8
program as base64 with independent SHA-256 hashes. A missing end marker
records truncation. An empty program or malformed reply preserves the raw
bytes with the corresponding failure status. An interrupted attempt is
finalized on resume and retains its attempt count. Capture uses the original
checkpoint, 256 point slots followed by `<|im_start|>`, greedy decoding with
a 768-token ceiling and `<|endoftext|>` as the terminator. Torch is seeded
with 42 and uses deterministic eager attention on CUDA.
[Inference settings](../../../tools/cadrecode_inference/settings.json) ·
[Locked environment](../../../tools/cadrecode_inference/uv.lock)

### One-cloud proof

Stem `0` produced one `ok` capture and 627 program bytes on an NVIDIA GeForce
RTX 5090 with driver `595.99.02`, PyTorch `2.7.1+cu128` and Transformers
`4.47.1`. Repeating capture against the same manifest preserves its bytes.

| Stem 0 evidence | SHA-256 |
| --- | --- |
| ADR-0051 cloud | `fac59b121945f7c49e3ef299566ea72b0068ebf1fec5af2b5963c5e951b6efa0` |
| Raw response | `b4501f26ef76d30b35796886999494efe8cbdf46cfb43e65c6ef461bc7840e9e` |
| Extracted program | `4acc1413a281c09af503a67441c0a73e845d894fc134540007b0a2b62dc880a5` |
| Capture manifest | `3afff26e0696ca7e3e64cb38f1c1d6a2757073b401c6cfc04e865d57824ea540` |

The [offline capture tests](../../test_cadrecode_model.py) cover multiple
selected stems, corrupt unselected inputs, resumed attempts, response
failures and arbitrary response text. The
[metric controls](metric-controls.json) give hand-computed cases for ADR-0053.

## Full validation capture

The [frozen manifest](predictions/manifest.json) contains 968 terminal
records with one attempt each. It preserves 868 extracted programs and
100 truncated responses. Each truncated response retains its raw bytes.
The full capture resumed from the verified stem `0` proof on the same
RTX 5090 setup and made one attempt for each of the other 967 stems.

| Capture evidence | SHA-256 |
| --- | --- |
| [Prediction manifest](predictions/manifest.json) | `7fabc040adbbdd3049b02893a88e060d173b831ad803058abf94b556b840aebf` |
| [Reference manifest](../cadrecode-references/manifest.json) | `bf75c39d8991d3e3a45cdfe6c93b7cbbc2d05271b9cf4d371b8c556c3c3f0fbf` |
| [Inference settings](../../../tools/cadrecode_inference/settings.json) | `a67a2de78fdfed7172ae2ac3f0725177e232e98bd6736a2d9e992bbfca4ac816` |
| [Inference lock](../../../tools/cadrecode_inference/uv.lock) | `26272504afec339fe6b3d70d09c4fb15790a6cc799fa495e6823e758b4587576` |
| [Decoder worker](../../../tools/cadrecode_inference/worker.py) | `8dfe89a8d05ab12c9f864b45beaae91f416ba0e7c205ebbe2fab5fb28de11d1b` |

After the local capture setup above, reproduce the full capture by
seeding a fresh output directory with the one-cloud manifest and
omitting `--stem`.

```sh
capture_out=$(mktemp -d .scratch/cadrecode-model-capture.XXXXXX)
cp .scratch/cadrecode-model-smoke/manifest.json "$capture_out/manifest.json"
uv run --locked python tools/cadrecode_model.py capture \
  --bundle tests/fixtures/cadrecode-references --c2 tests/fixtures/c2/cadrecode \
  --out "$capture_out"
sha256sum "$capture_out/manifest.json"
```

Verify the committed capture offline with the locked Gym environment.
With all 968 attempts present, capture verifies the pins, every cloud
and each extraction from its stored response, then exits without starting
the inference worker or changing the manifest.

```sh
uv run --locked --offline python tools/cadrecode_model.py capture \
  --bundle tests/fixtures/cadrecode-references --c2 tests/fixtures/c2/cadrecode \
  --out tests/fixtures/cadrecode-model/predictions
sha256sum tests/fixtures/cadrecode-model/predictions/manifest.json
```

## Prediction mesh capture

Sync the locked oracle environment with system CPython 3.12. Capture the
full prediction manifest into a fresh output directory. Repeat `--stem`
to capture a slice.

```sh
uv sync --locked --project tools/oracle --python /usr/bin/python3.12
uv run --locked --offline python tools/cadrecode_model.py mesh \
  --bundle tests/fixtures/cadrecode-references --c2 tests/fixtures/c2/cadrecode \
  --predictions tests/fixtures/cadrecode-model/predictions \
  --out .scratch/cadrecode-model-mesh
sha256sum .scratch/cadrecode-model-mesh/manifest.json
```

The mesh manifest records the reference and prediction manifest hashes,
oracle worker and lock hashes, and the CAD-Recode mesh grade recipe.
Each selected stem retains its attributed cloud and program identities,
the oracle's checked program outcome if attempted, and the mesh outcome.
Successful meshes are gzip files named for their uncompressed SHA-256.
The [frozen manifest](meshes/manifest.json) has 968 mesh records with
214 complete prediction meshes. The oracle reported zero worker crashes
and zero timeouts at its 30 s program deadline.
Offline grading uses these files and the complete reference mesh with
Manifold 3.1.1 from the locked development environment. The two metrics
and their missing prerequisites are specified in
[ADR-0053](../../../docs/adr/0053-grade-cad-recode-predictions-in-the-reference-frame.md).
The v2 mesh grade reduces the Boolean meshes to exact signed volumes
before rounding IoU. The frozen mesh capture carries the original
recipe pin and the Chamfer draws use its seed domain.
[ADR-0054](../../../docs/adr/0054-reduce-cad-recode-mesh-volumes-exactly.md)

## Offline comparative replay

The frozen directory contains the complete `predictions/` and
`meshes/` captures. The command verifies their identities and payloads
and grades every validation stem using the locked Gym environment.
Repeat `--stem` for a slice.

```sh
uv run --locked --offline python tools/cadrecode_model.py replay \
  --bundle tests/fixtures/cadrecode-references --c2 tests/fixtures/c2/cadrecode \
  --frozen tests/fixtures/cadrecode-model --out .scratch/cadrecode-model-replay \
  --workers 1 --target-timeout 10 --program-timeout 5 --alignment-timeout 5 \
  --score-timeout 30
cmp .scratch/cadrecode-model-replay/rows.jsonl tests/fixtures/cadrecode-model/replay/rows.jsonl
cmp .scratch/cadrecode-model-replay/summary.json tests/fixtures/cadrecode-model/replay/summary.json
```

`rows.jsonl` contains the attributed records in stem order. `summary.json`
includes the hashes of the frozen manifests and canonical rows, the stage
counts, overlapping failures and paired measures. Diagnostics keep the
native Gym messages, per-stem stage timings, versions and replay settings.
The [offline replay tests](../../test_cadrecode_model_replay.py) exercise
selection order, full-input verification and the four-row accounting
fixture.

### Local replay pins

The arris 0.15.0 replay has 771 admitted targets and 28 paired IoUs.
Stems 26, 297 and 954 now complete scoring, and no attempt that reaches
scoring returns a failure. The table below describes the active replay.
[Pin report](../../../docs/reports/arris-0.15.0.md#compound-step-and-validation-replays)

| Replay evidence | SHA-256 |
| --- | --- |
| [Mesh manifest](meshes/manifest.json) | `c889f7d0003b19c8a172742fea93a4d60162b9bba757bbbab1fb4f93ccfea146` |
| [Canonical rows](replay/rows.jsonl) | `4f64a6c71c201780de8e408588b5890754bdbbc21ceff28aec59e4098aea9284` |
| [Canonical summary](replay/summary.json) | `4e4fb611fe50e8558bd283fce02b8698c550f90f308a7743b0e67a008634050c` |
| Replay digest | `5dbe17e728eccd4eb7b554665cfd9a1cd89c800a9ed05f5090f7472b43bf903e` |

### arris 0.14.0 control

Two local x86-64 replays on arris 0.14.0 produced identical canonical rows
and summary bytes with one worker and zero crashes or timeouts. They used
deadlines of 10 s for targets, 5 s for programs and alignment, and 30 s
for scoring. The reference fields and admission flags in all 968 rows
reproduce the [milestone 1 rows](../cadrecode-references/replay/rows.jsonl)
byte for byte. Of 968 usable inputs, 740 targets were admitted and 228
failed, including the disputed stems 380, 983 and 986. The other 19
disputed targets passed admission and their independent checks.

The [local profile](local-profile.json) gives both wall times, stage
totals and the four slowest stems per stage ranked by the longer of
their two measurements. Stem 262 was slowest at target admission
in both runs, taking 2.162 s and 2.204 s.

Mesh IoU succeeded on 139 stems and Gym IoU succeeded on 25, all
shared with the mesh grader. The three largest paired gaps, on 750,
215 and 739, are on the sampled Gym route. The largest gap on
the exact Gym route is 0.000098, on 912. Stems 26, 297 and 954 reached
Gym scoring and returned native `arris.MeshFaceError` diagnostics for
crossing polygon segments. Each retains its diagnostic and reward in
the canonical row. A seven-stem offline probe reproduced the rows for
262, the three sampled pairs and the three tessellation failures.
The [reduced prediction bodies](../regression/cadrecode-prediction-score/)
also reproduce tessellation failures when scored against themselves in
the prediction frame.

The oracle returned typed allocation errors on 268, 579 and 831.
A separate mesh capture reproduced all three rows. Gym rejected these
programs at sketch construction, reporting crossing loops on 268 and
579 and free edges that do not form one closed loop on 831.

### Native CI replay

At `df4b873b`, both Ubuntu 24.04 runners reproduced the 16 profiled rows
including 262 and then all 968 canonical rows and the summary above byte
for byte. Every timing and full replay job reported zero timeouts. Each
job uploaded machine diagnostics and per-stem timing measurements.
[Calibration](../../../docs/adr/0055-calibrate-the-cad-recode-model-replay-deadlines.md) ·
[CI run](https://github.com/arris-labs/arris-gym/actions/runs/49395952494)

The verification replay at `03acfece` matched the same canonical files
on both architectures with zero timeouts. Its artifacts also regenerate the
[comparison report](../../../docs/reports/cadrecode-validation-model-rescoring.md)
byte for byte. [Verification replay](https://github.com/arris-labs/arris-gym/actions/runs/49412829846)
