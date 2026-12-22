# Frozen CAD-Recode validation references

These 968 stems come from the original CAD-Recode validation split by
Danila Rukhovich, Elona Dupont, Dimitrios Mallis, Kseniya Cherenkova,
Anis Kacem and Djamila Aouada. All capture artefacts are CC-BY-NC-4.0.
[CAD-Recode paper](https://arxiv.org/abs/2412.14042) ·
[Pinned validation data](https://huggingface.co/datasets/filapro/cad-recode/tree/17d554bbc50a23de6cf6a742a3e0ed867f000153/val) ·
[Licence](https://creativecommons.org/licenses/by-nc/4.0/)

`manifest.json` joins every stem to its pinned C2 identity and names each
gzip-compressed payload by its uncompressed SHA-256. It records both
hashes for every STEP, including a DATA hash that matches C2. The
world-space meshes preserve triangle attribution to solid and face.
Each frozen little-endian float32 cloud has 256 rows in
`x, y, z, nx, ny, nz` order, with its seed and coordinate transform in the
manifest. All 968 exports, meshes and clouds are present.
[C2 evidence](../c2/cadrecode/README.md) ·
[ADR-0051](../../../docs/adr/0051-freeze-complete-cad-recode-references-and-seeded-clouds.md)

## Verified replay

All 968 stems have usable model inputs, and 771/968 have an admitted
target and an input. The other 197/968 have only an input. There are
0/968 target-only stems and 0/968 with neither. All 771 admitted targets
match the C2 material-piece count. Target failures are 166/968
`runtime` and 31/968 `arris_refusal`, with 0/968 timeouts. All 21
admitted disputed stems pass the independent measures (21/22 overall).
Stem `986` still fails the placement policy.
[Active pin report](../../../docs/reports/arris-0.15.0.md#compound-step-and-validation-replays) ·
[0.14.0 control and failure counts](../../../docs/reports/cadrecode-validation-references.md)

The independent local captures match byte for byte with zero
quarantines. Both read a local copy of the pinned `val` directory and
verify every program hash against C2 before execution. The manifest
SHA-256 is
`bf75c39d8991d3e3a45cdfe6c93b7cbbc2d05271b9cf4d371b8c556c3c3f0fbf`.

`local-profile.json` records the full replay and subset repeat times on
the 16 stems selected by the original timing profile. The canonical files
include the arris and NumPy versions. The local profile and each replay's
`diagnostics.json` also record Gym's version and corpus provenance.

| Evidence | SHA-256 |
| --- | --- |
| `replay/rows.jsonl` file | `c3e3a15b0c508ed559a306939ee75f6f557894ba59a1008675e7b7bc2b3bfcd8` |
| `replay/summary.json` file | `4f11ce34f3ad2fed266204d4e86b7fc90f3f498b1500148e17012f484c5dd6e6` |
| Canonical digest | `6d0efd88c6254a1aa1090f91bc42528ad838033e754be046c074c0bd661488c6` |

[Deadline calibration](../../../docs/adr/0052-calibrate-the-cad-recode-reference-replay-deadline.md) ·
[30 s timing probe](https://github.com/arris-labs/arris-gym/actions/runs/49136387064) ·
[10 s timing and full calibration](https://github.com/arris-labs/arris-gym/actions/runs/49141159404)

## Reproduce

From the repository root, capture into a scratch directory with the
locked oracle environment. Set `val_dir` to a local copy of the pinned
validation directory. The path below uses the default Hugging Face cache.

```sh
uv sync --locked --extra corpus
uv sync --locked --project tools/oracle --python /usr/bin/python3.12
val_dir="${HF_HUB_CACHE:-$HOME/.cache/huggingface/hub}/datasets--filapro--cad-recode/snapshots/17d554bbc50a23de6cf6a742a3e0ed867f000153/val"
uv run --locked --extra corpus python tools/cadrecode_references.py capture \
  --c2 tests/fixtures/c2/cadrecode --out .scratch/cadrecode-capture --program-dir "$val_dir"
```

Replay the frozen bundle offline using the locked main environment.
Replay requires explicit provenance on the manifest, cloud recipe, every
capture row and its payload metadata before applying any `--stem` selection.

```sh
uv sync --locked --extra corpus
bundle=tests/fixtures/cadrecode-references
out=.scratch/cadrecode-validation-replay
uv run --locked --offline --extra corpus python tools/cadrecode_references.py replay \
  --bundle "$bundle" --c2 tests/fixtures/c2/cadrecode --out "$out" --target-timeout 10
cmp "$bundle/replay/rows.jsonl" "$out/rows.jsonl"
cmp "$bundle/replay/summary.json" "$out/summary.json"
sha256sum "$bundle/manifest.json" "$out/rows.jsonl" "$out/summary.json"
```
