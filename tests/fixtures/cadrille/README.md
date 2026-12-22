# Cadrille validation rescoring

[Generated report](../../../docs/reports/cadrille-validation-rescoring.md) ·
[Native x86-64 and aarch64 replay](https://github.com/arris-labs/arris-gym/actions/runs/50216913440)

The Cadrille SFT and RL checkpoint evidence in this directory is derived
from weights by Maksim Kolodiazhnyi et al., licensed CC-BY-NC-4.0.
The validation cloud and scoring frames are defined by ADR-0058.
[SFT checkpoint](https://huggingface.co/maksimko123/cadrille/tree/2f422d1169e4362e2288b0e0f54bb3a2b504e0f9) ·
[RL checkpoint](https://huggingface.co/maksimko123/cadrille-rl/tree/712489b5890a0ce81b18cf441e14b2ed2eadc02a) ·
[ADR-0058](../../../docs/adr/0058-freeze-cadrille-clouds-and-grade-in-the-reference-frame.md)

## Local CUDA decoder

The locked inference environment runs on Linux x86-64 with CPython 3.12.3.
The probe ran on one NVIDIA GeForce RTX 5090 (32,607 MiB, driver 595.99.02)
with Torch 2.7.1+cu128, torchvision 0.22.1+cu128, Transformers 4.50.3,
safetensors 0.4.5, tokenizers 0.21.0, Hugging Face Hub 0.27.0, and Pillow
11.3.0. The worker uses one sequence at a time, eager attention, a
float32 Fourier point projection, a bfloat16 Qwen2-VL decoder and
deterministic Torch algorithms. It replaces the 256 leading point
placeholders with projected XYZ embeddings. The generation config
uses greedy decoding with one beam, the KV cache, EOS IDs 151645 and
151643, and a 768-token ceiling. It disables generation defaults from
the checkpoints, which set top-k-one sampling. The remaining reply
text comes from the generated IDs after the prompt prefix, with special
tokens skipped and tokenization-space cleanup disabled.
[Lock](../../../tools/cadrille_inference/uv.lock) ·
[Decoder](../../../tools/cadrille_inference/worker.py) ·
[Pinned Cadrille inference](https://github.com/col14m/cadrille/blob/07f396735f8a225f3a0ecae27caab0791f5244c0/test.py)

From the repository root, choose an asset directory outside the clone.
The fetch reads the exact model and processor revisions and checks every
file against the committed SHA-256 pins. `--verify` checks the same pins
locally without CUDA. A decoder process rechecks its checkpoint and
processor before loading them. [Asset pins](../../../tools/cadrille_inference/settings.json)

```sh
ASSETS="$HOME/.cache/arris-cadrille"
uv sync --locked --project tools/cadrille_inference --python /usr/bin/python3.12
uv run --locked --offline --project tools/cadrille_inference \
  python tools/cadrille_inference/worker.py --assets "$ASSETS" --fetch
uv run --locked --offline --project tools/cadrille_inference \
  python tools/cadrille_inference/worker.py --assets "$ASSETS" --verify
for checkpoint in cadrille cadrille-rl; do
  uv run --locked --offline --project tools/cadrille_inference \
    python tools/cadrille_inference/worker.py --assets "$ASSETS" \
    --checkpoint "$checkpoint" --probe
done
```

With a checkpoint selected and no mode flag, the worker prints `ready`
after loading and stays resident for a stream of clouds. Each cloud
is one base64 line encoding 256 little-endian float32 XYZ positions
(3,072 bytes). Each reply is one JSON line with base64 UTF-8 `raw`,
`token_count` and `finish_reason` (`stop` or `length`), or an `error`
message. Token counts exclude the prompt and include a generated EOS.
The worker returns program text for downstream sandbox execution.

## Validation capture

Run the local capture from the repository root with the verified assets.
Start with stem 0, then omit `--stem 0` to capture the remaining stems.

```sh
uv run --locked --offline python tools/cadrille.py capture --stem 0 \
  --bundle tests/fixtures/cadrecode-references --c2 tests/fixtures/c2/cadrecode \
  --frozen tests/fixtures/cadrille --assets "$ASSETS"
```

Capture verifies the C2 and reference evidence and regenerates the
shared clouds before dispatch. The cloud manifest binds every stem's
reference mesh, seed, transform and cloud payload hash to the recipe.
The prediction manifest binds the cloud manifest, checkpoint and
processor revisions, and the exact bytes of `settings.json`,
`worker.py` and `uv.lock` by SHA-256. A complete capture has one
prediction record per checkpoint and stem.

The worker's original reply and decoded UTF-8 bytes stay in the
prediction record. A reply finished at the token ceiling is
`truncated`. A completed reply containing only whitespace is
`empty`. A completed nonempty reply supplies the exact program bytes.
Capture syncs the reservation to disk before giving the worker the
cloud, then replaces it atomically with the outcome. A reservation
left during an interruption becomes `interrupted` on resume and
still consumes its one attempt. Repeating a completed capture leaves
its evidence byte-identical.
[Recording fake decoder](capture/)

The frozen capture contains 968 cloud pairs. For each stem, both prediction
records name the same cloud SHA-256 from the cloud manifest and each has one
attempt. The initial stem 0 capture was followed by the full capture. A server
restart interrupted the run between dispatches. Resuming added the final 167
RL records and preserved the SHA-256 of every previously written file.
A second resume preserved all 2,906 cloud and prediction files byte for byte.

| Checkpoint | Attempts | Completed with program | Truncated stems |
| --- | ---: | ---: | --- |
| SFT | 968 | 966 | [504](predictions/cadrille/504.json), [958](predictions/cadrille/958.json) |
| RL | 968 | 967 | [139](predictions/cadrille-rl/139.json) |

## Prediction mesh capture

Sync the isolated oracle environment and freeze the mesh evidence from
the repository root. Add `--stem 0` for the two checkpoint records after
the initial stem 0 capture.

```sh
uv sync --locked --project tools/oracle --python /usr/bin/python3.12
uv run --locked --offline python tools/cadrille.py mesh \
  --bundle tests/fixtures/cadrecode-references --c2 tests/fixtures/c2/cadrecode \
  --frozen tests/fixtures/cadrille
```

The command regenerates and checks the shared clouds, verifies every
stored prediction and requires both terminal prediction records for each
requested stem before starting an oracle worker. The default 30 s
program deadline can be set with `--timeout`. The mesh manifest pins
that deadline, the oracle worker and lock, and the reference and prediction
manifests. Each mesh record binds the checkpoint, stem, prediction record
hash and program hash when a program exists. Payload paths are relative to
`meshes/<checkpoint>/` and their hashes cover the uncompressed mesh.

Each extracted program goes to a fresh oracle worker. A terminal capture
failure carries its status and has no oracle outcome. The command verifies
and reuses saved mesh records on resume. SIGINT and SIGTERM stop further
dispatch after the active bounded job finishes and the worker channel
closes. [Mesh tests](../../test_cadrille_mesh.py)

All 1,936 prediction records have a mesh outcome. CadQuery 2.3.0 with
OCP 7.9.3.0 saved 1,715 mesh payloads, including 19 from invalid shapes.
The mesh-grade rules handle validity separately. The oracle returned zero
timeouts and zero crashes.

| Checkpoint | Oracle OK | Invalid | Runtime | Syntax | No result | Truncated before oracle |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SFT | 753 | 98 | 113 | 1 | 1 | 2 |
| RL | 948 | 10 | 7 | 2 | 0 | 1 |

Five valid SFT outcomes report a face without triangulation, at stems
[253](predictions/cadrille/253.json), [296](predictions/cadrille/296.json),
[482](predictions/cadrille/482.json), [564](predictions/cadrille/564.json)
and [941](predictions/cadrille/941.json). Another 89 tessellation failures
occurred on invalid shapes. The frozen mesh manifest stores the original
messages alongside each outcome. The original prediction mesh fixture has
the same missing-triangulation outcome on six valid shapes. The oracle
test covers independent validity and tessellation results.
[Original mesh manifest](../cadrecode-model/meshes/manifest.json) ·
[Oracle test](../../test_cadrecode_model_mesh.py)

| Manifest | SHA-256 |
| --- | --- |
| [Clouds](clouds/manifest.json) | `244ce4904c54c643cccffb34a67e8a68ee46d60bc975b64110d86a546f8fa986` |
| [Predictions](predictions/manifest.json) | `192844879a246dec98c4ea8ee27ad71746457c163199a00b2139089bf1b233e3` |
| [Meshes](meshes/manifest.json) | `35216e2e8e73bc96d0879bb0d115d00fbba64b843ef43c1e40a3d2bd680b0e48` |

## Offline replay

Prepare the Cadrille replay environment on Linux with a C++ compiler,
CMake and Ninja. Setup uses the root lock and builds Manifold 3.1.1 from
its pinned source with floating-point contraction disabled. The replay
uses the prepared environment offline.

```sh
export UV_PROJECT_ENVIRONMENT=.scratch/cadrille-replay-venv
tools/setup_cadrille_replay.sh
uv run --offline --no-sync python tools/cadrille.py replay \
  --bundle tests/fixtures/cadrecode-references --c2 tests/fixtures/c2/cadrecode \
  --frozen tests/fixtures/cadrille --workers 1 --out .scratch/cadrille-replay
```

Repeat `--stem STEM` to grade a subset from the full capture. Both
checkpoints and every stem's evidence are checked before grading. The
defaults are 10 s for target admission, 10 s for program execution, 5 s for
alignment and 30 s for scoring. The corresponding options are
`--target-timeout`, `--program-timeout`, `--alignment-timeout` and
`--score-timeout`. Replay uses the frozen oracle outcomes and runs the
Gym stages locally. [Deadline calibration](../../../docs/adr/0059-calibrate-the-cadrille-replay-deadlines.md)

`rows.jsonl` is ordered by checkpoint then stem. Each row gives the
Cadrille cloud and captured prediction hash, oracle outcome, mesh
grade and Gym grade. `summary.json` pins the inputs and row file and
contains the canonical digest, the counts under `checkpoints` and the
shared IoU success transitions under `paired_iou`. Successful zero IoU
counts toward a transition. The summary counts missing and failed
Chamfer separately from observed distances.

Generate the validation report with `tools/cadrille.py report --out FILE`.
Pass `--replay DIR` to check newly generated rows and summary against the
pinned summary before rendering.
[Report and regeneration commands](../../../docs/reports/cadrille-validation-rescoring.md#reproduce)

`diagnostics.json` records the run settings, dependency versions, machine,
wall time and native Gym messages. Read per-stage times at
`jobs[checkpoint][stem]["stage_seconds"]`. The stage keys are `target`,
`program`, `alignment`, `score` and `mesh_grade`. Each timed stage has
a value in seconds. Timings and worker count stay outside the canonical
files.
[Replay controls](replay/)

Two local x86-64 replays in fresh directories used a 5 s program deadline
and produced byte-identical canonical files with one worker and zero
timeouts. They took 2,003.524 s and 1,983.717 s. The step 6 gate
overlapped the first run. Across both runs the slowest target admission,
program execution, alignment and score took 2.267 s, 2.458 s, 0.721 s
and 3.277 s, respectively.

The historical arris 0.14.0 profile records each checkpoint's four slowest stems per
timed stage in each run, ranked by descending duration and ascending
numeric stem for ties. It includes the available stage times for stem
262 in both runs. The 32 selected stems form the union of the ranked
stems and 262. The native timing jobs also check stems 230, 310, 625,
723, 759 and 813 from the first full replay.

| Replay evidence | SHA-256 |
| --- | --- |
| [Canonical rows](replay/rows.jsonl) | `a0ebaa3425da5782c8907249e6005bffde14fb1bc6272247554e3043bd695b7f` |
| [Canonical summary](replay/summary.json) | `b446f858004569f234f7b0daafe3e3f4c494582046a6ff8eb7b80fdcdaa27e72` |
| [Local profile](local-profile.json) | `f2bbcf55f64ffc67f826d441e02e2262629d04673b124a4988ada3789f61dbc7` |
| Replay digest | `880975bfd6067c5d79998c1b00a2ea4d14967a9485c36cbb7129bd0ea72f8184` |

The active arris 0.15.0 replay preserves all 968 stems per checkpoint.
Both checkpoints admit 771 targets, including 21 disputed admissions.
Each retains one native scoring failure on stem `239`.
[Pin report](../../../docs/reports/arris-0.15.0.md#compound-step-and-validation-replays)

The arris 0.14.0 control preserved all 968 stems per checkpoint, including 228
failed target admissions. Each checkpoint admitted 740 targets, including
19 disputed admissions. Gym scoring returned 41 SFT and 45 RL
`arris.MeshFaceError` outcomes for crossing polygon segments. The
canonical rows retain the native diagnostics and rewards.
[Existing reduced scoring fixtures](../regression/cadrecode-prediction-score/)

The oracle accepted SFT stem 296, while Gym's checker reported
self-intersecting loops. SFT stem 779 also passed the oracle, while Gym
reported an internal face arrangement error. Both reduced cases require
agreement with the oracle in strict xfails.
[Stem 296 reduction](../regression/cadrille-sft-296-sketch-union/) ·
[Stem 779 reduction](../regression/cadrille-sft-779-curved-cutout/)

SFT stems 5 and 887 and RL stem 627 reproduce known kernel refusal classes
on otherwise valid oracle outcomes. Their frozen rows carry the original
messages.
[Dangling section edge](../regression/cq-keyway-tangent-to-bore-chamfer-rim/) ·
[Missing arrangement region](../regression/cq-chamfers-overlap-on-a-face/) ·
[Plane and line intersection](../regression/cq-polygon-on-slab-fuse/)

## Synthetic cloud probe

The program-independent probe uses 256 positions on four 8 by 8 XY
grids at four Z offsets. The float32 cloud SHA-256 is
`589291d157893b8b75c39a8e5fc091d0a205970cb50c1a3945cfcf672ddc6def`.
Both arms receive 279 prompt IDs with an all-ones attention mask. The
first 256 IDs are 151643, followed by the processor's Qwen chat
template for the user message `Generate cadquery code` and the
assistant generation marker. The processor revision is
`1860c46f12b7449d0f5b426a7474ab715342bc65`.
The prompt ID SHA-256 is
`8b7adc808ea6c1595bff223b4b583cefdd54888dc1e8ba216c17954e56c0af44`.
Token ID digests encode each ID as a little-endian unsigned
32-bit integer in sequence order.
[Processor source](https://huggingface.co/Qwen/Qwen2-VL-2B-Instruct/tree/1860c46f12b7449d0f5b426a7474ab715342bc65)

| Checkpoint | Generated IDs | Final ID | Generated ID SHA-256 | Reply UTF-8 SHA-256 |
| --- | ---: | ---: | --- | --- |
| SFT | 508 | 151645 | `a308b8f97447b456f604db13c1fcfb0d338dcc890b782f32ee0c599909e54b79` | `98ede57d9fb07638795a2340039f66e1651863b68e46d3d10b93063040cfcff1` |
| RL | 269 | 151645 | `abe5295fb083529ceb02ee7c6f45dfeff2a2f37fc2422116bb510982f1739746` | `d9ed6710d1b8e5d94afe9a6e73f9067f6ae5726942730c6816ce424612231a1c` |

Both arms reached EOS. The two decodes in each process gave identical
generated IDs and reply bytes. A new process for each arm reproduced
the same reply through the stream. SFT loaded in 3.325 s
after asset verification and took 8.876 s and 8.554 s to decode.
RL loaded in 3.292 s and took 4.807 s and 4.507 s to decode. These
timings describe the local probe. The evidence supports the local
single-item configuration on the stated GPU.
