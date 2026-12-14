# ADR-0053. Grade CAD-Recode predictions in the reference frame

- Status: accepted
- Date: 2026-12-14
- Applies [ADR-0051](0051-freeze-complete-cad-recode-references-and-seeded-clouds.md)
  to the validation model comparison.

## Context

The original paper measures Chamfer distance on 8,192 points, reports
mean and median distances multiplied by 1,000, and reports volumetric
mesh IoU and the share of sequences that fail to produce a valid CAD
model. Its inference selects among candidates from different samples of
the input cloud. Our comparison instead has a frozen input and one
shared prediction per validation stem.
[Original paper, §§4.3–5.1](https://arxiv.org/html/2412.14042v1#S4.SS3)

The original demo applies a shared frame to both meshes and computes
Chamfer as the sum of two directed means of squared nearest-neighbor
distances. It sums the Boolean intersection volumes of pairs of
connected mesh components. The Dockerfile pins Trimesh 4.5.3 and
Manifold 3.0.0. Trimesh defaults to Manifold for the Boolean in that
environment. Its default component split can fill small holes and skip
components that remain open.
[Pinned demo, cells 7, 13 and 16](https://github.com/filaPro/cad-recode/blob/3d51f94d06fc602e155b332b162e31a93f678bab/demo.ipynb) ·
[Dockerfile](https://github.com/filaPro/cad-recode/blob/3d51f94d06fc602e155b332b162e31a93f678bab/Dockerfile) ·
[Trimesh Boolean](https://github.com/mikedh/trimesh/blob/4.5.3/trimesh/boolean.py#L113-L201) ·
[Trimesh split](https://github.com/mikedh/trimesh/blob/4.5.3/trimesh/graph.py#L336-L373)

The authors point to a later Cadrille evaluator for the metrics. It
confirms the distance and volume formulas. It also normalizes the
prediction by its own bounds, chooses minimum CD and maximum IoU
independently, and reports means on successful metrics. Its CD report
includes variants that trim up to four largest distances. It records
missing metrics without identifying an explicit B-Rep validity
predicate. The paper and the later evaluator leave the original run's
exact invalidity predicate and failure reductions unverified.
[Author's answer](https://github.com/filaPro/cad-recode/issues/9#issuecomment-3009044652) ·
[Pinned evaluator, metrics and aggregation](https://github.com/col14m/cadrille/blob/07f396735f8a225f3a0ecae27caab0791f5244c0/evaluate.py#L31-L177)

## Decision

Use the versioned recipe `cadrecode-v1-demo-mesh-v1` for the
**CAD-Recode mesh grade**. Record its source and dependency pins,
the transform, both mesh payload hashes and each metric's outcome
with the stem's prediction identity and attribution.

### Frames

- Let `p` be a reference point in world mm, `c` its reference mesh's
  ADR-0051 midpoint, and `s` its cloud units per mm. The dimensionless
  cloud coordinate is `q = (p - c) * s`. Let `g` be a generated
  point in the program's CAD units, 50 units per cloud unit.
- In dimensionless metric coordinates the reference is `q / 2 + 0.5`
  and the prediction is `g / 100 + 0.5`, with scalar offsets applied
  on every axis. These are the demo transforms. The reference fits
  in the unit cube. Keep any predicted extent outside it and keep
  all relative placement and scale.
- For Gym, map `g` to `g / 50 / s + c` in world mm. In the isolated
  body worker, scale about the world origin by `(1 / 50) / s`, translate
  by `c`, and validate the body before scoring it. Substituting this
  world point into the reference metric transform gives
  `((g / 50 / s + c) - c) * s / 2 + 0.5 = g / 100 + 0.5`.
  The shared positive translation and scale preserve volumetric IoU.

### Chamfer distance

Use the complete attributed triangles for each side in solid, face and
triangle order. The prediction uses the ADR-0051 tessellation settings
in the oracle's pinned CadQuery/Open CASCADE environment. Work directly
from the frozen mesh bytes and retain every piece. Require finite
triangles and positive total surface area per side. Zero-area triangles
carry zero sampling weight. A complete surface can supply Chamfer
evidence even when a mesh cannot supply IoU.

Draw 8,192 XYZ positions per side uniformly by triangle area in metric
coordinates. Use the ADR-0051 area-weighted triangle and reflected
barycentric sampling convention. Each side uses a fresh PCG64 seeded by
the first eight SHA-256 bytes of the UTF-8 string
`cadrecode-v1-demo-mesh-v1:<corpus revision>/<stem>/<side>` as an
unsigned big-endian integer. The side is `reference` or `prediction`.
The 256-point inference cloud has its own recipe and seed.

For sample arrays `A` and `B`, compute
`mean_a min_b ||a-b||² + mean_b min_a ||b-a||²`. Use the direct squared
distance and a fixed summation order. Store the sum of means multiplied
by 1,000, in scaled squared metric units. The sample count, distance
power, reduction and multiplier reproduce the demo formula. Our fixed
seed streams, direct arithmetic, attributed tessellation and omission of
the STL round trip change the numerical experiment. Even two identical
meshes use independent draws. Coincident sample arrays have distance
zero and are a control of the formula.

### Volumetric mesh IoU

Use the intersection volume divided by the union volume of both
tessellated bodies, in cubic metric units. Store the ratio in [0, 1]
and display it as a percentage where appropriate. This is a mesh
Boolean measurement with finite-precision vertices and approximates
overlap of the underlying B-Reps.

Join the face-local indices within each attributed material solid by
welding metric-coordinate vertices with the same coordinate-wise key
at eight decimal places, retaining the first vertex in capture order.
The key comes from multiplying by 10⁸ and rounding to the nearest
integer, with ties to even. This takes the precision of the demo's
Trimesh default vertex merge, applied here after mapping to metric
coordinates.
Strip zero-area triangles from the Boolean input. A collapsed solid, an
open boundary, inconsistent winding, a non-manifold mesh, or a solid
without finite positive signed volume fails IoU. Preserve the frozen
triangles and diagnostic evidence without filling holes, reorienting
shells or excluding failed pieces from the grade.
[Trimesh merge](https://github.com/mikedh/trimesh/blob/4.5.3/trimesh/grouping.py#L64-L102) ·
[Default precision](https://github.com/mikedh/trimesh/blob/4.5.3/trimesh/constants.py#L32-L35)

Use Manifold with float32 vertices as in the demo's Boolean path.
Pin the offline mesh tool to Manifold 3.1.1, with Python 3.12 Linux
wheels on both replay architectures. The demo's 3.0.0 lacks the Linux
aarch64 wheel. Preserve the shells of each solid together so an inner
shell still subtracts material. Form the Boolean union of the solids
within each side in capture order, then intersect the two sides. With
pairwise nonoverlapping material solids the identity
`V(A ∩ B) = Σᵢⱼ V(Aᵢ ∩ Bⱼ)` makes this agree algebraically with the
demo's component-pair formula. The unions retain true set volume when
pieces overlap. Compute the denominator as
`V(A) + V(B) - V(A ∩ B)`. A failed operation, a nonfinite or nonpositive
union volume or a ratio outside [0, 1] produces a metric failure.
A successful empty intersection of valid inputs produces IoU 0.
Keep native diagnostics and include the actual Manifold version in
the grade's recipe evidence.
[Manifold 3.1.1 distributions](https://pypi.org/project/manifold3d/3.1.1/#files)

### Validity and accounting

- Run the same extracted prediction bytes independently through the
  Gym and oracle program workers when a prediction exists. The oracle
  records its typed execution outcome and checks the resulting
  nonempty solid geometry with Open CASCADE's B-Rep checker. Gym uses
  its checked execution result. Separately count program attempts that
  fail to produce valid geometry in each engine, with program attempts
  as the denominator. This operational invalidity measure includes
  syntax, execution, missing solid result, worker termination and
  failed validity checks. It excludes rows where capture produced no
  program and leaves target, alignment, mesh and score outcomes visible
  in their own stages.
- Keep all 968 stems and every target failure. Mesh metrics use the
  complete reference mesh regardless of Gym admission. Distinguish an
  absent metric prerequisite from a metric calculation that failed
  and retain genuine zero metrics as successes. Report successes and
  zero-filled IoU means over the complete denominator, and IoU gaps on
  the common-success subset with its size. Report Chamfer distributions
  over successful distances with success, missing and failed counts
  and the complete denominator. A missing distance has no numeric value.
- Preserve Gym's native execution status, alignment and scoring
  outcomes, reward, and exact or sampled IoU route. The mesh recipe
  uses the CAD-Recode conventions above. BenchCAD field metrics
  (ADR-0010) are excluded from this comparison.

## Consequences

The report describes one prediction per validation stem and the
results of both graders under these rules. Source hashes, the later
evaluator's differences and the missing original run evidence are in
[PROVENANCE.md](../../PROVENANCE.md#benchmark-inputs-and-scorers).
The closed-form controls cover the shared placement, squared-distance
formula, identical, displaced, intersecting and compound box volumes,
and open or inward-wound geometry. A local x86-64 probe of the demo's
nearest-neighbor calculation matched all three distance controls.
Manifold 3.1.1 reproduced the five volume ratios to floating-point
roundoff. It rejected the open tetrahedron and returned a negative
signed volume for the inward-wound one, which the positive-volume
check rejects.
[Controls](../../tests/fixtures/cadrecode-model/metric-controls.json)

## Alternatives considered

- Independently center and scale each prediction as the Cadrille
  evaluator does. This erases valid scale and translation differences
  in the paired comparison.
- Sum volumes of split components with the demo defaults. Repairs or
  skipped components would change the material being compared. The
  attributed meshes let the grade keep cavity shells with their solid
  and retain every solid's contribution.
- Use raster or sampled occupancy IoU. The original demonstration's
  mesh Boolean convention gives a direct volumetric comparison without
  a grid or a sampling budget.
