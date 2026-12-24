# CAD-Recode validation references

This report records the arris 0.14.0 control. Use revision `ada6f984`
for its locked environment and fixtures. On the [arris 0.15.0 replay](arris-0.15.0.md#cad-recode-reference-targets),
771 of 968 targets pass admission.

All 968 original validation stems have a usable model input. Gym admits
740/968 targets, all of which also have an input. The local, x86-64 CI
and aarch64 CI replays reproduce all 968 canonical rows and their summary
byte for byte with one worker and a 10 s target deadline. There are zero
unresolved hash discrepancies and zero replay timeouts.
[Frozen bundle](../../tests/fixtures/cadrecode-references/) ·
[Cross-architecture verification](https://github.com/arris-labs/arris-gym/actions/runs/49155622461) ·
[Deadline calibration](../adr/0052-calibrate-the-cad-recode-reference-replay-deadline.md)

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
Stem `262` took the longest in the calibration runs below. Both full
calibration jobs at `e34a2da5446f2033f7bfb1d63f735c372d5ed9c5`
reproduced the original rows and summary with arris 0.14.0. Standard CI
passed on both architectures at each calibration revision.
[Deadline decision](../adr/0052-calibrate-the-cad-recode-reference-replay-deadline.md) ·
[30 s probe](https://github.com/arris-labs/arris-gym/actions/runs/49136387064) ·
[10 s timing and full calibration](https://github.com/arris-labs/arris-gym/actions/runs/49141159404) ·
[Probe standard CI](https://github.com/arris-labs/arris-gym/actions/runs/49136387018) ·
[Calibrated standard CI](https://github.com/arris-labs/arris-gym/actions/runs/49141159362)

| Replay | x86-64 slowest target | aarch64 slowest target | x86-64 CI wall time | aarch64 CI wall time |
| --- | ---: | ---: | ---: | ---: |
| 30 s timing probe | 3.350 s | 3.271 s | 26.22 s | 25.02 s |
| 10 s timing check | 2.414 s | 3.277 s | 20.58 s | 25.30 s |
| 10 s full CI replay | 3.201 s | 3.274 s | 246.24 s | 204.42 s |

The pinned 10 s replay and the local 5 s rerun produce byte-identical
rows and summaries. They reproduce all 968 rows from the original two
local 5 s replays and both full CI calibration jobs after omitting Gym's
version and recalculating the hashes. The canonical digest covers the
summary data, including the rows' SHA-256 and the arris and NumPy
versions. Elapsed times, machine data and Gym's version are recorded
in `diagnostics.json`.
[Digest version policy](../adr/0011-a-target-is-the-oracles-step-read-in-a-step-worker-and-committed.md)

Both [verification jobs](https://github.com/arris-labs/arris-gym/actions/runs/49155622461)
at `fa43c22491fabd7ccd1ee27862a4556d7331faeb` reproduced the files below
byte for byte. Stem 262 was slowest in both full replays, taking 3.130 s
on x86-64 and 3.280 s on aarch64. The full runs took 241.43 s and
201.85 s respectively.

The [final replay](https://github.com/arris-labs/arris-gym/actions/runs/49160853135)
at `458a4e8f1e51398b5f75ca15531d398ba2b1f601` again matched both files
on both architectures. [Standard CI](https://github.com/arris-labs/arris-gym/actions/runs/49160852671)
passed at the same revision. The live oracle controls run on x86-64
with Ubuntu 24.04's system Python. The frozen replay uses neither
CadQuery nor OCP on either architecture.

| Evidence | SHA-256 |
| --- | --- |
| Frozen capture manifest | `bf75c39d8991d3e3a45cdfe6c93b7cbbc2d05271b9cf4d371b8c556c3c3f0fbf` |
| `rows.jsonl` file | `5e910a724b7f30e2e7dc0ca19aea0787d60f7d964a50d69f2ea9c03e1fdeda10` |
| `summary.json` file | `40d893fe63f0e924fcd94ff145b43804e4abd3e041cbf8776fed6bb3f2a4369e` |
| Canonical digest | `05a7066483536f6b214f88ca2c3f575d7da2d6cfe7a16632e55bfe735b8675a6` |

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
