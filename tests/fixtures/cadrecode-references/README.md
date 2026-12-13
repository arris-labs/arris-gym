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

## Local profile

The one-worker x86-64 profile at the 5 s default produced 968/968 usable
inputs and 740/968 admitted targets. The same 740 stems have both,
and 0/968 have neither. The target reader returned 197/968 `runtime`,
31/968 `arris_refusal` and 0/968 timeouts. All 19 disputed checked
bodies passed ADR-0005 (19/22 overall). Volume preservation, centroid
preservation and a non-translation placement stopped stems 380, 983 and
986 before the disputed measure check.
[Target admission](../../../docs/adr/0048-admit-verified-compound-step-targets.md) ·
[Measure agreement](../../../docs/adr/0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)

The 197 runtime rows comprise 160 placement exclusions, six touching
exclusions, 29 component centroid failures and two component volume
failures. The 31 native refusals comprise 28 STEP topology refusals,
two degenerate contact queries and one unsupported cylinder/line query.
Of the 28 topology refusals, 26 are also C2 refusal stems. STEP refuses
stems 47 and 402 while their C2 programs agree, and admits C2 refusal
stems 337 and 662. Reduced fixtures record the two new STEP open-loop
refusals and the two newly observed contact-query refusal mechanisms.
[Open-loop regressions](../regression/cadrecode-step-open-loops/) ·
[Contact regressions](../regression/cadrecode-compound-contact/) ·
[STEP controls](../../test_target.py) ·
[Compound preservation regressions](../regression/compound-target-kernel-failures/)

The independent captures match byte for byte, and both local replays
produce identical canonical rows and summaries. Both captures read a
local copy of the pinned `val` directory with `--program-dir`, verifying
every program hash against C2 before execution. `local-profile.json`
ranks the 16 slowest stems by their larger observed target time and
records the timing from each run. The replay deadline and
cross-architecture canonical pin are established by the subsequent
timing and replay.

## Reproduce

From the repository root, capture into a scratch directory with the locked
oracle environment. The capture uses the pinned validation source and
writes derived payloads.

```sh
uv sync --locked --project tools/oracle
uv run --locked --extra corpus python tools/cadrecode_references.py capture \
  --c2 tests/fixtures/c2/cadrecode --out .scratch/cadrecode-capture
```

Replay the frozen bundle offline using the locked main environment.

```sh
uv run --locked --offline --extra corpus python tools/cadrecode_references.py replay \
  --bundle tests/fixtures/cadrecode-references --c2 tests/fixtures/c2/cadrecode \
  --out .scratch/cadrecode-profile --target-timeout 5
```
