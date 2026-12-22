# BenchCAD compound STEP targets

The six frozen [upstream controls](controls/README.md) exercise BenchCAD's
export, renders and grades. `geometry.json` records the pinned arris
wheel's product trees, solid and placement refusals, measures, interference
and body worker results for those same STEP bytes and the constructed
controls. Run the [geometry command](../../../tools/benchcad/README.md#compound-step-controls)
to regenerate the record. The test replays the record offline.

Each geometry worker reads the STEP text into a fresh model. When every
pair is `apart`, it combines the bodies with `fuse_many` in the
`StepRead.solids` order and serializes the result. A fresh body worker
reads those bytes, runs the full check and measures the body under the
same deadline. The tool records the product tree for every case and
establishes how much evidence a successful combination provides.

| Control | Wheel observation |
|---|---|
| `boxes` | One root, two identity leaves and one solid index per leaf. |
| `boxes-reordered` | Exchanging the B-Rep instance IDs reverses the solid order. The leaves still visit the small box before the large box, with indices 1 and 0. The fused measures agree in both orders. |
| `box-occurrence` | The translated ancestor places the large box at [(4, −2, 3), (7, 0, 5)] in the returned body. Its leaf reports identity. Applying the ancestor displacement to that body again would move it twice. |
| `reuse` | Both leaf occurrences reference STEP instance #60. The two world-space bodies have indices 0 and 1 and `StepSolid.instance` values 0 and 1. Both bodies are apart and survive combination. |
| `refused-placement` | The translation refers to a point where an axis placement belongs. The occurrence and its second solid carry the same `Malformed` refusal, with entity #20. |
| `missing-placement` | Removing the second representation relationship leaves two independent roots. Both bodies and the separation verdict match `boxes`. |
| `mixed-placement` | Removing only the transformation puts the second box directly on the root, alongside its surviving child. |
| `two-cubes` | The arris export puts both body indices on one root with no children. The body worker checks two pieces, volume 2, area 12 and centroid (2, 0.5, 0.5). |
| `touching`, `overlap`, `duplicate` | Face contact, positive common volume 0.5 and positive common volume 1, respectively. |
| `bounds-overlap` | A cube fits in the missing corner of an L-shaped prism with a gap of 1, even though its bounding box lies inside the prism's. |
| `sealed-cavity` | A cubical shell and a separate box give two material pieces and three shells, volume 68 and area 152. |
| Ball knob | The rod's world bounds agree with upstream. The sphere leaf has a rotation and solid #154 is refused for its vertex loop at #157. |
| Hinge | All four identity leaves cover the four world-space bodies. Two plate/tube pairs report point contact and the middle plate/tube pair receives an `OpUnsupportedError`. |

For all combinations with body readback, the worker measures were equal
before and after serialization. The absolute residuals against component
volume and area sums, weighted centroid and union of padded bounds were
each at most 10⁻¹² in these controls. The record reports this upper bound
in units of `residual_unit` and displays measures to nine decimal
places. Tight bounds are recorded separately for comparison with the
constructed dimensions and the upstream world bounds. The kernel's
padded bounds grow by twice its model tolerance at the faces of the
tested axis-aligned boxes. ADR-0048 sets the admission bounds using
these observations and the two real exports below.
[Compound centroid background](../../../docs/adr/0016-a-cq-compound-is-one-solid-whose-body-holds-a-shell-per-piece.md)

The geometry command also reads two exports from the cohort using
their manifest hashes. `gridfinity_bin_003403_s20260505` has two pieces
under one identity root. Its combined readback has the same two pieces
and two shells, with the volume residual at most 6.4 × 10⁻¹¹ mm³.
Its upstream meshes attribute all 44 triangles to the two pieces and
its self-IoU is 1. `hollow_tube_013566_s20260505` has two separated
pieces whose combined volume drifts from their sum before serialization.
The checked readback reproduces that value.
[Admission decision](../../../docs/adr/0048-admit-verified-compound-step-targets.md) ·
[Volume regression](../regression/step-compound-volume/)

The [sphere](../regression/step-sphere-vertex-loop/README.md) and
[hinge tangent pairs](../regression/step-hinge-tangency/README.md) have
strict regressions with analytic expectations.

## Frozen C2 cohort

`manifest.json` holds all 827 compound rows in stem order. They come
from the 17,568 oracle successes among 17,900 pinned C2 programs. Of
those 827, 674 agree in the C2 fidelity table and 153 disagree.

| Family | IDs |
|---|---:|
| `ball_knob` | 231 |
| `hinge` | 220 |
| `torsion_spring` | 125 |
| `torus_link` | 80 |
| `impeller` | 74 |
| `bucket` | 58 |
| `knob` | 11 |
| `spur_gear` | 9 |
| `hollow_tube` | 6 |
| `worm_screw` | 6 |
| `flat_link` | 4 |
| `dog_bone` | 2 |
| `gridfinity_bin` | 1 |

`exports/ID.step.gz` holds the original upstream STEP bytes generated
from the reference programs by BenchCAD commit
`77fd16a80a4e5fc39964ee23b6cc3225beefac8f`. The manifest identifies
the program hash, the C2 oracle STEP data-section hash, and the two
upstream STEP hashes. All 827 decompressed files match both upstream
hashes. The renders are recorded by hash and mesh evidence. All 820
captured PNGs matched their hashes before freezing the exports and
manifest. The captures used x86-64, software EGL, eight concurrent jobs
and ADR-0032's per-job limits. The median time including export, render
and grade was 10.1 seconds per ID. The longest ID took 57.4 seconds.
[C2 join source](../c2/benchcad/README.md#the-table) ·
[Capture and audit commands](../../../tools/benchcad/README.md#compound-step-controls)

The exports and derived evidence are adapted from the BenchCAD authors'
`code_gen` corpus at revision `5919f578ab09ec283603a082fab07c7639ab56eb`
and distributed under CC BY 4.0.
[BenchCAD source](https://huggingface.co/datasets/BenchCAD/BenchCAD/tree/5919f578ab09ec283603a082fab07c7639ab56eb/code_gen) ·
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

| Outcome | IDs |
|---|---:|
| Successful export | 827 |
| Complete STEP transfer by oracle solid count | 827 |
| Complete render and both grade mesh traces | 820 |
| Self-IoU 1 | 643 |
| Complete grade meshes followed by voxelization `MemoryError` | 177 |
| Render failure and missing grade mesh evidence | 7 |

All 820 complete traces preserve every transferred piece in the three
mesh inputs. Two worm screws require the existing face triangulations
to prove this. The piece remeshing used in the original trace changes
the triangles of the larger piece, leaving 3,853 and 4,479 whole-shape
triangles unattributed. Reading the already triangulated faces attributes
all 6,206 and 6,808 triangles to the two pieces. Both cases still reach the
same voxelization failure. `capture-audit.json` keeps those observations
alongside the original traces in the manifest.

Six torsion springs and one worm screw fail to render because CadQuery's
tessellator encounters a face with no triangulation. The ordinary grade
returns 0.0 on these same bytes. Independently, the grade observer fails
while pairing the imports and tessellations because the upstream grade
catches the tessellation exception. The audit records both job results
and verifies that both solids transfer from each STEP before tessellation.
Keep these seven IDs and the 177 voxelization failures in the denominator.
They fail upstream preflight and are ineligible for dispatch.
[Tessellation regression](../regression/benchcad-compound-tessellation/README.md)

Across the 820 complete traces, 11 upstream union bounds differ from the
C2 bounds by one unit at the trace's sixth decimal place. The sum of
upstream piece volumes differs from the original C2 integrated compound
volume by more than the piece rounding budget in 122 traces, with a
maximum relative residual of 0.000353. The original C2 measures are a
separate computation on the pre-export shape. For the frozen STEP, the
trace verifies transferred pieces and world-space triangle attribution.

## Frozen Gym replay

`replay.json` records the x86-64 probe of all 827 IDs with one worker,
the pinned arris 0.14.0 wheel and a shared 600 s deadline per target.
Its canonical digest is
`3df0ce585bd01ac231fbefcdb8e5f287584fdbcae5df42c7fbe81050d487a4ad`.
Each row has the input references and hashes, the target status and
any body hash and checked measures, and the upstream preflight checks.
The full local, x86-64 CI and aarch64 CI replays at ADR-0049's 1,800 s
deadline reproduce the file byte for byte.
[Replay command](../../../tools/benchcad/README.md#compound-step-controls) ·
[Calibrated verification](../../../docs/reports/benchcad-compound-step-targets.md#calibrated-replay-verification)

| Gym target status | IDs |
|---|---:|
| `ok` | 86 |
| `arris_refusal` | 311 |
| `runtime` | 379 |
| `crash` | 51 |

All 86 checked targets have a known piece count equal to the C2
reference. Of those, 83 also pass upstream preflight and are eligible.
Upstream preflight fails for 184 of the 827 verified exports. The full
probe took 2,544.2 seconds summed over the sequential preflight jobs.

### arris 0.15.0 replay

The active replay counts all 827 exports. It admits 157 checked targets,
with 145 eligible after upstream preflight. There are 330 policy
rejections and 340 kernel refusals. The 51 former step-worker crashes
have typed outcomes. The active digest is
`904f1104cb8de4df6867bf2e7569d281387566743d99574313aa055cd77e9953`.
The counts and digest above describe the arris 0.14.0 control.
[Pin report](../../../docs/reports/arris-0.15.0.md#benchcad-compound-step-targets)

### Timing cases

The original default-deadline diagnostics used the full 5 s replay at
`fe6a5ea` and a repeat of six IDs. Both runs used the same frozen bytes.
Times are wall-clock seconds per preflight job, including caller work.
The calibrated CI timing check uses the two slowest IDs from the 600 s
probe, `worm_screw_011347_s20260505` and `worm_screw_012486_s20260505`.

| Official record ID | Full replay | Six-ID replay |
|---|---:|---:|
| `impeller_001396_s20260505` | 4.976 (`ok`) | 5.102 (`ok`) |
| `impeller_007795_s20260505` | 4.846 (`ok`) | 5.008 (`timeout`) |
| `impeller_008657_s20260505` | 4.792 (`ok`) | 4.749 (`ok`) |
| `impeller_014951_s20260505` | 5.014 (`timeout`) | 5.013 (`timeout`) |
| `spur_gear_000005_s20260507` | 4.645 (`ok`) | 4.575 (`ok`) |
| `spur_gear_000825_s20260505` | 5.022 (`timeout`) | 5.021 (`timeout`) |

The body worker reached the deadline for the borderline impeller in
the repeat. The two timeout controls retained their statuses.
[Timing regression](../regression/compound-impeller-check-deadline/)
