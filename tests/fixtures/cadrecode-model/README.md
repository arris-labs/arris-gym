# CAD-Recode validation predictions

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

Sync the locked oracle environment with system CPython 3.12. Capture a
slice by repeating `--stem`, or omit the option to capture the full
validated prediction manifest.

```sh
uv sync --locked --project tools/oracle --python /usr/bin/python3.12
uv run --locked --offline python tools/cadrecode_model.py mesh \
  --bundle tests/fixtures/cadrecode-references --c2 tests/fixtures/c2/cadrecode \
  --predictions tests/fixtures/cadrecode-model/predictions \
  --out .scratch/cadrecode-model-mesh --stem 103 --stem 900
```

The mesh manifest records the reference and prediction manifest hashes,
oracle worker and lock hashes, and the CAD-Recode mesh grade recipe.
Each selected stem retains its attributed cloud and program identities,
the oracle's checked program outcome if attempted, and the mesh outcome.
Successful meshes are gzip files named for their uncompressed SHA-256.
Offline grading uses these files and the complete reference mesh with
Manifold 3.1.1 from the locked development environment. The two metrics
and their missing prerequisites are specified in
[ADR-0053](../../../docs/adr/0053-grade-cad-recode-predictions-in-the-reference-frame.md).

## Offline comparative replay

The frozen directory must contain the complete `predictions/` and
`meshes/` captures. The following command verifies their identities and
payloads and grades two selected stems using the locked Gym environment.
Omit `--stem` to grade every validation stem.

```sh
uv run --locked --offline python tools/cadrecode_model.py replay \
  --bundle tests/fixtures/cadrecode-references --c2 tests/fixtures/c2/cadrecode \
  --frozen tests/fixtures/cadrecode-model --out .scratch/cadrecode-model-replay \
  --target-timeout 10 --stem 103 --stem 900
```

`rows.jsonl` contains the attributed records in stem order. `summary.json`
includes the hashes of the frozen manifests and canonical rows, the stage
counts, overlapping failures and paired measures. Diagnostics keep the
native Gym messages, per-stem stage timings, versions and replay settings.
The [offline replay tests](../../test_cadrecode_model_replay.py) exercise
selection order, full-input verification and the four-row accounting
fixture.
