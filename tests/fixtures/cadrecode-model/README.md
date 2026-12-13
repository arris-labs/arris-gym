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
