# CAD-Recode validation references

All 968 original validation stems have a usable model input. Gym admits
740/968 targets, all of which also have an input. The local, x86-64 CI
and aarch64 CI replays reproduce all 968 rows and their summary byte
for byte with one worker and a 10 s target deadline. There are no
unresolved hash discrepancies or replay timeouts.
[Frozen bundle](../../tests/fixtures/cadrecode-references/) ·
[Verified CI replay](https://github.com/arris-labs/arris-gym/actions/runs/49141159404)

The references and inputs are derived from CAD-Recode by Danila Rukhovich,
Elona Dupont, Dimitrios Mallis, Kseniya Cherenkova, Anis Kacem and Djamila
Aouada, from the `val` split at revision
`17d554bbc50a23de6cf6a742a3e0ed867f000153`. The derived artefacts retain
the corpus licence, CC-BY-NC-4.0.
[CAD-Recode paper](https://arxiv.org/abs/2412.14042) ·
[Pinned validation data](https://huggingface.co/datasets/filapro/cad-recode/tree/17d554bbc50a23de6cf6a742a3e0ed867f000153/val) ·
[Licence](https://creativecommons.org/licenses/by-nc/4.0/)

## Inputs and targets

The capture uses CadQuery 2.3.0 and Open CASCADE 7.9.3.0. All 968 oracle
executions, STEP exports, world-space meshes and clouds succeeded.
All full STEP hashes match the manifest, and all STEP DATA hashes
match the committed C2 oracle reports. The offline replay verifies
each frozen mesh and reproduces each cloud from its seed using NumPy
2.3.4. Every cloud is a little-endian float32 array of shape `(256, 6)`
with XYZ positions and XYZ normals. The manifest records its seed,
hash and transform between dimensionless cloud coordinates and world mm.
[Capture and sampling](../adr/0051-freeze-complete-cad-recode-references-and-seeded-clouds.md) ·
[C2 evidence](../../tests/fixtures/c2/cadrecode/)

| Reference solids | Stems | Usable inputs | Admitted targets | Targets withheld |
| --- | ---: | ---: | ---: | ---: |
| Single | 384 | 384 | 375 | 9 |
| Multiple | 584 | 584 | 365 | 219 |
| Total | 968 | 968 | 740 | 228 |

Both input and target are available on 740/968 stems, input only on
228/968, target only on 0/968 and neither on 0/968. All 740 admitted
targets match the C2 material-piece count. The check is unavailable on
the 228 failed targets.

The frozen C2 `cq` table on arris 0.14.0 has 918 agreements, 28
`arris_refusal` and 22 `occt_wrong` rows. The STEP path admits 719/918,
2/28 and 19/22 respectively. Among the 28 `Topology` refusals during STEP
read, 26 are also C2 refusal stems. The other two `Topology` refusals are
for stems `47` and `402`, which agree in C2. STEP admits C2 refusal
stems `337` and `662`.
[C2 fidelity table](../../tests/fixtures/c2/cadrecode/README.md#the-table) ·
[Open-loop regressions](../../tests/fixtures/regression/cadrecode-step-open-loops/)

## Target failures and disputed stems

All 228 target failures occur during STEP target admission. The canonical
rows preserve messages, native refusal kinds and entities. Counts below
use all 968 stems as the denominator.
[Target admission](../adr/0048-admit-verified-compound-step-targets.md) ·
[Contact regressions](../../tests/fixtures/regression/cadrecode-compound-contact/) ·
[Preservation regressions](../../tests/fixtures/regression/compound-target-kernel-failures/)

| Target status | Evidence | Stems out of 968 |
| --- | --- | ---: |
| `runtime` | Placement requires more than identity or pure translation | 160 |
| `runtime` | Solids touch | 6 |
| `runtime` | Combined body fails component centroid preservation | 29 |
| `runtime` | Combined body fails component volume preservation | 2 |
| `arris_refusal` | STEP `Topology` refusal | 28 |
| `arris_refusal` | `OpDegenerateError` in contact query | 2 |
| `arris_refusal` | `OpUnsupportedError` for cylinder/line contact query | 1 |
| `timeout` | Shared step and body worker deadline elapsed | 0 |

All 19 admitted disputed targets pass the independent volume, area,
centroid and bounds checks. This includes all 17 single-solid disputed
stems and two of five multi-solid disputed stems. On the other three
multi-solid stems, the measure check is unavailable because target
admission stops at component volume preservation (`380`), component
centroid preservation (`983`) or placement (`986`). The 946 other rows
have no dispute check.
[Measure agreement](../adr/0005-the-agreement-tolerance-is-set-from-a-calibration-set.md) ·
[Pinned verdicts](../../tests/fixtures/c2/cadrecode/verdicts.json)

## Replay verification

The 30 s probe at `46ac1b247a7a22b7826c53882aeaf84015a1fa87` covered the
16 slowest local stems. At the calibrated 10 s deadline, both CI timing
jobs again reproduced those exact rows before the full jobs started.
Each timing job checked 13 targets and recorded three `runtime` outcomes.
Stem `262` took the longest in every timing and full replay below. Both
full CI jobs ran from `e34a2da5446f2033f7bfb1d63f735c372d5ed9c5` with
arris 0.14.0. Standard CI passed on both architectures at each revision.
[Deadline decision](../adr/0052-calibrate-the-cad-recode-reference-replay-deadline.md) ·
[30 s probe](https://github.com/arris-labs/arris-gym/actions/runs/49136387064) ·
[10 s timing and full replay](https://github.com/arris-labs/arris-gym/actions/runs/49141159404) ·
[Probe standard CI](https://github.com/arris-labs/arris-gym/actions/runs/49136387018) ·
[Calibrated standard CI](https://github.com/arris-labs/arris-gym/actions/runs/49141159362)

| Replay | x86-64 slowest target | aarch64 slowest target | x86-64 CI wall time | aarch64 CI wall time |
| --- | ---: | ---: | ---: | ---: |
| 30 s timing probe | 3.350 s | 3.271 s | 26.22 s | 25.02 s |
| 10 s timing check | 2.414 s | 3.277 s | 20.58 s | 25.30 s |
| 10 s full CI replay | 3.201 s | 3.274 s | 246.24 s | 204.42 s |

The local 10 s replay also reproduced both local 5 s replays. The
canonical digest is computed from the summary data including the
rows' SHA-256. Elapsed times and machine data are in the CI artifacts.

| Evidence | SHA-256 |
| --- | --- |
| Frozen capture manifest | `bf75c39d8991d3e3a45cdfe6c93b7cbbc2d05271b9cf4d371b8c556c3c3f0fbf` |
| `rows.jsonl` file | `a3b7f3291d12d5c1e305ed3d204a4ec86f6df53183ebb1f8199754b0c7efe824` |
| `summary.json` file | `78909f6dde9b52dfbbe9394875f0df8232ee2eba6ea3f7440c65f904d60a99c8` |
| Canonical digest | `7a01d6be5b32aef9387cb06852e1ecd0566bf4c9d7c09998ace12c247ad28403` |

## Reproduce

From the repository root, sync the locked replay environment once.
Run the offline replay from the committed capture and C2 evidence,
then compare both files with the local pin.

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

To regenerate the capture, point `--program-dir` at a local copy of the
pinned `val` directory. The capture verifies the program hashes against
C2 before executing them in the locked oracle environment.
[Capture command](../../tests/fixtures/cadrecode-references/README.md#reproduce)
