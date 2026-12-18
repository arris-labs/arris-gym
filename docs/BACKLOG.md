# Backlog

One line per raw idea. Picking one up means `/idea` (needs thinking) or
`/plan` (obvious); the line is removed then — as is a line a roadmap cycle
has committed to, which now lives in `docs/ROADMAP.md` instead. Rejected
ideas keep one line below with the reason, so the same idea is not
re-brainstormed. A *measured* defect is not a raw idea: it goes under
[Findings](#findings) below, in the fixed shape.

- Consider revalidating durable Vision2Code retry observations with the pinned extractor and a fresh Gym worker when resuming a capture after an interruption.
- Consider validating echoed reasoning effort on official Vision2Code retry responses in addition to the probe checks.

- Before applying the compound capture audit to new cohorts, handle independent render and grade failures and test both partial outcomes.
- If upstream mesh settings diverge, compare world-space piece coverage across different triangulations before extending compound preflight beyond the frozen cohort.
- Revisit [Luna's `Solid.makeLoft`](ideas/solid-makeloft-luna-venturi.md) when the three-section prefix meets ADR-0005 for volume, area, centroid and bounds.
- `tools/cq_closed_forms.py`'s hook is an untyped `dict[str, object]` read back through `# type: ignore[assignment]` casts, and `_check_prisms` builds `_segments` only to raise while `hook_measures` builds it again; give the hook a frozen type and compute each once (found by the `lift-extrude-both` review)
- Possible: an oracle zygote killed by its warden or a timeout may leave itself orphaned (its child or the exec'd interpreter outliving the kill); reproduce on a killed zygote and check `/proc` for survivors (ADR-0013)
- `readable_roots` includes `sys.prefix`: for a system interpreter that is all of `/usr`, wider than the interpreter's own files; narrow it when a consumer runs a system Python
- BenchCAD 2.0 (`BenchCAD/benchcad-2.0-public` and `-core`, drawing → STEP, gated, licence "other") is not in the survey: read its terms before C3 and decide if it belongs among the re-scored benchmarks
- Census: a chain on a receiver it cannot place (`x = a.b().b()…`) keys each `?` call by its whole source prefix, so a hostile program can make `unknown` quadratic in size (4,000 calls: 32 M characters); decide a truncation of the key
- `rescore`'s `SLICE` and `TARGETS` defaults are paths relative to the repository root: an installed `arris-gym rescore benchcad` fails without `--slice` and `--targets`; resolve them from the package or require the flags
- `_cli.py`'s docstring names only `census`; `.github/workflows/ci.yml` comments cite deleted plans (`m0-sandbox`, `m5-rescore` step 9); `tools/check_layers.py` does not hold `rescore` against importing `train` (harmless until `train` exists)
- `radiusArc(tuple, num)` (834 BenchCAD calls) unlocks nothing alone: all 417 of its programs also need `sweep(call; isFrenet=bool)` (`pipe_elbow` 241), and `duct_elbow`'s 176 also need `rect`; lift `radiusArc` and `sweep` in one plan when `sweep` comes up on the reach curve (measured 2026-11-13, curve item 41; plans/lift-sphere)
- File with arris (SEED.md §10.6) whether a public `Model` reset or id-stable `read_body` would help consumers; the batch `classify_points` and cone-against-cone asks are filed (`../arris/docs/ideas/`)
- Compare `step_sha256` across machines: regenerate the slice's STEPs on the second architecture (ADR-0011 does not claim OCCT is equal across machines)
- `Score` does not check that an `ok` score's `reward` equals `combine(terms, config)`; a validator would refuse a forged one
- `sandbox/_zygote_main.py` imports `reward._job` to register the score handler, an edge `tools/check_layers.py` does not hold: allow only that module or register through a plugin point
- `fidelity/_oracle.py` imports the private `sandbox._run.ended` and `sandbox._zygote.Outcome`, so the public `parse_outcome` takes a private type: give `sandbox` a public outcome type or move the parse
- A crash on both sides is `agree` under ADR-0006, so it never reaches the arris report; decide whether `arris_rows` lists every arris `crash` regardless of outcome (gym.md: an arris crash goes to arris as a fixture candidate)
- `tools/check_layers.py` sees `import`, `from` and literal `importlib.import_module`; a computed name evades it, as it would evade any static check
- Consider removing the private `_standalone_cylinder` flag now that no consumer reads it except to carry it forward when copying a solid.
- Assert matching locked-oracle STEP digests and recorded program hashes for the frozen Vector and tuple Bonsai probes in the [offline replay test](../tests/test_benchcad_workplane_translate_vector_replay.py).
- Revisit other `Solid.makeCone` forms when a frozen prediction needs them. The subset supports explicit placement through the five-argument form in ADR-0045.
- Revisit positional `cq.Plane` with `cq.Vector` arguments if a future cohort needs the form. It is the first blocker on three upstream export errors in the [explicit plane replay](reports/benchcad-vision2code-cq-plane.md#changed-records-and-first-blockers).
- Decide whether to admit bare `cq.Workplane()`. C2 deferred this form.
  It is the first `unsupported_api` on 15 calibration programs in
  `tests/fixtures/fidelity/`, as checked by `tests/test_cq_calibration.py`.
- `tests/fixtures/cq/arris-refusal-three-point-arc-near-chord` keeps as expected a case the oracle builds and arris refuses (an arc 1e-8 off a chord of 2); gym.md wants such a case as an xfail `regression/` fixture with the desired `ok`: move it when the kernel's threshold is next read
- `cq/_workplane.py` `_uv` takes a `str.format` template for its refusal message; pass the call's name and build the message inside it
- arris 0.11.1 returns a top face with intersecting loops when two round posts sit on a box with footprints tangent to opposite edges. The same case predates sketches and is held by `regression/cq-rarray-posts-tangent-to-box`.
- Determine when CadQuery preserves a torus seam after a cut, then preserve those faces in `cq` (`regression/cq-workplane-on-a-cut-torus-crossing-its-seam`).
- Verify full-revolve seam placement for rotated frames with floating-point roundoff. A rotated cylinder's two-rim chamfer is held by `regression/cq-rotated-full-revolve-seam` (ADR-0020).
- Measure CadQuery's join tolerance before admitting near-coincident endpoints in `Sketch.assemble` (`regression/cq-sketch-assemble-near-endpoints` holds a 1e-8 gap that CadQuery joins).
- CadQuery's context is shared along a chain. The subset keeps pending
  sections on each branch (ADR-0026). Plane changes on slots, nested
  profiles, multiple visible wires and open paths end `unsupported_api`.
  Other limits include `moveTo`, `union` and `cut` on a visible pending
  wire, `shell` on a visible pending wire or drawn path, `box` on a
  drawn path, sketch or solid, `circle` on an unsupported stack and
  `polyline` with fewer than two points. Lift these in the knee's bundle
  order where written.
- `FIXTURE_DEADLINE` (60 s, `tests/fixture_cases.py`) hides a fixture's slowdown up to 12x past `run`'s 5 s default that users get: record each `ok` fixture's runtime or assert a bound so a speed regression shows; and `tests/test_regression.py` would run a future `timeout` regression fixture to 60 s five times, not to `TIMEOUT_DEADLINE`
- `cq`'s `workplane()` on a compound puts the plane at arris's centroid, while CadQuery uses Open CASCADE's `Center()`, which can be wrong for a compound (`cq/ok-compound-occt-centroid`): the two planes differ in that construction; add a fixture with a closed form if a corpus program reaches it
- `show_object(x, color=...)` ends `runtime` (a `TypeError` from the builtin's signature) where the goal says an out-of-subset form is `unsupported_api`: route the builtin's form through `cq/_forms.py`
- `cq/_forms.py` `kind_of` decides the "call" kind by class name, so a program's own `class Vector` passes the form check, and `transformed(rotate=cq.Workplane("XY"))` ends `unsupported_api` as `Workplane.z`: decide by type
- `test_regression.py`'s strict `xfail(raises=AssertionError)` also covers the `sandbox.executions == REPEATS` assert, so a cache-hit bug would pass as the expected failure; and `fixture_cases.load`'s faces guard has no test
- Face counts in `tests/fixtures/cq/ok-*` are what arris produces (carried, ADR-0005), while gym.md says expected values never come from arris-gym's output: settle with the rule's author whether `faces` may be recorded for a fixture whose other measures are closed-form
- `sandbox/_program.py` imports the private `arris_gym.cq._result`. `tests/test_cq_calibration.py` carries literal tolerances (`rel=1e-12`, `abs=1e-9`) and plan history in its docstring.
- Canonical JSON is hand-rolled in `_cli.py` `run_census` and `fidelity/_reach.py` `ReachReport.to_json` though `census._report._canonical` exists: use one
- `run_census` picks the slice by `if info == benchcad.INFO` instead of a field on the `CORPORA` entry
- `cylinder` on a solid, a path or a sketch ends `unsupported_api` before its height and radius are checked, so `box(1,1,1).cylinder(-1, 1)` is `unsupported_api` where CadQuery ends `runtime`; check the dimensions first if a corpus program reaches it
- The `occt_wrong` verdicts for the tee and hook families rest on a closed form checked only against arris and its quadrature; add a limiting case with an elementary answer (branch radius equal to the main radius, a hook with no cylinder overlap) so the check is independent of both kernels
- `cq`'s `polygon(2, d)` ends `runtime` where CadQuery 2.3.0 builds a zero-volume solid its checker passes (`ok`): an in-subset `cq_bug` (ADR-0012), held by `regression/cq-polygon-two-sides` (strict `xfail`); the census cannot see a literal, so the form cannot leave the subset for it alone: build the out-and-back prism in `cq`, and ask arris (`../arris/docs/ideas/`) if the kernel refuses a zero-volume solid (plans/lift-polygon step 2)
- `faces` with a plane name (`"XY"`, `"YZ"`, `"XZ"`): 332 BenchCAD programs (`circlip` 182, `snap_clip` 150) all unlocked by it; CadQuery's `DirectionSelector` on a diagonal, not one of the knee's 35 items (plans/lift-edges-and-blends, non-goals)
- `pushPoints` of `Vector` or `Location`, `cboreHole` and `cskHole` with `depth=` or `clean=`, `hole` with a positional depth, `rarray(center=)`, `polarArray(fill=, rotate=)`, `cutBlind(clean=, both=, taper=)` and `cutBlind` up to a face: lifted when a corpus program writes them
- Extend nonzero `extrude(taper=)` to multiple pending profiles, polygons, slots, paths,
  finalized sketches or a carried wire with a different normal when a corpus
  writes those contexts. The oracle observations are in ADR-0027.
- Preserve the axis vertices of `mirrorY()` sections for lofting when a corpus writes that combination (ADR-0028).
- Revisit the 392 deferred gear lofts when arris exposes explicit section parameters and checks lofts with many curved sides within the corpus deadline (ADR-0012 and ADR-0026).
- Revisit the default outward and inward reentrant shell joins when arris offers arc joins (ADR-0029, consumer request in `../arris/docs/ideas/arc-joins-for-shell-offsets.md`).
- Investigate the three-way rectangular overlap in `regression/rects-three-way-overlap`, where arris refuses the union and the oracle builds an invalid part. No in-subset BenchCAD row shows it. The consumer report is `../arris/docs/ideas/fuse-three-overlapping-boxes.md`.
- Profile the BenchCAD sprocket program and body workers. The 30 s replay
  hit 55 timeouts on x86-64 and 28 on aarch64. All affected rows reproduce
  their committed results at 240 s, with a slowest four-worker observation
  of 60.54 s on x86-64 and 45.25 s on aarch64. The timing depends on load,
  so the named corpus rows and probes in ADR-0030 preserve the regression
  evidence. The consumer report is
  `../arris/docs/ideas/benchcad-through-cut-body-check-and-blends.md`.
- Investigate the converged oracle trim integral of `regression/oracle-slotted-ring-boundary`, which differs from its construction by 2.36e-8 relative in volume. The fixture is strict `xfail` and no verdict relies on it.

- `cq` seam placement and closed-form tool hardening (plans/lift-edges-and-blends review): `_placed_key` tests `info.axis[axis] != 0.0` exactly where the rest of the function uses `angular_tolerance` (a cylinder on a `transformed` plane loses its seam placement and ends `unsupported_api`); `_closed_form_job` catches every `ValueError`, so a bug inside a closed form reads as "another arrangement" (a dedicated exception); `_with_seams` mutates a workplane after it is derived (safe today, fragile).
- The finer `faces` estimate pass tessellates at a chord of 1e-7 of the diagonal: measure its cost on large curved faces, since a slow machine turns it into a `timeout`, the one status wall-clock time may change.
- Replay the frozen BenchCAD Vision2Code inputs after arris C13 ships and compare all rows with the [pilot](reports/benchcad-vision2code-baseline.md).
- Assign separate CPUs to concurrent BenchCAD grading workers when available. Their current isolation chooses the lowest CPU in each thread’s affinity. Sharing a CPU delayed the expansion runs, and one lobed knob crossed the scoring deadline in the frozen run. [Grading evidence](../tests/fixtures/benchcad-vision2code/expansion/README.md#grading-evidence)

## Findings

A defect a run measured, one block each:

```
### <slug>
- What: …
- Where: module, file, function
- Seen: run / commit / corpus revision / program id / date
- Reproduce: the command that replays it
- Measured: the numbers
- State: raw | measured | regression/<slug> | fixed
```

### cadrille-sft-296-sketch-union

- Gym rejects the union of an extruded curved sketch and a disjoint
  cylinder with self-intersecting loops and face intersections. The
  CadQuery oracle accepts two solids on the reduced program.
- Observed in the Cadrille SFT replay at `abf1a284`, CAD-Recode validation
  revision `17d554bbc50a23de6cf6a742a3e0ed867f000153`, stem 296.
- Reproduce with `uv run --locked --offline pytest -rx tests/test_regression.py -k cadrille-sft-296`.
  The strict xfail requires the program to pass the checker and agree with
  the oracle's solid count and measures.
  [Reduction and oracle report](../tests/fixtures/regression/cadrille-sft-296-sketch-union/)

### cadrille-mesh-coincident-prism

- Fix the mesh IoU calculation for coincident solids with differently
  triangulated surfaces. Manifold 3.1.1 gives an intersection larger than
  the two input volumes in the [reduction](../tests/fixtures/regression/cadrille-mesh-coincident-prism/).
- Observed in the Cadrille SFT replay pinned at `0cfb90d3`, CAD-Recode
  validation revision `17d554bbc50a23de6cf6a742a3e0ed867f000153`, stem 685.
  Oracle mesh capture succeeds and exact Gym IoU is 1. Mesh IoU records
  `failed` with `the mesh pair has an IoU outside [0, 1]`.
  [Replay row](../tests/fixtures/cadrille/replay/rows.jsonl#L634)
- Reproduce with `uv run --locked --offline pytest -rx tests/test_cadrecode_model_controls.py -k coincident_prism`.
  The strict xfail requires mesh IoU 1 for two triangulations of the same prism.

### cadrille-sft-779-curved-cutout

- Gym refuses an extruded curve and circular cutout with an internal
  arrangement error. The CadQuery oracle accepts one solid on the reduced
  program.
- Observed in the Cadrille SFT replay at `abf1a284`, CAD-Recode validation
  revision `17d554bbc50a23de6cf6a742a3e0ed867f000153`, stem 779.
- Reproduce with `uv run --locked --offline pytest -rx tests/test_regression.py -k cadrille-sft-779`.
  [Reduction and oracle report](../tests/fixtures/regression/cadrille-sft-779-curved-cutout/)

### workplane-clean-body-deadline

- One x86-64 [CI gate](https://github.com/arris-labs/arris-gym/actions/runs/49518135426)
  at `982f3dff` on 2026-12-15 reported a 5 s body worker timeout for
  `lobed_knob_007894_s20260505` in the [expansion](../tests/fixtures/benchcad-vision2code/expansion/README.md)
  on BenchCAD revision `5919f578ab09ec283603a082fab07c7639ab56eb`.
- Replay with `uv run --locked pytest 'tests/test_benchcad_workplane_clean_replay.py::test_cleanup_scores_each_changed_program_offline[expansion/gpt-6.1-terra]'`.
  The existing fixture requires an exact match to the frozen rows.
- Measured once. The isolated test and [repeat comparisons](reports/split-gate.md#final-verification)
  passed. Investigate runner load and worker timing if it recurs.

### arris-cone-revolve-short-profiles

- What — a full cone revolve refuses short axial or radial profile segments
  that the locked oracle accepts.
- Where — arris 0.13.0, `Sketch.revolve` profile validation.
- Seen — the constructed controls in the [solid fuse probe](../tests/fixtures/solid-fuse/).
- Reproduce — `uv run --locked pytest tests/test_regression.py -k arris-cone-revolve`.
- Measured — a radius or height of `1e-7` refuses on segment length. A cone
  of height `2e-7` refuses on profile area and one of height `2.1e-7` agrees
  with the oracle under ADR-0005.
- State — strict regressions `arris-cone-revolve-short-radius`,
  `arris-cone-revolve-short-height` and `arris-cone-revolve-thin-profile`.
  Evaluate the profile length and area tests on these closed forms in arris.

### arris-rotated-cylinder-cap-bounds

- What — a rotation about a circular cylinder's own axis can make the reported bounds too wide.
- Where — arris 0.13.0, bounds of planar circular caps after rigid motion.
- Seen — [ADR-0043](adr/0043-cq-workplane-rotate-turns-the-current-solid-about-a-world-line.md) world-axis rotation controls.
- Reproduce — `uv run --locked pytest tests/test_regression.py -k arris-rotated-cylinder-cap-bounds`.
- Measured — a radius-2 cylinder turned 45° about its own axis reports radial limits of approximately ±2.828427. The closed-form limits are ±2.
- State — arris 0.14.0 passes [regression/arris-rotated-cylinder-cap-bounds](../tests/fixtures/regression/arris-rotated-cylinder-cap-bounds/) with radial limits of ±2.

### arris-rotate-axis-norm-range

- What — the native rotation axis normalization can overflow or underflow on finite nonzero directions.
- Where — arris 0.13.0, `Solid.moved` with an extreme finite direction.
- Seen — [ADR-0043](adr/0043-cq-workplane-rotate-turns-the-current-solid-about-a-world-line.md) world-axis rotation controls and retirement review.
- Reproduce — `uv run --locked pytest tests/test_regression.py -k arris-rotate-axis-norm`.
- Measured — a direction of length `1e300` yields identity. Lengths `1e-160` and `1e-162` give an invalid body and a zero-axis refusal respectively. The CadQuery adapter rescales these directions.
- State — all three native rotation controls pass on arris 0.14.0. [Overflow](../tests/fixtures/regression/arris-rotate-axis-norm-overflow/), [subnormal square](../tests/fixtures/regression/arris-rotate-axis-norm-subnormal/) and [square rounded to zero](../tests/fixtures/regression/arris-rotate-axis-norm-underflow/), draft in the arris repository at `docs/ideas/rigid-motion-axis-norm-overflow.md`.

### arris-scale-provenance-lookup

- What — `Provenance.modified_from` can miss a bulk mapping when called with an equal edge or vertex handle enumerated from the source body.
- Where — arris 0.13.0, after native uniform scale or rigid translation.
- Seen — [ADR-0042](adr/0042-cq-solid-scale-copies-about-the-world-origin.md) placed box control, 2026-12-03.
- Reproduce — `uv run --locked pytest tests/test_regression.py -k arris-scale-provenance-lookup`.
- Measured — 9 of 12 edges and 8 of 8 vertices miss in the placed box. The bulk map and face tags are intact.
- State — arris 0.14.0 passes the reduced edge and vertex lookup assertions. [Regression](../tests/fixtures/regression/arris-scale-provenance-lookup/).

### cq-split-cylinder-cap-chamfer

- What: a parallel-edge selection after cutting a cylinder cap includes an interior edge of the split cylindrical surface. The chamfer refuses that tangent dihedral.
- Where: `cq.Workplane.edges("|X").chamfer(0.25)` after a cut in arris 0.12.0.
- Seen: `split-plain-parallel.py` in the constructed controls at `a697ddf` (ADR-0040).
- Reproduce: `uv run --locked pytest --runxfail tests/test_regression.py -k cq-split-cylinder-cap-chamfer`.
- Measured: the locked oracle bevels the two straight boundary edges and builds one solid of volume 117.10221651834222 and area 151.01116357904397. The Gym control with explicit cleanup agrees.
- State: strict regression [cq-split-cylinder-cap-chamfer](../tests/fixtures/regression/cq-split-cylinder-cap-chamfer/). The arris roadmap already tracks same-domain face merging.

### cq-solid-clean-split-boundaries

- What — The pinned wheel retains a split cylindrical side. Cleanup can unify selection for the current body. Joined boundary blends and the oracle's retained merge through subsequent subtraction still differ.
- Where — Standalone cleanup on a split cylinder in arris 0.13.0 and CadQuery 2.3.0.
- Seen — The [standalone cut probe](../tests/fixtures/solid-cut/) on top of `abecaa2`.
- Reproduce — `uv run --locked pytest --runxfail tests/test_regression.py -k cq-solid-clean`.
- Measured — The oracle merges five faces to four. It bevels the joined rim, chamfers with no edge filter and retains the merged side through a second cut. Gym keeps the original faces, refuses the joined boundary and selects an interior tangent edge after the new cut. Cleaning that new solid recovers the parallel-edge chamfer.
- State — Strict regressions [split topology](../tests/fixtures/regression/cq-solid-clean-split-topology/), [joined rim](../tests/fixtures/regression/cq-solid-clean-joined-rim/), [unfiltered blend](../tests/fixtures/regression/cq-solid-clean-unfiltered-blend/) and [new cut](../tests/fixtures/regression/cq-solid-clean-after-new-cut/).

The kernel consumer idea records the measured need for same-domain face
merging and usable joined boundaries.
[Arris consumer idea](../../arris/docs/ideas/unify-same-domain-body-faces.md)

### arris-box-oracle-minimum

- What — The body checker reports zero signed area on four faces of a thin
  box that the locked oracle admits.
- Where — `arris.build.Solid.box` and the body checker on arris 0.13.0.
- Seen — [ADR-0047 boundary probe](../tests/fixtures/cq-wire/).
- Reproduce — `uv run --locked pytest --runxfail tests/test_regression.py -k arris-box-oracle-minimum`.
- Measured — Width `nextafter(1e-7, inf)` with the other sides 3 and 4.
  The closed form and locked oracle give one six-face solid.
- State — [Strict regression](../tests/fixtures/regression/arris-box-oracle-minimum/).
  Filed with arris in `../arris/docs/ideas/box-checker-thin-face-area.md`.

### oracle-empty-cut

- What — The oracle worker crashes when it measures an empty compound.
- Where — `Bnd_Box.Get` in `tools/oracle/worker.py` with cadquery-ocp 7.9.3.0.
- Seen — Complete removal in the [standalone cut probe](../tests/fixtures/solid-cut/) on top of `abecaa2`.
- Reproduce — `uv run --locked pytest -m oracle --runxfail tests/test_oracle_worker.py -k empty_boolean`.
- Measured — Subtracting a box from itself leaves zero solids. The worker exits when `Bnd_Box.Get` raises `Bnd_Box is void`.
- State — Strict regression [oracle-empty-cut](../tests/fixtures/regression/oracle-empty-cut/).

### cq-polygon-on-slab-fuse

- What: arris refuses to fuse an offset hexagonal prism to the coplanar top of a slab.
- Where: `arris.build.Solid.fuse` in arris 0.12.0, reached by `cq.Workplane.extrude`.
- Seen: the polygon property in the Workplane.clean CI preparation at `cc7d429`.
- Reproduce: `uv run --locked pytest tests/test_regression.py -k cq-polygon-on-slab-fuse`.
- Measured: the locked oracle builds one solid of volume 171.7319378918923 and area 244.75. The native fuse and the `cq` program give the same `OpUnsupportedError`. Moving the prism to the centre clears the refusal in the original 40 × 40 slab.
- State: strict regression [cq-polygon-on-slab-fuse](../tests/fixtures/regression/cq-polygon-on-slab-fuse/). Filed with arris in `../arris/docs/ideas/fuse-offset-hexagonal-prism-on-slab.md`.

### step-compound-volume

- Fix volume additivity when the pinned wheel combines the two separated
  chamfered plates from the BenchCAD export `hollow_tube_013566_s20260505`
  at revision `5919f578ab09ec283603a082fab07c7639ab56eb`. The residual
  appears before body serialization, and ADR-0048 keeps the target
  ineligible. [Strict regression](../tests/fixtures/regression/step-compound-volume/)

### compound-omission-iou

- What — The exact-route IoU of a unit cube against a target containing
  that cube and a separated unit cube rounds to `0.49999999999999994`
  with arris 0.14.0. The closed form is 0.5 for either omission.
- Seen — Step 7 of the compound STEP targets plan.
- State — The strict regression asserts 0.5 for both candidates.
  [Omission regression](../tests/fixtures/regression/compound-omission-iou/)

### compound-impeller-check-deadline

- What — The body worker for `impeller_007795_s20260505` hit the default
  deadline on a timing replay after succeeding in the full replay.
- Seen — Step 8 of the compound STEP targets plan, BenchCAD code_gen
  revision `5919f578ab09ec283603a082fab07c7639ab56eb`, at `fe6a5ea`.
- State — The strict regression compares the saved replays. ADR-0049 sets
  a separate deadline for benchmark replay.
  [Timing regression](../tests/fixtures/regression/compound-impeller-check-deadline/)

### compound-target-kernel-failures

- What — The longer compound replay exposes failed allocations on 51
  torsion spring targets, four internal worm screw refusals, and changed
  volume or centroid after combining separated pieces on 11 targets.
- Seen — Step 9 of the compound STEP targets plan, using arris 0.14.0.
- State — The reader counts and rejects these failures. The regressions
  exercise the frozen STEP inputs and require checked geometry or a typed
  target verdict as appropriate.
  [Regression fixtures](../tests/fixtures/regression/compound-target-kernel-failures/) ·
  [Timing evidence](reports/benchcad-compound-step-targets.md#deadline-calibration) ·
  [Arris consumer idea](../../arris/docs/ideas/benchcad-compound-target-kernel-failures.md)

### cadrecode-step-readback-and-contact

- What — Two CAD-Recode references whose programs agree in C2 are
  refused during STEP import with an open face loop. Three further
  STEP targets reach native refusals before their touching components
  are classified.
- Seen — Both one-worker reference replays on arris 0.14.0.
- State — The reduced open-loop fixtures require checked STEP readback
  with matching measures. The reduced contact fixtures require the
  ordinary touching exclusion under ADR-0048.
  [Local profile](../tests/fixtures/cadrecode-references/local-profile.json) ·
  [Arris consumer idea](../../arris/docs/ideas/cadrecode-step-readback-and-contact.md) ·
  [Open loops](../tests/fixtures/regression/cadrecode-step-open-loops/) ·
  [Contact](../tests/fixtures/regression/cadrecode-compound-contact/)

### benchcad-voxelization-lobed-cap

- What: the pinned upstream scorer catches a voxelization `MemoryError` and returns zero for a lobed solid.
- Where: BenchCAD `iou_step_vs_step`, under the locked oracle environment and the ADR-0032 address-space limit.
- Seen: Luna prediction `lobed_knob_001098_s20260505` in the [matched grading run](../tests/fixtures/benchcad-vision2code/matched/README.md#grading-evidence) at `62c4277`.
- Reproduce: run the [oracle regression](../tests/fixtures/regression/benchcad-voxelization-lobed-cap/README.md) with the pinned upstream checkout.
- Measured: the captured candidate returns 0.0000 against the frozen target. The reduced two-lobe solid also returns 0.0000 against itself, where its expected IoU is 1.
- Also seen in the `Solid.fuse` evaluation on 2026-12-04. Luna's frozen `lobed_knob_002911_s20260505`, `lobed_knob_008476_s20260505` and `lobed_knob_008970_s20260505` each reproduce the upstream zero after a caught `MemoryError` on candidate voxelization under the same limit. [Frozen grades](../tests/fixtures/benchcad-vision2code/matched/gpt-6-luna/upstream.jsonl).
- State: strict oracle regression `benchcad-voxelization-lobed-cap`.

### oracle-shell-measures

- What: the oracle's reported measures differ from the construction after
  enclosure floor fillets and after chamfered tray shelling or through-cuts.
- Where: CadQuery 2.3.0 and Open CASCADE 7.9.3.0 mass properties as reported
  by `tools/oracle/worker.py`.
- Seen: the 330 BenchCAD shell stems at `8f2be71`, corpus revision
  `5919f578ab09ec283603a082fab07c7639ab56eb`, including
  `enclosure_001465_s20260505` and `sheet_metal_tray_017786_s20260505`.
- Reproduce: the command and operation counts in the
  [shell replay](../tests/fixtures/c2/benchcad/shell-replay/README.md).
- Measured: 11 enclosure and 51 tray rows exceed the agreement tolerance.
  Remeasuring their oracle STEP exports agrees with all 62 arris builds.
- State: strict regressions `oracle-shell-floor-fillet`,
  `oracle-shell-chamfered-rim-volume` and `oracle-shell-tray-through-cut`.
  All 62 rows have checked `occt_wrong` verdicts under ADR-0006.

### inward-shell-offset-limits

- What: arris refuses inward shell offsets on a fused box with coplanar
  subdivisions and on a chamfered box whose cavity closes below the
  selected face.
- Where: arris 0.12.0, `Solid.shell`.
- Seen: the `lift-shell` review at `74949a6`. The two constructions
  are outside the 330 BenchCAD shell stems.
- Reproduce: `uv run --locked pytest --runxfail tests/test_regression.py -k 'shell-fused-box or shell-vanishing-rim'`.
- Measured: the fused box gives `OpInternalError` where the oracle
  builds an open shell of volume 384 and area 820. The chamfered box
  gives `OpDegenerateError` where the oracle builds a sealed cavity
  in a solid of volume 198.3942509939 with two shells.
- Both `shell-fused-box` and `shell-vanishing-rim` pass their construction
  checks on arris 0.14.0.

### draft-bounds-and-short-sections
- What: oblique draft bounds enclose more than the trimmed geometry. Drafts
  with a very short wedge or cap edge can fail section validation.
- Where: arris 0.12.0 `bounds`, `Sketch.revolve`, `Sketch.loft` and
  `Sketch.extrude`, through `Workplane.extrude(taper=)` (ADR-0027).
- Seen: oracle and closed-form comparisons on 2026-11-26, ADR-0027.
- Reproduce: `uv run --locked pytest --runxfail tests/test_regression.py -k cq-draft`.
- Measured: largest bound excesses of about 0.01745 for a tilted cone,
  0.03280 for a tilted 4 × 3 inward draft and 0.36603 for an in-plane
  rotated outward draft. A cap or wedge below the kernel's tolerance
  produces its typed refusal.
- On arris 0.14.0 the three draft bounds checks pass. The two near-apex
  caps and the shallow outward wedge remain strict xfails. Reported in
  `../arris/docs/ideas/analytic-draft-bounds-and-short-sections.md`.

### occt-compound-centroid
- What: Open CASCADE's centroid of a compound of two disjoint boxes is wrong in one solid order: a 2 × 2 × 2 box at the origin united with a 2 × 4 × 4 box centred on (5, 0, 1) reports (4.725, 0, 0.975), where the closed form and arris give (4, 0, 0.8); volume, area and bounds are right
- Where: `tools/oracle/worker.py` `_measures`, `BRepGProp.VolumeProperties_s` with its default `OnlyClosed = false`, OCP 7.9.3.0; with the solids reversed, `OnlyClosed = true` or `GProp_GProps.Add` over the solids it is right
- Seen: plans/in-subset-cq-bugs step 9, probing compounds for ADR-0016, 2026-11-13
- Reproduce: `uv run --locked pytest tests/test_cq_compound.py -k compounds_centroid`.
  The recorded report is `tests/fixtures/cq/ok-compound-occt-centroid/oracle.json`.
- Measured: 1 of 7 two-box compounds probed; the 5 CAD-Recode compound programs and the other compound fixtures give the closed form
- State: a recorded `occt_wrong` verdict by its closed form (`verdict.json`); the worker is unchanged, since re-measuring could change committed oracle bytes for compound rows: a change of the oracle for its own plan

### oracle-nondeterministic-step
- What: the oracle's report of one program is not the same bytes run to run: the STEP's SHA-256 and the last digits of centroid, volume and area move, status, solids and faces do not; the same program on the same code returns the baseline's bytes on some runs and not on others
- Where: `tools/oracle/worker.py` on an oracle zygote (ADR-0013), CadQuery 2.3.0 / OCP 7.9.3.0: Open CASCADE's boolean, chamfer and shell build order follows memory addresses (address-space layout, and a job's position on its zygote)
- Seen: plans/in-subset-cq-bugs step 10, `tools/cq_corpus.py --corpus benchcad` re-run against the committed baseline rows, BenchCAD `5919f578ab09ec283603a082fab07c7639ab56eb`, 2026-11-13
- Reproduce: load `hollow_tube_000907_s20260505` from the pinned corpus
  using `census.benchcad.read()`. Pass 16 copies of its program text to
  `tools/oracle_run.py`'s `run_many` with four workers and compare
  `step_sha256`. On 2026-11-27, all 16 reports were `ok` with two distinct
  STEP hashes.
- Measured: 214 of 17,900 rows differ, all in 8 families (`sheet_metal_tray` 101, `washer` 49, `spacer_ring` 32, `snap_clip` 13, `ratchet_sector` 11, `hollow_tube` 3, `spline_hub` 3, `parallel_key` 2), measures at most 4e-13 relative; none of their fidelity rows moved, so the table digest does not depend on it; the committed rows are the baseline's. Turning address-space randomisation off and starting a fresh zygote per program would make one machine repeat its bytes, not two machines agree
- State: [ADR-0030](adr/0030-c2-fidelity-replays-committed-oracle-reports.md) keeps STEP hashes and full-precision measures in the committed reports. [Run 45990557026](https://github.com/arris-labs/arris-gym/actions/runs/45990557026) reproduced each corpus's fidelity digest on x86-64 and aarch64 by replaying those reports. Live oracle repeatability remains open.

### oracle-show-object-display-keywords

- What: the `cq` worker accepts `name=` on `show_object`, but the oracle
  ends `runtime` with `TypeError: list.append() takes no keyword arguments`.
- Where: `sandbox/_program.py`'s `_show_object` accepts display metadata.
  `tools/oracle/worker.py` binds `show_object` to `list.append`.
- Seen: C2 drift review, 2026-11-28, arris 0.12.0 and CadQuery 2.3.0.
- Reproduce: run `import cadquery as cq` followed by
  `show_object(cq.Workplane('XY').box(1, 2, 3), name='part')` with
  `run(..., dialect='cq')` and `tools/oracle_run.py`'s `run_many`.
- Measured: the candidate gives `ok` and the oracle `runtime`. Both give
  `ok` when `name='part'` is removed. The pinned corpora use positional
  `show_object(result)` or assign `r`.
- State: measured. The reduced box can hold the shared result selection
  convention under ADR-0015 when the oracle's display signature is reviewed.

### fuse-tangent-and-point-contacts
- What: arris refuses a `fuse` whose operands touch along a line (two parallel cylinders, a box and a cylinder tangent to its face, a horizontal cylinder's end disc tangent to a vertical one) or at a point (a cone frustum's rim and a box), and for two of the shapes the refusal is an internal error (`OpInternalError`, "kernel bug: the face arrangement is not a subdivision"); Open CASCADE builds each as a compound of two solids or one solid, matching a closed form
- Where: arris 0.10.0 and 0.11.1 `Solid.fuse`, reached by `cq`'s `Workplane.union`
- Seen: plans/lift-cylinder step 5, the in-subset rows no rule could class once `cylinder` was lifted, BenchCAD `5919f578ab09ec283603a082fab07c7639ab56eb`, 2026-11-13
- Reproduce: `uv run --locked pytest --runxfail tests/test_regression.py
  -k "tangent-end-disc or cone-box-rim-point-far-side"`.
- Measured: `cotter_pin` 159 of 159 (tangent cylinders, the first union; their oracle report is `invalid`), `hinge` 61 of 61, `pull_handle` 176 of 176 (`OpInternalError`), `bucket` 3 at +x (`OpDegenerateError`, "shells would touch along an edge or at a vertex") and 3 at -x (`OpInternalError`, "a hole of f9 lies inside no region"); the oracle's volume and area equal each shrunk fixture's closed form to 1e-9 or better
- State: on arris 0.12.0, `cq-tangent-cylinders`, `cq-tangent-cylinder-and-box` and `cq-cone-box-rim-point` pass. On arris 0.13.0, `cq-cone-box-rim-point-far-side` passes and `cq-tangent-end-disc` remains a strict `xfail`. On arris 0.14.0 the tangent end-disc fixture and the pull-handle cohort build. The six bucket rows agree with the frozen oracle. The 159 `cotter_pin` rows refuse at the head union and cite `cq-cotter-pin-self-contact` or `cq-cotter-pin-tangent-faces`. [Pin report](reports/arris-0.14.0.md#benchcad)

### fuse-cylinder-bridge-over-tangent-pair

- What — arris 0.13.0 fuses two tangent cylinders into a compound, then refuses to fuse a third cylinder that overlaps both pieces.
- Where — `arris.build.Solid.fuse`, also reached through `Workplane.union`.
- Seen — Matched GPT-6 Luna `lobed_knob_008476_s20260505`, BenchCAD revision `5919f578ab09ec283603a082fab07c7639ab56eb`, explicit-plane control at `6830438`, probed 2026-12-04. [Frozen prediction](../tests/fixtures/benchcad-vision2code/matched/gpt-6-luna/predictions.jsonl).
- Reproduce — run `a.fuse(b).fuse(c)` in the arris dialect. Each operand is an `arris.build.Solid.cylinder` of radius 0.25 and height 0.74 along +Z. Their base centers are `(0.25, 0, 0)`, `(-0.25, 0, 0)` and `(0, 0.25, 0)` respectively.
- Measured — `a.fuse(b)` returns two solids. The second fuse raises `OpInternalError` with “kernel bug: one curve entered twice on a face was not found”. The locked CadQuery oracle returns one solid of volume 0.3830973204570559, in agreement with the closed form 0.74 × 0.25² × (2π + 2).
- State — arris 0.14.0 builds one solid with the closed-form measures. [Fixture and oracle report](../tests/fixtures/regression/cq-fuse-cylinder-bridge/).

### sketch-contact-394-picture

- Where — the default picture tessellation chord after the CAD-Recode
  validation stem `394` cut on arris 0.14.0.
- Measured — the checked full body agrees with the pinned oracle, and
  tessellation reports `MeshFaceError` on face `f13`. The reduced cut
  draws at its own diagonal and hits the same class of mesh refusal when
  a detached unit box changes the chord.
- Reproduce with `uv run --locked pytest tests/test_picture.py -k sketch_cut_at_a_shared_ruling`.
- The picture failure and the collar and blade bounds reductions are filed in
  `../arris/docs/ideas/arris-gym-0-14-bounds-and-tessellation.md`.
  [Reduced picture fixture](../tests/fixtures/regression/cq-sketch-contact-394/).

### cadrecode-prediction-score-tessellation

- Checked CAD-Recode prediction bodies for stems `26`, `297` and `954`
  return `MeshFaceError` on arris 0.14.0 during scoring on both CI
  architectures. The reduced predictions reproduce the errors when
  self-scored. The arris follow-up is
  `../arris/docs/ideas/cadrecode-prediction-score-tessellation.md`.
  [Strict regression fixtures](../tests/fixtures/regression/cadrecode-prediction-score/).

### spindle-torus-revolve
- What: arris refuses a revolve of an arc that stays on one side of the axis while its circle crosses it (the outer part of a spindle torus), `OpDegenerateError` "an arc's circle crosses the revolve axis: a spindle torus"; Open CASCADE builds it, V = pi (236 + 225 pi - 225 asin(4/5)) / 3 on the fixtures; the horn-torus finding (a circle that touches the axis) is its neighbour
- Where: arris 0.10.0 and 0.11.1 `revolve`, reached by `cq`'s `Workplane.revolve` after `threePointArc`
- Seen: plans/lift-three-point-arc steps 3 and 4, BenchCAD `5919f578ab09ec283603a082fab07c7639ab56eb`, 2026-11-13
- Reproduce: inspect the `dome_cap` rows of the committed fidelity table
  or select those stems from the [BenchCAD replay recipe](../tests/fixtures/c2/benchcad/README.md#the-table)
  with `--slice`. The original spindle-torus reductions are passing
  controls under `uv run --locked pytest tests/test_regression.py -k spindle-torus`.
- Measured: 281 BenchCAD rows hit the message (`rivet` 122, `dome_cap` 159), 68 of them in the subset (`rivet` 32, the arc starts on the axis, at a slant, and `dome_cap` 36, the arc ends on it; its circle is centred 1.3e-4 off the axis from rounded points); the oracle's volume, area and centroid equal each fixture's closed form to 1e-12
- State: the `cq-spindle-torus-arc-from-axis` and `cq-spindle-torus-arc-to-axis` fixtures build on arris 0.12.0. All 122 `rivet` rows build, with 90 receiving closed-form verdicts. Of 159 `dome_cap` programs, 73 build, 83 refuse because the profile crosses the revolve axis, and three refuse a later blend. The C2 consumer report links the pinned rows.

### occt-wrong-tee-and-hook
- What: Open CASCADE's volume, area and centroid are off the closed form on three `cylinder` part families: `t_pipe_fitting` tees by 1e-8 to 1.5e-4 relative, `u_bolt` and `j_hook` (a half torus joined to cylinders) by up to 1e-5; arris is within 1e-10 of the closed form on all of them
- Where: CadQuery 2.3.0 / OCP 7.9.3.0 boolean and `GProp`, the oracle's rows
- Seen: plans/lift-cylinder steps 4 and 5, BenchCAD `5919f578ab09ec283603a082fab07c7639ab56eb`, 2026-11-13
- Reproduce: use the [BenchCAD](../tests/fixtures/c2/benchcad/README.md#verdicts)
  and [CAD-Recode](../tests/fixtures/c2/cadrecode/README.md#verdicts)
  verdict regeneration recipes. `compare` checks each verdict.
- Measured: 64 `t_pipe_fitting`, 136 `u_bolt`, 125 `j_hook` rows and CAD-Recode `550` (two crossing cylinders, volume 2.6e-9) are `occt_wrong` by their closed forms (`tools/cq_closed_forms.py`); arris agrees with each to the ADR-0005 constants
- State: measured; classed `occt_wrong` by verdicts (`tests/fixtures/c2/*/verdicts.json`); no regression fixture, since the oracle is not under test here

### union-tangent-inside
- What: arris fails a `fuse` where one operand lies on the material side of the other's face and touches it along a line: a cylinder inside a larger one's circle, a plate whose arc lies inside a cylinder's circle, a bar's end face tangent to an end boss. It returns a body its checker refuses (L5, "loops 0 and 1 intersect", "loop 0 intersects itself") or raises `OpInternalError` ("a section edge of f0 ends at a node nothing else reaches"); Open CASCADE builds each, matching a closed form
- Where: arris 0.10.0 and 0.11.1 `Solid.fuse`, reached by `cq`'s `Workplane.union`; not `cq`'s `hole`, which each program ends with: they fail the same without it
- Seen: plans/lift-face-selectors step 7b, BenchCAD `5919f578ab09ec283603a082fab07c7639ab56eb`, `bearing_retainer_cap` (e.g. `_000183_s20260505`, `_000434_s20260507`, `_000542_s20260505`), 2026-11-14
- Reproduce: `uv run --locked pytest --runxfail tests/test_regression.py
  -k retainer-plate-arc-loop-intersection`.
- Measured: 65 of 160 `bearing_retainer_cap` rows, all in the subset: 22 `checker_fail` slotted plates whose middle arc's rounded ends fall outside the cylinder, 25 `OpInternalError` whose ends fall inside it, 15 `checker_fail` and 3 `OpInternalError` bars with tangent end bosses (2 more of those `OpUnsupportedError`, 21 `ok`); the oracle's volume, area and centroid equal each fixture's closed form
- State: the three original tangent-union fixtures pass on arris 0.12.0. On arris 0.13.0, all 24 former checker failures agree with the frozen oracle and the retainer plate regression passes. [Pin report](reports/arris-0.13.0.md#fidelity-replay). The kernel repository records the [retainer plate replay](../../arris/docs/ROADMAP.md#retainer-plate-arc-union-replay).

### box-upright-planar-fuse
- arris 0.12.0 refuses a planar `fuse` when a box and upright prism overlap on a triangle whose diagonal joins the stock's top face and bottom rear edge. Two newly reached Vision2Code predictions hit `OpDegenerateError` here in the local replay at `6843ec1`.
- The pinned oracle builds both exact prefixes and the constructed reduction as a solid. The shared reduction passes on arris 0.14.0 in [`regression/cq-box-upright-planar-fuse`](../tests/fixtures/regression/cq-box-upright-planar-fuse/README.md).
- Kernel consumer note [fuse box and upright with coincident section endpoints](../../arris/docs/ideas/fuse-box-and-upright-with-coincident-section-endpoints.md).

### cross-hole-bounds
- What: arris's body box reaches past the part where a NURBS edge is its extent: a cylinder of radius 2 drilled across by a hole of radius 0.5 is boxed to y = +-2.0012, the hole's two side-wall edges boxed by their control hulls; volume, area and centroid are the closed form's. Open CASCADE gives the tight box but a volume 3e-5 off the closed form on the same part
- Where: arris 0.10.0 and 0.11.1 `Model.bounds(body)` (an outer bound over a NURBS curve, arris `DATA-MODEL.md` `Curve::bounds`), read by the sandbox's `Measures.bounds`; ADR-0005 holds a box to the part's extent plus 2e-7
- Seen: plans/lift-face-selectors step 7c, BenchCAD `5919f578ab09ec283603a082fab07c7639ab56eb`, `shaft_collar` `_004211`, `_004399`, `_007583`, `_017335`, `_017997` (`_s20260505`), 2026-11-14
- Reproduce: `uv run --locked pytest --runxfail tests/test_regression.py -k "cross-hole-bounds or chamfer-slot-bounds"`.
- Measured: those 5 rows, all in the subset, bounds 5e-4 to 1e-3 past the closed form along the set screw's axis; the oracle's volume 3e-6 to 1e-5 off it where computed (`_004211`, quadrature at 30 digits: arris 1.3e-10, the oracle 7.0e-6)
- Seen again: plans/lift-edges-and-blends step 7c: 81 `clevis_pin` programs (a cylinder chamfered at both rims, one or two cross holes; bounds 1e-3 to 5e-3 wide, the oracle's volume to 2.2e-5 off) and `spacer_ring_008375` (a chamfered ring slotted to a floor inside its thickness: the slot's walls cut the chamfer's cone in two NURBS hyperbolas, x max 0.037 past the part)
- State: arris 0.14.0 passes the reduced transverse bore. Two end-drilled
  shaft collars still have loose bounds where the bore crosses the
  filleted end. The chamfer-slot fixture also remains a strict xfail.
  [Filleted collar](../tests/fixtures/regression/cq-cross-hole-through-filleted-rims/) ·
  [Chamfer slot](../tests/fixtures/regression/cq-chamfer-slot-bounds/).

### revolved-cone-notch-bounds
- What: a blind cut clips a conical rim, but the reported X bounds still extend to the uncut rim.
- Where: arris 0.12.0 `Model.bounds(body)`, read by the sandbox into `Measures.bounds`.
- Seen: the BenchCAD 0.12.0 replay at revision `5919f578ab09ec283603a082fab07c7639ab56eb`, detailed in `tests/fixtures/c2/benchcad/measure-replay.md`.
- Reproduce: `uv run --locked pytest --runxfail tests/test_regression.py -k cq-revolved-cone-notches-bounds`.
- Measured: 40 `bellows` programs exceed the constructed extents. The reduced case gives X ≈ ±10.000000115 against the closed form ±9.8.
- State: strict `xfail`, `regression/cq-revolved-cone-notches-bounds`. Reported in `../arris/docs/ideas/revolved-cone-notch-bounds.md`.

### Tangent cylinder bore

- A radius-1 through bore tangent to a box wall gives `OpDegenerateError`
  on arris 0.12.0. CadQuery returns one valid solid with the closed-form
  volume and area. The strict `arris-tangent-cylinder-bore` regression
  and ADR-0039 record the controls. Filed in
  `../arris/docs/ideas/tangent-cylinder-bore.md`.

### Oblique cylinder bounds

- The sandbox's shared bounds query uses `Model.bounds(body)`. For the oblique
  cylinder in [ADR-0039](adr/0039-cq-solid-cylinders-are-placed-in-world-coordinates.md),
  the arris 0.12.0 box extends 0.118695 past each Y extreme and 0.187686
  past each Z extreme. The pinned wheel's `Model.tight_bounds(body)` and
  the oracle bounds agree with the closed form.
- On arris 0.14.0, `regression/arris-oblique-cylinder-bounds` passes.
  For a tilted through bore, the box reaches about 0.485071 past each end of the stock in
  `regression/arris-oblique-cylinder-cut-bounds`. Evaluate the tight
  query on both dialects and imported targets before changing the shared
  measure. ADR-0039 uses the tight query for selected standalone `cq` cylinders.

### fidelity-digest-hashes-arris-gym-version
- What: `FidelityTable`'s digest is the SHA-256 of its whole canonical JSON, `versions.arris_gym` included, so a release of arris-gym alone moves every committed fidelity digest (C1, both C2 corpora), against ADR-0011's amendment ("arris-gym's own version is outside every digest")
- Where: `src/arris_gym/fidelity/_table.py` `_digest`
- Seen: plans/bump-arris-0-11 retirement review, 2026-11-16; C1's `fidelity.json` rows moved `arris_gym` 0.1.0.dev0 -> 0.2.0.dev0 with arris
- Reproduce: decode `tests/fixtures/c2/cadrecode/fidelity.json.gz`, change
  `entries[0].row.versions.arris_gym` and recompute `_digest` on the JSON
  object. The digest changes with every other field held equal.
- Measured: every row of the C1 table records `arris_gym`; the rescore digest (`Score.digest()`) already leaves it out
- State: measured; drop `arris_gym` from the digest's body, as `Score.digest()` does, and re-record the three digests in one `fixtures:` commit

### gear-loft-body-check-time
- What: the body worker hits the 30 s corpus deadline checking and measuring lofts with many curved sides
- Where: arris 0.12.0, loft body read, full check and measures in the sandbox
- Seen: ADR-0026 (2026-11-26), BenchCAD `5919f578ab09ec283603a082fab07c7639ab56eb`
- Reproduce: return the first loft from the three stems in the
  [loft evidence](../tests/fixtures/lofts/README.md). The current guards
  are exercised by `uv run --locked pytest tests/test_cq_loft.py -k
  "curved-side-limit or three_sections"`.
- Measured: all three loft-only prefixes time out in the body worker, and the same builds returning a box take 0.029–0.036 s
- State. ADR-0026 defers 299 two-section gear lofts with too many curved
  sides and 93 three-section gear lofts with an interpolation gap. The
  consumer report is `../arris/docs/ideas/benchcad-loft-interpolation-and-body-check.md`.

### loft-follow-on-bounds-and-blends
- What: a completed propeller has a bounding-box gap, and two wing nuts receive a later fillet refusal
- Where: arris 0.12.0, in the bounds query and a fillet after boring.
- Seen: ADR-0026 (2026-11-26), BenchCAD `5919f578ab09ec283603a082fab07c7639ab56eb`
- Reproduce: `uv run --locked pytest --runxfail tests/test_regression.py
  -k "turned-blade-prism-bounds or wing-nut-bore-fillet-corner"`. The
  original stems are `propeller_000111_s20260505`,
  `wing_nut_000008_s20260505` and `wing_nut_000078_s20260505`.
- Measured: the propeller's bounds differ by 9.69; the wing nut oracle reports `ok` and `invalid` respectively; the loft-only controls agree
- On arris 0.14.0 the isolated blade and valid wing corner pass. Eleven
  propellers retain loose bounds, reproduced by a [two-blade union](../tests/fixtures/regression/cq-two-pitched-blades-bounds/).
  The 13 wing nuts with invalid oracle bodies give typed trim-fit refusals.
  [Full-program verdicts](../tests/fixtures/c2/benchcad/loft-replay/README.md#arris-0140-verdicts).

### filleted-beam-bore-arrangement

- What. A through bore in a filleted I-beam fails the kernel's face arrangement.
- Where. arris 0.12.0 via `Workplane.hole` after the flange fillet.
- Seen. `i_beam_008928_s20260505` and `i_beam_010860_s20260505` in BenchCAD
  at revision `5919f578ab09ec283603a082fab07c7639ab56eb`.
- Reproduce: `uv run --locked pytest --runxfail tests/test_regression.py
  -k filleted-beam-through-bore`.
- State. On arris 0.13.0, `regression/cq-filleted-beam-through-bore` and
  both source programs build one solid. The independent section integral
  supports an `occt_wrong` verdict for `i_beam_010860_s20260505`.
  [Pin report](reports/arris-0.13.0.md#fidelity-replay).

### loft-bounds-too-wide
- What: the bounds are wider than the extreme points of the lofted solid
- Where: arris 0.12.0, bounds on a `Sketch.loft` body
- Seen: ADR-0026's two-section lift on 2026-11-26
- Reproduce: `uv run --locked pytest --runxfail tests/test_regression.py
  -k "loft-triangle-bounds or loft-tilted-cone-bounds or loft-twisted-polygon-bounds"`.
- Measured: X min is near −1.25 for the triangle against −1, Y max is near 1.99969549 for the cone against 1.98224298, and the twisted polygon's largest bound gap is 0.27602
- On arris 0.14.0 all three lofts meet their closed-form bounds.

### mirrored-arc-bounds

- What. Extruding a profile of arcs rotated in its plane leaves bounds wider than the circular extrema.
- Where. arris 0.12.0 on a `Loop.path` of two arcs followed by extrusion.
- Seen. ADR-0028, 2026-11-26.
- Reproduce. `uv run pytest --runxfail tests/test_regression.py -k arris-mirror-y`.
- Measured. The maximum excess is 0.47914 for the two major arcs and 0.73205 for the two semicircles.
- On arris 0.14.0 both rotated profiles meet their exact bounds.

### mirror-y-touch-and-near-joins

- What. A path touching the axis between its ends creates a loop that the kernel refuses. Near-axis sloped lines and arcs need a join that preserves the supporting curves and their measures.
- Seen. ADR-0028, 2026-11-26.
- Reproduce: `uv run --locked pytest --runxfail tests/test_regression.py
  -k cq-mirror-y-pinch` and `uv run --locked pytest tests/test_cq_mirror.py
  -k "arc-gap or sloped-gap"`.
- State. The touch case is a strict regression. The near-axis cases remain typed refusals with recorded oracle reports.

### mirrored-benchcad-follow-on-measures

- What. One sampled gusset and one sampled I-beam agree through extrusion and have measure gaps after their later blends and bores.
- Seen. ADR-0028, 2026-11-26, BenchCAD `5919f578ab09ec283603a082fab07c7639ab56eb`.
- Reproduce: run `tests/test_regression.py -k mirrored-gusset-chamfer-bounds`
  and `tests/test_loft_replay_regressions.py -k "filleted-gusset-bore or
  filleted-beam-bore"` with `uv run --locked pytest --runxfail`. The
  original stems are `gusseted_bracket_000041_s20260507` and
  `i_beam_000007_s20260505`.
- Measured. The gusset has a bounds excess of 0.26641 after drilling. The I-beam has a relative volume gap of 1.29e-9.
- On arris 0.14.0 the mirrored gusset chamfer bounds pass. The reductions are
  `regression/cq-mirrored-gusset-chamfer-bounds`,
  `regression/oracle-filleted-gusset-bore` and
  `regression/oracle-filleted-beam-bore`. The
  [replay evidence](../tests/fixtures/c2/benchcad/loft-replay/README.md)
  records the checked full-program verdicts.

## Rejected

- The working name `arris-zero`: it suggested R1-Zero, pure RL with no supervised fine-tuning, which is not the plan (SEED.md §2)
