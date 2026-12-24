# Provenance

arris-gym is written from scratch under MIT OR Apache-2.0.

- **CadQuery** (Apache-2.0) is read for its API surface and documented
  semantics, and `src/arris_gym/cq/` reimplements them over `arris.build`: no
  code, comments or identifiers beyond the public API's own names carried over,
  no line-by-line translation. A behaviour taken from its source is named here,
  with the file read.
- **CadQuery and Open CASCADE** (`cadquery-ocp`) are **run** as the oracle, out
  of process under `tools/oracle/` in their own environment. They are never a
  build, runtime or dev dependency of the library.
- **Benchmark scorers** are read to reproduce their metrics, and cited in the
  module that does: BenchCAD's evaluation code is MIT.
- **Data** keeps its licence on every row. BenchCAD is CC-BY-4.0; CAD-Recode is
  CC BY-NC 4.0, for research only, and weights inherit the most restrictive
  licence of their data.
- **arris** is a dependency, its pinned wheel the only interface. `../arrix` is
  not read for any of this.

## CadQuery behaviours taken from its source

Read in cadquery 2.3.0 (the oracle's pin); none of its code is carried over.

- `Plane.named` (`cadquery/occ_impl/geom.py`): the `YZ` plane has its local
  x along world +y, local y along world +z and normal along world +x.
  `arris.build.Workplane.YZ()` provides that same frame. The `XZ` plane has
  its local x along world +x, local y along world +z and normal along world
  -y; `arris.build.Workplane.XZ()` provides that same frame. The `ZX` plane
  has its local x along world +z, local y along world +x and normal along
  world +y, built as an `arris.build.Workplane` with those axes. `origin` is
  a point in world coordinates: the plane's origin moves there and its axes
  stay (`Plane(origin, xDir, normal)`), confirmed on the oracle by
  `tests/fixtures/cq/ok-origin-*`.
- `Workplane.transformed` (`cadquery/cq.py`) and `Plane.rotated`
  (`cadquery/occ_impl/geom.py`): the new origin is `offset` in the old
  plane's coordinates; the axes turn by the product Rx·Ry·Rz of rotations in
  degrees about the old plane's own x, y and z axes, so the z angle acts first.
  `newObject` preserves the pending wires in CadQuery's shared context
  through a plane change. The subset carries each admitted section in its
  original world frame and keeps them in drawing order on each branch
  (ADR-0026).
- `Workplane.workplane` (`cadquery/cq.py`, with `Vector.projectToPlane` in
  `cadquery/occ_impl/geom.py`): the new plane keeps the old axes; its
  centre is the old origin on an empty stack and the one object's `Center()`
  (a solid's centre of mass) otherwise; with the default
  `centerOption="ProjectedOrigin"` the old origin is projected onto the
  plane through that centre, then moved `offset` along the unit normal, and
  the new stack is empty. Confirmed on the oracle on `XY`, `YZ`, `XZ` and
  `ZX` with `origin=` by `tests/fixtures/cq/ok-workplane-*`.
  For a single wire drawn on its plane, projecting the old origin onto the
  plane through the wire's centre leaves that origin in place before the
  offset. The face-based cases in
  `tests/fixtures/lofts/plane-change-contexts.json` exercise this placement.
- `Workplane.box` (`cadquery/cq.py`, with `eachpoint` and
  `_combineWithBase`): `length`, `width` and `height` along the plane's x, y
  and normal. The reference point is the plane's origin or a point of the
  stack (the subset admits a lone `moveTo` point). For each local axis,
  `centered` chooses whether the box straddles the point or extends from it
  along the positive axis. The new box fuses with a solid already in the
  chain. Pinned oracle reports cover the shifted named plane, oblique plane
  after `center`, and ancestor stock in `tests/fixtures/cq/ok-box-centered-*`
  (ADR-0038). `ok-box-at-point-*` covers the omitted form, including after
  `workplane(offset=…)` and with a solid in the chain.
- `Workplane.cylinder` (`cadquery/cq.py`, with `eachpoint` and
  `_combineWithBase`, its default `centered=True`): a cylinder of `height`
  along the plane's normal and `radius`, centred on the origin or on each
  point of the stack in all three axes, `height / 2` either side of the
  plane, and fused with a solid already in the chain. Confirmed on the oracle
  by `tests/fixtures/cq/ok-cylinder-*` whose programs call `cylinder`: on each
  named plane, with `origin=`, after `transformed` and `workplane(offset=…)`,
  on a `moveTo` point and with a solid in the chain.
- `Shape.scale` in CadQuery 2.3.0 (`cadquery/occ_impl/shapes.py`) uses a
  uniform transform about the world origin to return a copy. The native
  scale operation supplies the geometry on the Gym path. ADR-0042
  records the oracle comparisons and the wheel's numeric boundaries.
- `Shape.translate` in CadQuery 2.3.0 (`cadquery/occ_impl/shapes.py`) uses
  a rigid transform in world coordinates to return a copy. `Vector.__neg__`
  (`cadquery/occ_impl/geom.py`) negates all three components. ADR-0042
  records the placement and seam controls.
- `Workplane.__init__` in CadQuery 2.3.0 (`cadquery/cq.py`) defaults to
  the world XY plane and seeds its stack from `obj`. ADR-0042 records the
  control for that constructor form with a solid.
- `Plane.__init__`, `_setPlaneDir` and `_calcTransforms`
  (`cadquery/occ_impl/geom.py`) place the origin in world coordinates
  and derive the right-handed drawing frame from the normal and x direction.
  `Workplane.__init__` (`cadquery/cq.py`) takes the supplied `Plane` directly
  and starts with an empty stack, no parent and a fresh drawing context
  when no object is supplied. ADR-0044 records the measured placement
  and the subset's input validation.
- `Solid.makeCylinder` (`cadquery/occ_impl/shapes.py`) uses
  `BRepPrimAPI_MakeCylinder` with a `gp_Ax2` at the supplied base and a
  direction of +Z by default. The oracle controls in ADR-0039 establish
  the axial seam sides and the placement for an oblique direction.
- `Solid.makeCone` in CadQuery 2.3.0 (`cadquery/occ_impl/shapes.py`) passes
  the two radii, height and world placement to `BRepPrimAPI_MakeCone`.
  `Vector.__add__` and `Vector.__mul__` (`cadquery/occ_impl/geom.py`)
  compose placements with component-wise addition and scalar multiplication.
  ADR-0045 records the subset and the numeric and placement controls.
- `Shape.fuse`, `Shape.cut`, `Compound.fuse` and `Compound.cut` in CadQuery
  2.3.0 (`cadquery/occ_impl/shapes.py`) use Open CASCADE Boolean operations
  with the supplied tools. ADR-0045 records the positional forms and the
  locked oracle measurements for their solid and compound results.
- `Workplane.faces`, `_selectObjects`, `StringSyntaxSelector` and
  `DirectionMinMaxSelector` (`cadquery/cq.py`, `cadquery/selectors.py`),
  `Workplane.workplane` with `centerOption="ProjectedOrigin"`, `_computeXdir`
  and `_isCoPlanar` (`cadquery/cq.py`), `Shape.clean`, `Shape.CombinedCenter`,
  `Face.Center` and `Face.normalAt` (`cadquery/occ_impl/shapes.py`), and
  `Plane._calcTransforms` (`cadquery/occ_impl/geom.py`):
  `>X <X >Y <Y >Z <Z` rank a solid's faces by
  centre of mass along the axis, cluster keys within 1e-4 of the cluster's first
  and keep the last (`>`) or first (`<`). `Shape.clean` uses Open CASCADE's
  same-domain unification. `workplane()` on one face uses its centre of mass
  and the outward normal at the centre's projection onto the surface.
  For multiple planar faces, CadQuery tests the normals and signed centre
  separations against the first face and uses their area-weighted centre.
  The plane's x follows `(0, 0, 1)` crossed with the normal, with global +x
  as the reference direction when the cross product is shorter than 1e-4.
  The frame squares x to the normal. The origin is the parent's origin
  projected onto the plane.
  Read in CadQuery 2.3.0 and confirmed on the oracle in ADR-0017 and ADR-0022,
  `tests/fixtures/selectors/` for the 950 BenchCAD programs and the
  constructions, `tests/fixtures/cq/ok-faces-*` for the planes.
- `Workplane.hole`, `cutEach` and `eachpoint` (`cadquery/cq.py`): `hole(d)` bores
  a cylinder of diameter `d` and length `largestDimension()` (the solid's
  bounding-box diagonal) from each stack point, against the plane's normal, and
  cuts it from the chain's solid. Read in cadquery 2.3.0 and confirmed on the
  oracle: `tests/fixtures/cq/ok-hole-*`.
- `Workplane.pushPoints`, `cboreHole`, `cskHole`, `hole(depth=)` and
  `largestDimension` (`cadquery/cq.py`, `cadquery/occ_impl/shapes.py`):
  `pushPoints` replaces the stack by the points in the plane's local
  coordinates (a third number is an offset along the normal); `hole` with a
  depth bores that length, else the solid's box diagonal; `cboreHole` and
  `cskHole` fuse a cylinder with a second cylinder or a cone of height
  `(cskDiameter - diameter) / 2 / tan(cskAngle / 2)` and cut it at every
  point through `cutEach`; the arguments CadQuery refuses and its order of
  checks were read on the oracle. `arris-gym` cuts the pieces separately, not
  fused (ADR-0018). Confirmed on the oracle: `tests/fixtures/holes/`,
  `tests/fixtures/cq/ok-push-points-*`, `ok-hole-depth-*`, `ok-cbore-*`,
  `ok-csk-*`, `ok-ctx-*`.
- A second `faces(sel)` on the stack of faces a first kept, and `circle` and
  `extrude` on a stack of points (`cadquery/cq.py`, `_selectObjects`,
  `eachpoint`): the selector ranks only the stacked faces; a circle at each
  point, extruded and fused. Confirmed by `tests/fixtures/cq/ok-ctx-*` and
  `unsupported-circle-points-*`.
- `Workplane.sphere` and `Solid.makeSphere` (`cadquery/cq.py`,
  `cadquery/occ_impl/shapes.py`): one sphere at each point of the stack
  (`eachpoint`, in the plane's own axes, the origin on an empty stack),
  `direct=(0, 0, 1)` local so its poles lie on the plane's normal,
  `centered=True` placing its centre on the point, and fused with the
  solid in the chain (`combine=True`). Confirmed on the oracle by
  `tests/fixtures/cq/ok-sphere-*`: on an empty stack, on a `moveTo`
  point, after `transformed` and an `origin=`, on each named plane, fused
  with a slab and three times into BenchCAD's capsule.
- `Workplane.polygon` (`cadquery/cq.py`): `nSides` points on the circle of
  `diameter`, `radius = diameter / 2.0` and the angle
  `2.0 * math.pi / nSides` times `i`, the first at angle 0 on the plane's
  local x, made into one closed wire at each point of the stack
  (`eachpoint`, the origin on an empty stack). Confirmed on the oracle by
  `tests/fixtures/cq/ok-polygon-*`: on an empty stack, on a `moveTo` point,
  after `transformed` and `workplane(offset=…)`, on each named plane, fused
  with a slab and in BenchCAD's grease nipple.
- `Workplane.extrude` and `Workplane._extrude`, the `both` branch
  (`cadquery/cq.py`): the face is swept `distance` along the normal and,
  with `both=True`, fused (`glue=True`) with the sweep of `-distance`, and
  `clean()` merges the halves' coplanar side faces, so the solid is one
  prism of height `2|distance|` centred on the plane. Confirmed on the
  oracle by `tests/fixtures/cq/ok-extrude-both-*`: a circle and polygons on
  several planes, a negative distance, `both=False`, fused with and cut
  from a slab, and BenchCAD's hex key organizer. A circle's cylinder stays
  two faces there (four in all) where `cq` builds one; face counts are
  carried, never judged.
- `Workplane.translate` and `Workplane.newObject` (`cadquery/cq.py`): the
  displacement acts in world coordinates on shapes on the current stack.
  The child keeps the drawing plane and pending-wire context and links
  the caller as parent. `Shape.translate` (`cadquery/occ_impl/shapes.py`)
  supplies the rigid displacement for positional vectors and sequences.
  The subset admits a positional three-number tuple, list or Vector on a
  stack holding a solid, including a compound, or one plain pending
  rectangle. `Workplane.extrude` reads pending wires from the
  shared context, so extrusion after translation uses the rectangle's
  original placement. The subset keeps that pending wire on both source
  and translated branches. ADR-0037 records the CadQuery 2.3.0 controls
  for Vector and tuple equivalence and the zero Z displacement CadQuery
  uses with a two-number list.
- `Workplane.rotate` and `Workplane.newObject` (`cadquery/cq.py`) and
  `Shape.rotate` (`cadquery/occ_impl/shapes.py`) turn the stack's shapes
  about the directed world line through two points. The child keeps the
  drawing plane and pending placement and links the caller as parent.
  The subset admits a solid or compound and uses arris's rigid motion.
  Standalone `Solid.rotate` uses that same motion and takes two positional
  three-number tuples and a positional signed angle in degrees. ADR-0043
  records the CadQuery 2.3.0 controls for both receivers.
- `Workplane.clean` and `Workplane.newObject` (`cadquery/cq.py`) and
  `Shape.clean` (`cadquery/occ_impl/shapes.py`): CadQuery cleans the
  shapes on the current stack and returns a child. In the subset the
  current solid or compound retains its arris body, and edge selection
  and blends use the unified face boundaries. Standalone `Solid.clean`
  keeps the body and prepares the same edge selection when wrapped with
  `Workplane(obj=solid)`. ADR-0040 and ADR-0046 record the CadQuery 2.3.0
  controls.
- `Workplane.val` (`cadquery/cq.py`) returns the current stack's first
  object. The subset admits a solid or a compound held as one object.
  `Shape.BoundingBox` (`cadquery/occ_impl/shapes.py`) delegates to
  `BoundBox._fromTopoDS` (`cadquery/occ_impl/geom.py`), which uses the
  optimal bounds query by default. The subset uses arris's tight bounds
  in world coordinates, with interval lengths and the midpoint vector.
  ADR-0041 records the CadQuery 2.3.0 controls.
- `Workplane.union`, `Workplane.cut` and `_combineWithBase` (`cadquery/cq.py`):
  the solid acted on is the nearest one up the chain (this stack, then the
  parent's). The tool is the solid of the Workplane given or, for
  `cut`, a standalone solid (ADR-0039). The result sits on the caller's
  plane. Disjoint solids make a compound in CadQuery: one
  `Compound` on the stack, which `_findType((Solid, Compound))` finds for the
  next `union`, `cut` or combining call, and on which `workplane()` takes
  `Shape.Center()`, the centre of mass of all its pieces. A `cut` that splits
  its base returns a compound too. Confirmed on the oracle by
  `tests/fixtures/cq/ok-compound-*`, `ok-cut-into-pieces` and
  `ok-workplane-on-compound` (ADR-0016).
  With no solid up the chain, `union` returns the given Workplane's solid
  as it stands (its `solidRef is None` branch) and `cut` raises `findSolid`'s
  `ValueError`. Confirmed on the oracle by `ok-union-on-empty-chain-*` and
  `runtime-cut-on-empty-chain`.
- `Workplane.circle` and `Workplane.extrude` (`cadquery/cq.py`, with
  `eachpoint` and `_getFaces`): a circle is centred on the plane's origin
  where the stack is empty, and on each point of the stack otherwise, in the
  plane's own axes (the subset admits one `moveTo` point); `extrude` grows the pending wire from the plane
  along its normal by `distance` (not about it) and fuses the result with
  the solid in the chain (`combine=True`).
- `Workplane.cutThruAll`, `_getFaces`, `center`, `rect`, `slot2D` and
  `eachpoint` (`cadquery/cq.py`), with `dprism`
  (`cadquery/occ_impl/shapes.py`): a through cut finds the solid before
  reading the pending profiles, then runs a local through cut for each
  face. `center` moves the plane origin, replaces the stack with that
  point and retains pending wires. `rect` and `slot2D` place wires at the
  stack's points with their local rotations. ADR-0024 cites the oracle
  constructions in `tests/fixtures/profiles/`.
- `Workplane.moveTo`, `lineTo`, `polyline`, `close`, `_findFromPoint` and
  `_addPendingEdge` (`cadquery/cq.py`): `moveTo` puts a point in plane
  coordinates on the stack; `lineTo` goes on from the last object only (an
  edge's end, a point, or the plane's origin on an empty stack, any other
  object an error); `polyline` starts at its first point, not the current
  one (so a lone `moveTo` point before it is dropped: `includeCurrent=False`); `close` adds a segment back to the first point only when the gap is
  over 1e-6, and with nothing drawn is an error.
- `Workplane.threePointArc` and `Edge.makeThreePointArc` (`cadquery/cq.py`,
  `cadquery/occ_impl/shapes.py`): an arc from `_findFromPoint`'s pen (as
  `lineTo`'s) through `point1` to `point2`, both in plane coordinates; the
  arc's end is the pen of the next call and what `close` measures its gap
  from. Confirmed on the oracle by `tests/fixtures/cq/ok-three-point-arc-*`:
  on a `moveTo` point, on an empty stack, after `lineTo` and after an arc,
  on each named plane, closed by a line and by an arc ending on the start,
  extruded both ways and revolved.
- `Workplane.mirrorY`, `wire` and `consolidateWires` (`cadquery/cq.py`),
  `Plane.mirrorInPlane` (`cadquery/occ_impl/geom.py`) and `Wire.combine`
  (`cadquery/occ_impl/shapes.py`) define the free-edge assembly, local
  reflection and wire joining. The effective endpoint limit on the
  pinned oracle is recorded in ADR-0028 and `tests/fixtures/mirrors/`.
- `Sketch.segment`, `arc`, `close` and `assemble` (`cadquery/sketch.py`):
  implicit starts use the last free edge's end, closing draws a line to
  the first start, and assembly retains the free edges. Confirmed in
  `tests/fixtures/sketch/constructed.json` (ADR-0023).
- `Workplane.revolve` and `Solid.revolve` (`cadquery/cq.py`,
  `cadquery/occ_impl/shapes.py`): the angle in degrees taken modulo 360, 0
  meaning a full turn, turned into radians by `2 * pi / 360`; the axis
  points in plane coordinates (a third coordinate along the normal); a
  right-handed turn about the direction from start to end; the result fused
  with the solid in the chain (`combine=True`).
- `Workplane.loft`, `_combineWithBase` and `Solid.makeLoft` (`cadquery/cq.py`,
  `cadquery/occ_impl/shapes.py`): pending wires in drawing order, the empty
  and one-wire errors, smooth solid construction and stock lookup when
  `combine` is true. Confirmed on the oracle by `tests/fixtures/lofts/`.
  ADR-0026 records the wire pairing read in Open CASCADE 7.9.3 and the
  constructed comparisons. `PlaneOfWire` and `ComputeOrigin` in
  `BRepFill/BRepFill_CompatibleWires.cxx` use each wire's length-weighted
  centre of mass and compare starts in both directions.
- `Workplane._extrude` and `Solid.extrudeLinear` (`cadquery/cq.py`,
  `cadquery/occ_impl/shapes.py`), and Open CASCADE 7.9.3
  `LocOpe/LocOpe_DPrism.cxx`: the inner-wire error, sign of the sweep along
  the face normal and sine and cosine projections of its slant length.
  The analytic constructions and the oracle runs are in ADR-0027 and
  `tests/fixtures/tapers/`.
- `Workplane.box` with a negative dimension: CadQuery 2.3.0 ends in Open
  CASCADE's `Standard_DomainError` (observed by running it, not read in its
  source); the subset raises `ValueError`, so the program ends `runtime` as
  the oracle's does.

- CadQuery 2.3.0's [`Workplane.shell`](https://github.com/CadQuery/cadquery/blob/2.3.0/cadquery/cq.py#L1201-L1234)
  and [solid shell](https://github.com/CadQuery/cadquery/blob/2.3.0/cadquery/occ_impl/shapes.py#L2697-L2753)
  establish which stock and openings are used, the sign of thickness,
  the default arc join and the sealed cavity for an empty face list.
  ADR-0029 and `tests/fixtures/shells/` record the pinned behaviour.

- `Shape.scale` and `Shape.translate` (`cadquery/occ_impl/shapes.py`)
  establish world-origin uniform scaling and world-space displacement
  on a copy. `Vector.__neg__` (`cadquery/occ_impl/geom.py`) negates
  the component values. `Workplane.__init__` (`cadquery/cq.py`) uses
  world XY by default and puts the supplied object on the new stack.
  The scale and placement controls are recorded in ADR-0042 and
  `tests/fixtures/solid-scale/`. The scale replay uses the same frozen
  programs, STEP targets and upstream grades as the val and arris 0.13.0
  replays. The replay record joins those inputs by arm, official ID and
  program hash.
  [Scale replay](docs/reports/benchcad-vision2code-solid-scale.md)

- CadQuery 2.3.0's `Wire.makePolygon`, `Solid.extrudeLinear` and
  `Solid.makeBox` (`cadquery/occ_impl/shapes.py`) are exercised in the
  locked oracle. The probes cover explicit closure, malformed outlines,
  winding, signed displacement and the placed box dimension limit.
  ADR-0047 records the supported forms and the stage at which Gym
  refuses invalid inputs. Replay comparisons preserve the original
  program bytes, STEP targets and upstream grades.
  [Boundary fixtures](tests/fixtures/cq-wire/) ·
  [Replay report](docs/reports/benchcad-vision2code-cq-wire.md)

## Benchmark inputs and scorers

The reference capture tool implements the original CAD-Recode input
convention. The field metrics in `src/arris_gym/reward/_field.py` cite
the benchmark scorers used for comparison. No source code is copied.

- **CAD-Recode v1 input**. The authors' demo at revision
  `3d51f94d06fc602e155b332b162e31a93f678bab` supplies the mesh midpoint
  and scale, 256 area-weighted positions, oriented triangle normals,
  Z/Y/X sort order, float32 input and factor 50 for generated coordinates.
  The cloud capture implements that convention with a PCG64 seed per
  validation stem. Trimesh 4.6.1 supplies the referenced-vertex bounds
  and area-weighted triangle sampling conventions.
  [Pinned original demo](https://github.com/filaPro/cad-recode/blob/3d51f94d06fc602e155b332b162e31a93f678bab/demo.ipynb) ·
  [Trimesh bounds](https://github.com/mikedh/trimesh/blob/4.6.1/trimesh/base.py#L499-L516) ·
  [Trimesh sampling](https://github.com/mikedh/trimesh/blob/4.6.1/trimesh/sample.py#L14-L97) ·
  [ADR-0051](docs/adr/0051-freeze-complete-cad-recode-references-and-seeded-clouds.md)

- **CAD-Recode v1 checkpoint and decoding**. The original weights and
  generation settings are from `filapro/cad-recode` at
  `1e070ab9a4ccd56a768444ffb01732230548be45`. The Qwen2 tokenizer is from
  `Qwen/Qwen2-1.5B` at `8a16abf2848eda07cc5253dec660bf1ce007ad7a`.
  [The inference pins](tools/cadrecode_inference/settings.json) give SHA-256
  values for each downloaded asset and the original demo. The local decoder
  implements the demo's six-channel Fourier point encoder and replaces
  the prompt's 256 point slots with its projected embeddings. It keeps
  the float32 point encoder, bfloat16 Qwen2 weights and 768-token ceiling.
  It uses deterministic eager attention and PyTorch 2.7.1 with CUDA 12.8
  for the RTX 5090. The demo's GPU configuration uses FlashAttention 2
  and PyTorch 2.5.1 with CUDA 12.4. The captured prediction inherits the
  model and validation data's CC-BY-NC-4.0 licence as recorded in every row.
  [Pinned checkpoint](https://huggingface.co/filapro/cad-recode/tree/1e070ab9a4ccd56a768444ffb01732230548be45) ·
  [Pinned tokenizer](https://huggingface.co/Qwen/Qwen2-1.5B/tree/8a16abf2848eda07cc5253dec660bf1ce007ad7a) ·
  [Pinned original demo](https://github.com/filaPro/cad-recode/blob/3d51f94d06fc602e155b332b162e31a93f678bab/demo.ipynb) ·
  [Local proof](tests/fixtures/cadrecode-model/README.md)

- **CAD-Recode v1 metrics**. The first paper release (§§4.3–5.1) describes
  8,192 samples, the CD report multiplier, volume IoU and invalidity.
  At commit `3d51f94d06fc602e155b332b162e31a93f678bab`, the demo's
  metric cell gives the shared frame, squared directional means and
  pairwise mesh Boolean volumes. Its Dockerfile pins CadQuery commit
  `e99a15df3cf6a88b69101c405326305b5db8ed94`, Open CASCADE 7.7.2,
  Trimesh 4.5.3 and Manifold 3.0.0. The mesh grader uses the original
  demo's frame with the frozen reference transform and runs its
  Boolean operations on complete solids using Manifold 3.1.1. The
  `cadrecode-v1-demo-mesh-v2` grade computes exact signed volumes from
  the Boolean's oriented triangles at float64 vertex precision.
  The Chamfer draws use the original grade's seed domain.
  [Paper v1](https://arxiv.org/html/2412.14042v1#S4.SS3) ·
  [Pinned original demo](https://github.com/filaPro/cad-recode/blob/3d51f94d06fc602e155b332b162e31a93f678bab/demo.ipynb) ·
  [Demo environment](https://github.com/filaPro/cad-recode/blob/3d51f94d06fc602e155b332b162e31a93f678bab/Dockerfile) ·
  [ADR-0053](docs/adr/0053-grade-cad-recode-predictions-in-the-reference-frame.md) ·
  [ADR-0054](docs/adr/0054-reduce-cad-recode-mesh-volumes-exactly.md)

  The [validation comparison](docs/reports/cadrecode-validation-model-rescoring.md)
  records 968 single-attempt inputs and the frozen replay hashes. Its
  mesh grades use the demo-derived recipe above and keep the two graders'
  failures in the report denominators.

  The CAD-Recode author directs readers to Cadrille's `evaluate.py`.
  The last commit touching that file before the answer is
  `07f396735f8a225f3a0ecae27caab0791f5244c0`. It confirms the
  distance and volume formulas, uses per-prediction normalization
  and independent best-candidate metrics, and aggregates successful
  scores with optional CD trimming. The original paper run's exact
  validity predicate, seed streams, failed-row handling and per-row
  outputs are unverified. The pinned original repository contains
  the demo and Dockerfile. The synthetic validation split and its
  frozen inputs are distinct from the paper's test corpora.
  [Author's answer](https://github.com/filaPro/cad-recode/issues/9#issuecomment-3009044652) ·
  [Pinned Cadrille evaluator](https://github.com/col14m/cadrille/blob/07f396735f8a225f3a0ecae27caab0791f5244c0/evaluate.py)

  | Source bytes | SHA-256 |
  | --- | --- |
  | [arXiv v1 PDF](https://arxiv.org/pdf/2412.14042v1) | `d04e40d3edbe860cbcd2a35c461a497b6bcfff6de68892ded66eff961968801e` |
  | Original `demo.ipynb` | `73c91363a39d82ab50f241990fc179cd712e8c374db5d0b98ad1b98db19f5367` |
  | Original `Dockerfile` | `e8f7a14be6f8b4f5546783e9ba628b604f104bc9b058636849ed4ff0ee3131d0` |
  | Cadrille `evaluate.py` | `03e3d8c720d2a9f851e21676403034740d1ba18f63b19f451ea71d760d549873` |
  | [Trimesh 4.5.3 `sample.py`](https://github.com/mikedh/trimesh/blob/4.5.3/trimesh/sample.py) | `d6e81a7334b1ceebb7fd4add51704b0631a415bcb626165d84f52b41331e47ad` |
  | [Trimesh 4.5.3 `boolean.py`](https://github.com/mikedh/trimesh/blob/4.5.3/trimesh/boolean.py) | `7a51a989e0896049b0a533fbb3d8ee51ae9bef4596df1e38041655ab98b7fa11` |
  | [Trimesh 4.5.3 `graph.py`](https://github.com/mikedh/trimesh/blob/4.5.3/trimesh/graph.py) | `42246a04b240b9b0f2d61e6f289be910debbc5c238c175b29579949ddf3ed105` |
  | [Trimesh 4.5.3 `grouping.py`](https://github.com/mikedh/trimesh/blob/4.5.3/trimesh/grouping.py) | `f6eaf461f9a20f14833cc4ffd61b5d8e471a4238c63d4d390a28ed3c443d90a3` |
  | [Trimesh 4.5.3 `constants.py`](https://github.com/mikedh/trimesh/blob/4.5.3/trimesh/constants.py) | `c49d659f6035a2eb59c318a7884818ede68a85e642b091af9fa4beae8dfacb78` |

- **Cadrille validation clouds and frame**. The Cadrille point-cloud
  loader takes 8,192 surface draws and selects 256 XYZ points by farthest
  distance. The inference script configures a divisor of 100 for the
  position input on training and validation splits. The CAD-Recode
  version 1.5 notes document the corresponding generated coordinate
  range. Our validation input uses the full original CAD-Recode meshes,
  a separate seed per stem and a float64 CPU selection with explicit start
  and tie rules. Both checkpoints receive the same float32 bytes per stem.
  The two grades use the shared original reference frame and ADR-0053's
  seeded metric draws. Cadrille's evaluator normalizes predictions
  individually and offers trimmed Chamfer statistics. Original validation
  inputs and derived artefacts inherit CC-BY-NC-4.0.
  Cadrille replay builds the Manifold 3.1.1 source from the archive pinned
  in the root lock and uses the separately hashed Clipper2 1.5.2 archive.
  [ADR-0058](docs/adr/0058-freeze-cadrille-clouds-and-grade-in-the-reference-frame.md) ·
  [ADR-0059](docs/adr/0059-calibrate-the-cadrille-replay-deadlines.md) ·
  [Setup and source pins](tools/setup_cadrille_replay.sh)

  | Source bytes | SHA-256 |
  | --- | --- |
  | [Cadrille `dataset.py`](https://github.com/col14m/cadrille/blob/07f396735f8a225f3a0ecae27caab0791f5244c0/dataset.py) | `d4ab5f9d0f6e6fc84ec1d9b63ad6807150ffd6e844fccea37936913a18183e23` |
  | [Cadrille `test.py`](https://github.com/col14m/cadrille/blob/07f396735f8a225f3a0ecae27caab0791f5244c0/test.py) | `cbc3c96bcadb68ff632ce04e168340112640636d69dd860e9039b07b31ebb409` |
  | [CAD-Recode `CHANGELOG.md`](https://github.com/filaPro/cad-recode/blob/03e3262119b38939feaa44b8368ad8db99243d47/CHANGELOG.md) | `7742e3f581994f9f9d9b4c8cf59364d8c5a4e79ce9aea93016f1c315943cc0ee` |

- **BenchCAD** (MIT), `BenchCAD/BenchCAD-main` at commit
  `77fd16a80a4e5fc39964ee23b6cc3225beefac8f`:
  `benchcad_core/scoring/iou.py` (`_load_normalized_mesh`, `_vox_dense`,
  `iou_step_vs_step`) and `Vision2Code/scoring/composite_metrics.py`
  (`compute_iou`, `compute_chamfer`). Taken: the tessellation at 0.05, each
  mesh normalised to its own box (centre 0.5, longest side 1, refused below
  1e-9), the 64³ grid centred by shape in 68³ and cut where it overflows, an
  empty union scored 0, and Chamfer as the mean squared nearest distance both
  ways between 2,048 area-weighted samples per body. Their samples are
  unseeded; ours are seeded.
  Offline Vision2Code retry replay reproduces the text selection rules
  of `benchcad_core/scoring/exec_cq.py` (`extract_code`). Upstream grading
  independently checks the selected bytes with the pinned extractor.
- **trimesh** 4.12.2 (MIT), the sdist from PyPI: `trimesh/base.py`
  (`Trimesh.voxelized`), `trimesh/voxel/creation.py` (`voxelize`,
  `voxelize_subdivide`), `trimesh/remesh.py` (`subdivide`,
  `subdivide_to_size`), `trimesh/voxel/base.py` (`VoxelGrid.fill`,
  `VoxelGrid.matrix`), `trimesh/voxel/encoding.py` (a sparse encoding's
  shape), `trimesh/voxel/morphology.py` (`fill`, `fill_holes`) and
  `trimesh/sample.py` (`sample_surface`). Taken: a triangle with an edge over
  pitch / 2 cut into four at its edges' midpoints, at most 10 rounds; every
  corner of the triangles left rounded half to even to its voxel; the grid
  spanning the hit voxels' box; holes filled by
  `scipy.ndimage.binary_fill_holes` at its documented default structure
  (faces-only connectivity), here a flood from the border.
- `Workplane.rarray`, `Workplane.polarArray` and `Workplane.cutBlind`
  (`cadquery/cq.py`, with `_extrude` and `clean`): the grid's order (x outer,
  y inner) and centring, the circle's angles (a full turn split in `count`, a
  partial one in `count - 1`), each refusal's words and `cutBlind`'s order of
  refusals (no pending wire, zero depth, no solid). Confirmed on the oracle by
  `tests/fixtures/arrays/` and `tests/fixtures/cq/ok-rarray-*`,
  `ok-polar-array-*` and `ok-cut-blind-*`; ADR-0019.
- `Workplane.cutThruAll` (`cadquery/cq.py`, `occ_impl/shapes.py`): the
  solid lookup precedes wire lookup, and `dprism` cuts along the profile
  normal through the whole stock. The oracle's ring refusal is recorded in
  `tests/fixtures/profiles/` (ADR-0024 §A).
- `Workplane.edges`, `Workplane.fillet`, `Workplane.chamfer`, `ParallelDirSelector` and `SumSelector`
  (`cadquery/cq.py`, `selectors.py`, `occ_impl/shapes.py`: `_collectProperty`,
  `findSolid`, `DirectionMinMaxSelector`, `Mixin1D.Center`, `Mixin3D.fillet`,
  `Mixin3D.chamfer`):
  the candidates (each edge once, in the order first found, degenerate edges left
  out), an edge's centre of mass as its key, the parallel line test, the union
  of an `or`, the solid and edges a blend takes and each refusal's words.
  Confirmed on the oracle by `tests/fixtures/edges/` and `tests/fixtures/cq/ok-fillet-*`,
  `runtime-fillet-*`, `arris-refusal-fillet-*` and the `chamfer` fixtures
  (`ok-chamfer-*`, `runtime-chamfer-*`, `arris-refusal-chamfer-*`); ADR-0020.
- Where Open CASCADE puts a seam (`cadquery/cq.py`: `Workplane.cylinder`, `circle`,
  `hole`, `cboreHole`, `cskHole`, `polarArray`, `_computeXdir`; `occ_impl/shapes.py`:
  `Solid.makeCylinder`, `Edge.makeCircle`; Open CASCADE's `gp_Ax2` from a direction):
  each cylinder and circle made in the workplane's own axes, along +z for a cylinder
  or circle and -z for a bore, so its seam lies on the workplane's +x or -x; the
  turn `polarArray` gives each point. Confirmed on the oracle by the `seam-*`
  constructions of `tests/fixtures/edges/` and `tests/fixtures/cq/ok-chamfer-corpus-*`;
  ADR-0020's amendment.

The arris 0.14.0 pin replay uses the standalone rotation programs, STEP
targets and upstream grades. Its reduced CAD-Recode fixtures for stems
`366` and `394` retain the validation corpus's CC-BY-NC-4.0 licence.
The pinned CadQuery 2.3.0 and Open CASCADE 7.9.3.0 environment supplies
the independent measures.
[CI verification](docs/reports/arris-0.14.0.md#cross-architecture-verification) ·
[Pin report](docs/reports/arris-0.14.0.md) ·
[CAD-Recode data attribution](tests/fixtures/c2/cadrecode/)

The arris 0.15.0 replay uses the same captures, programs, predictions,
STEP files, clouds, oracle rows and upstream grades. The regenerated
tables retain their source attribution and licences. The retry
baseline selects a verified record for its arris version while the
captured retry history retains its diagnostic text.
[Pin report](docs/reports/arris-0.15.0.md) ·
[Native jobs and archive hashes](docs/reports/arris-0.15.0.md#native-jobs-and-artifacts)

The BenchCAD construction checks derive the clevis pin, shaft collar and
piston measures from the frozen source programs. The pull-handle checks
adapt the upstream released section integrals. The wing-nut
construction verdicts are the published arris 0.14.0 record. Gym validates
those independent measures with the published wheel and the committed
oracle reports.
[Published pull-handle integrals](https://github.com/arris-labs/arris/blob/v0.14.0/tests/fixtures/boolean/fuse-pull-handle-cylinder-tangency/analytic_handle.py) ·
[Published wing-nut evidence](https://github.com/arris-labs/arris/blob/v0.14.0/tests/fixtures/blend/benchcad-wing-fillet-corner/wing-verdicts.json)

- **Cadrille checkpoint decoding**. The Cadrille inference worker
  implements the point-cloud path from the pinned Cadrille model and
  inference code using the stock Qwen2-VL model and the separate Fourier
  projection tensors. The worker uses single-item, eager, greedy CUDA
  generation. Upstream selects FlashAttention 2 and its checkpoint
  generation config. The prompt, decoder settings, probe evidence and
  asset digests are recorded with the fixture. The checkpoints carry
  CC-BY-NC-4.0 and the Qwen2-VL processor carries Apache-2.0.
  [Cadrille model source](https://github.com/col14m/cadrille/blob/07f396735f8a225f3a0ecae27caab0791f5244c0/cadrille.py) ·
  [Fixture](tests/fixtures/cadrille/README.md) ·
  [Asset pins](tools/cadrille_inference/settings.json)

  | File | SHA-256 |
  | --- | --- |
  | Cadrille `cadrille.py` | `0338162cfb9f78981e63b48638935419e3d92c639bf2f97a9a191de96fca50b8` |
