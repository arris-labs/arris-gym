# ADR-0058. Freeze Cadrille clouds and grade in the reference frame

- Status: accepted
- Date: 2026-12-18
- Extends [ADR-0051](0051-freeze-complete-cad-recode-references-and-seeded-clouds.md)
  and [ADR-0053](0053-grade-cad-recode-predictions-in-the-reference-frame.md)
  to the Cadrille validation comparison.

## Context

Cadrille's loader draws 8,192 mesh surface points, selects 256 by
farthest-point sampling and supplies XYZ. Its inference code sets the
training and validation position divisor to 100. The version 1.5
coordinate convention puts generated coordinates at 100 units per cloud
unit. The Cadrille comparison draws from the complete world-space
triangles of the original CAD-Recode validation stems.
[Pinned loader](https://github.com/col14m/cadrille/blob/07f396735f8a225f3a0ecae27caab0791f5244c0/dataset.py#L14-L19) ·
[Pinned inference](https://github.com/col14m/cadrille/blob/07f396735f8a225f3a0ecae27caab0791f5244c0/test.py#L37-L47) ·
[Version 1.5 coordinate convention](https://github.com/filaPro/cad-recode/blob/03e3262119b38939feaa44b8368ad8db99243d47/CHANGELOG.md)

## Decision

1. Use recipe `cadrille-area-farthest-pcg64-v1`. Reuse the ADR-0051
   referenced-vertex bounds, face area checks and float64
   area-weighted triangle sampler, drawing 8,192 candidates across all
   solids. The first eight SHA-256 bytes of the UTF-8 string
   `cadrille-area-farthest-pcg64-v1:<original corpus revision>/<stem>`,
   interpreted as an unsigned big-endian integer, seed a fresh PCG64.
   The seed domain is shared across checkpoints. In XYZ order,
   world mm `p` maps to the cloud frame `q = (p - c) * s`, for the
   same midpoint `c` and scale `s` as ADR-0051.
2. Select candidate index zero first. For each further selection, maximize
   the minimum squared distance to the chosen candidates, computing
   `(dx * dx + dy * dy) + dz * dz` in float64. Take the lowest unselected
   candidate index on ties, including zero-distance duplicates. Write the
   256 XYZ rows in selection order as row-major little-endian float32.
   Bind the recipe, uncompressed mesh hash, transform, seed and
   uncompressed cloud hash to each stem's input.
3. Use the verified recipe in both grading paths. For generated
   coordinate `g`, align the Gym body with uniform scale `(1 / 100) / s`
   about the world origin and translation `c`, yielding world
   `g / 100 / s + c`. Compute the Cadrille mesh grade
   `cadrille-shared-frame-mesh-v1` in metric coordinates `g / 200 + 0.5`
   for the prediction and `q / 2 + 0.5` for the reference. Keep ADR-0053's
   per-stem, per-side metric draws and validity and outcome accounting,
   and ADR-0054's exact volume reduction. Predicted extents and placement
   are measured in the shared frame.
4. CAD-Recode v1 keeps the original 50 units per cloud unit, the original
   recipe records and their canonical encoding.

## Consequences

- Both checkpoints receive the same input bytes for each stem. The
  sampler controls check tie order, duplicate indices, pre-encoding
  precision, independent seed domains and the area draw across two solids.
  [Sampler controls](../../tests/test_cadrecode_sampling.py)
- The displaced box has world bounds `(0, 15, 28)..(20, 25, 32)` mm,
  volume 800 mm³ and metric bounds `(0, .25, .4)..(1, .75, .6)`.
  The Gym bounds check uses ADR-0005's existing absolute agreement
  constant to account for kernel padding. Both grades give IoU 1 against
  that box. The original metric controls exercise the v1 frame and seeds.
  [Displaced box](../../tests/fixtures/cadrille/frames/displaced-box/) ·
  [Mesh controls](../../tests/test_cadrecode_model_controls.py) ·
  [Gym controls](../../tests/test_cadrecode_model_gym.py)

## Alternatives considered

- Use the upstream Trimesh and PyTorch3D preprocessing stack. The
  float64 sampler with explicit start, ties and encoding keeps cloud
  regeneration in the locked CPU replay environment.
- Normalize each prediction by its own bounds. The shared frame makes
  placement and scale part of each grade.
