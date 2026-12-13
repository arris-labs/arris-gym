# ADR-0051 — Freeze complete CAD-Recode references and seeded clouds

- Status: accepted
- Date: 2026-12-13
- Applies [ADR-0004](0004-the-oracle-worker-execs-the-oracle-interpreter-inside-a-program-worker.md),
  [ADR-0011](0011-a-target-is-the-oracles-step-read-in-a-step-worker-and-committed.md),
  [ADR-0030](0030-c2-fidelity-replays-committed-oracle-reports.md) and
  [ADR-0048](0048-admit-verified-compound-step-targets.md) to CAD-Recode validation.

## Context

The original model accepts 256 positions with oriented triangle normals.
Its authors' demo centers the mesh in its axis-aligned bounds, scales the
longest extent to 2, samples by triangle area and sorts by Z, then Y, then X.
The model receives the six columns as float32. The demo divides the
generated geometry by 50 to put it in the cloud frame before applying the
same metric transform to both meshes.
[Pinned v1 demo, preprocessing and inference](https://github.com/filaPro/cad-recode/blob/3d51f94d06fc602e155b332b162e31a93f678bab/demo.ipynb#L180-L311) ·
[Demo grading transform](https://github.com/filaPro/cad-recode/blob/3d51f94d06fc602e155b332b162e31a93f678bab/demo.ipynb#L390-L396) ·
[Original paper, §4.2–4.3](https://arxiv.org/html/2412.14042v1#S4.SS2)

The 968 stems include 584 multi-solid references and 22 with independent
evidence disagreeing with Open CASCADE. The pinned corpus and C2 evidence
define the denominator and identity, including those disputed stems.
[C2 fixture](../../tests/fixtures/c2/cadrecode/)

## Decision

1. Join the full pinned corpus and C2 evidence by stem before selection.
   One isolated oracle execution produces both the STEP export and a mesh
   of every solid in original world placement. Keep the two outcomes
   independent. Preserve face orientation, triangle order and solid and
   face attribution. The capture uses CadQuery 2.3.0 and Open CASCADE
   7.9.3.0 with relative OCCT mesh deflection `0.001` and angle `0.1`
   radians. Verify both STEP hashes and quarantine DATA mismatches.
2. Admit a target from the verified STEP through `Sandbox.read_target`
   under ADR-0048, with the C2 material-piece count required for every
   stem. Also require the checked body's volume, area, centroid and bounds
   to match the independent verdict on each disputed stem, using the
   agreement constants from
   [ADR-0005](0005-the-agreement-tolerance-is-set-from-a-calibration-set.md).
   Preserve the native failure or comparison evidence in the row.
3. Use all mesh triangles in solid, face and triangle order. Require
   finite coordinates, complete face and solid counts, a positive finite
   extent and positive sampleable area on every face. Retain zero-area
   triangles in the mesh at zero sampling weight. Keep the world-space
   mesh bytes for later grading. The cloud stage depends on the mesh.
   STEP export and target admission each have their own outcome.
4. Compute the bounds of triangle-referenced vertices together across
   all solids. For midpoint `c = lo + (hi - lo) / 2` and scale
   `s = 2 / max(hi - lo)`, map world XYZ in mm to dimensionless cloud
   XYZ using `(p - c) * s`. The inverse is `q / s + c`. Keep the same
   axes and normal orientation throughout. A point `g` in generated
   CAD coordinates maps to `g / 50 / s + c` in world mm.
5. Pin recipe `cadrecode-v1-area-pcg64-v1` to the demo above, whose raw
   notebook SHA-256 is
   `73c91363a39d82ab50f241990fc179cd712e8c374db5d0b98ad1b98db19f5367`.
   Use the first eight SHA-256 bytes of the UTF-8 string
   `cadrecode-v1-area-pcg64-v1:<corpus revision>/<stem>`, interpreted
   as an unsigned big-endian integer, as the seed for a fresh PCG64.
   Draw 256 area-weighted triangle indices from cumulative double areas,
   then 256 pairs of barycentric offsets. Reflect an offset pair if its
   sum exceeds one. Divide the triangle's oriented cross product by its
   length to give each sample its unit normal. Sort in float64 using
   Z, Y and X as the successive keys, then serialize
   `(x, y, z, nx, ny, nz)` as a row-major `(256, 6)` array of
   little-endian float32 values.
6. Record the recipe and NumPy version in the manifest, the seed and
   transform per cloud and the SHA-256 per uncompressed artefact. Keep
   the source revision, licence and attribution in the capture. Verify
   frozen mesh and cloud bytes offline. Count outcomes independently for
   export, mesh, cloud, Gym target and each applicable verdict check.

## Consequences

- The asymmetric boxes check the transform before and after inversion,
  both placements and outward normals. The oblique triangles check
  area weights, finite unit normals and bounds taken only from used
  vertices. The tests also exercise complete rows with independent
  STEP and cloud failures.
  [Cloud controls](../../tests/test_cadrecode_sampling.py) ·
  [Capture controls](../../tests/test_cadrecode_references.py)
- Two local captures of stems 0, 1, 2, 4, 5, 6, 45, 99, 100, 101, 152,
  166, 209, 277, 300, 366, 394, 400, 500, 600, 700, 800, 900 and 965
  give 24 STEP exports, meshes and clouds each, with byte-identical
  manifests and payloads. The manifest SHA-256 is
  `992609a04e12c04cbebc8fa3ebecd55c155c6f3eb3d22a0d224e88be5a06e7d7`.
  The 18,382 triangles have a minimum positive normalized double area
  of `2.44e-8` (stem 394). The largest inverse vertex residual is
  `7.11e-15` mm. The largest stored normal length residual is
  `4.03e-8` at float32 precision.
- Against C2 reports on the same stems, the largest mesh bounds
  coordinate difference is `0.00783` mm (stem 800). The largest mesh
  area relative difference is `2.48e-4` (stem 152). These measured
  differences come from tessellation and establish the use of mesh
  bounds in the recipe. No B-Rep agreement tolerance or triangle
  area cutoff enters cloud admission.

## Alternatives considered

- Center from STEP bounds or sample from B-Rep surfaces. The pinned
  demo derives the frame and triangle normals from the input mesh.
- Reuse the demo's global NumPy seed and STL round trip. A per-stem
  PCG64 seed keeps a stem's samples stable under selection or capture
  ordering. World coordinates and winding come directly from the
  attributed oracle triangles.
