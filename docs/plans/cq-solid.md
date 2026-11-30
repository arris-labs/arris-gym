# Plan for `cq.Solid` cylinders

- Started 2026-11-30.
- Milestone C3 re-scored benchmarks. [Roadmap](../ROADMAP.md#c3--re-scored-benchmarks)
- Idea: `docs/ideas/cq-solid.md` (absorbed). The human accepted A in
  `b8bb8fe`. Step 1 records the contract and controls in ADR-0039.
- CI ref `plan/cq-solid`. Run the Vision2Code, C2 fidelity and test/rescore
  workflows together on x86-64 and aarch64. Use the same ref for timing and reruns.

## Goal

The `cq` subset builds full cylinders from a world-space base point and an
optional direction. A cylinder can be the selected program value or a tool
for `Workplane.cut`. The frozen Vision2Code replay measures how many of the
21 cylinder-tool records reach paired scoring and identifies later blockers
across all 28 records whose first blocker was `cq.Solid`.

## Non-goals

Defer cones, toruses, standalone lofts, standalone solid methods, vector
arithmetic, additional solid operands, and constructor keyword, tuple,
omitted-base and explicit sweep forms. Use the frozen programs, STEP targets
and upstream grades, arris 0.12.0 and reward version 1.

## Design deltas

- Export a frozen `Solid` from `arris_gym.cq` and from the worker's `cadquery`
  module. Its public factory is `Solid.makeCylinder(radius: float,
  height: float, pnt: Vector, dir: Vector = Vector(0, 0, 1), /) -> Solid`.
  Delegate to `arris.build.Solid.cylinder(origin, axis, radius, height)` in
  world coordinates. Length runs from the base along the unit direction.
  Keep the arris solid private and preserve typed kernel refusals verbatim.
  Direct construction and unadmitted CadQuery names on the class or value
  produce `UnsupportedApi`. Include runnable public docstrings.
- Share the three- and four-positional declarations for
  `cq.Solid.makeCylinder(num, num, call[, call])` under ADR-0012. Collect
  the factory's declarations through its descriptor in `cq.subset()`.
  The existing census path handles the qualified spelling and import aliases.
  Check concrete `Vector` operands at runtime where the census sees only
  outer kinds. Retain the single-positional `Workplane.cut` declaration.
  Update the form-count doctest and cover inline vectors, names and aliases.
- Widen `Workplane.cut(self, toCut: Workplane | Solid) -> Workplane`. Use
  the nearest stock, the existing `base.cut(*tools)` path and a child on
  the caller's plane. Carry the standalone tool's cylindrical seam record
  through the cut under ADR-0020 and use its bounded rule where placement
  is unknown. Preserve the Workplane operand path, including compounds,
  pending context checks and missing-stock behavior. `union` accepts a
  Workplane operand as before.
- Extend `cq._result.solid_of` to resolve the selected `Solid` to one
  `arris.build.Solid` through the existing program and body workers.
  Selection stays by presence in order of last `show_object`, `result`, `r`.
  Invalid selected values still yield `runtime`, even with a valid value in
  a lower-priority binding. The arris dialect still resolves module-level
  `result` as an `arris.build.Solid`. ADR-0039 amends ADRs 0007, 0012 and
  0015 by reference. Update Architecture §Dialects, the sandbox `run`
  docstring and Glossary **Stack**.
- The isolated body worker computes `Measures.bounds` for selected
  standalone cylinders with `Model.tight_bounds`. A successful `cq`
  program frame selects this query. The worker checks the
  received body and computes every measure itself. Workplane, arris and
  imported target measures use the existing query.
- In the lift commit, revise `tests/test_cq.py`'s Workplane-only cut test
  and wrong-result message assertion, and the message expectations in
  `tests/fixtures/cq/runtime-{result,show-object}-not-a-workplane/`.
  Keep raw `arris.build.Solid` as an invalid `cq` result control.
  The `makeCone` and `makeTorus` examples in `test_cq_closed_forms.py` and
  `tests/fixtures/selectors/constructed.json` are oracle inputs. Historical
  `cq.Solid` blockers in the translation and box-centering reports are replay
  evidence. The 182 C2 `eyebolt` torus calls remain outside the subset.

## Steps

**[1]** routine, with mechanical checks and an established design.
**[2]** careful, with numeric, geometric or semantic checks within the design.
**[3]** unproven, with semantics or an algorithm to establish. Grades select
tiers in `.agents/tiers.md`.

- [x] Step 1 **[3]** Use `uv run --locked python tools/oracle_run.py` with the
  pinned oracle and sandboxed `arris.build` equivalents to establish the
  controls below. Regenerate reports for the exact probe bytes. Check an
  oblique non-unit direction, which radial side the oracle uses for the seam
  after a cut, and degenerate inputs. Use `inspect` for the bore and reduce
  the tangent refusal to a strict `xfail` fixture in the arris dialect with
  the desired `ok` outcome.
  Record runnable controls, hashes and the pre-lift Workplane cut body
  digest in ADR-0039 and index it.
- [x] Step 2 **[3]** Land the factory, subset forms, cut operand and result
  resolution in one commit with their fixtures and sandboxed Hypothesis
  properties. Check both arities, branches and invalid forms under `run`.
  Document the public API, update provenance and Unreleased, and move the
  affected examples and expectations listed above.
- [x] Step 3 **[2] [conductor-run]** Run the 11-arm replay below. Commit the
  per-arm digests and changed rows under
  `tests/fixtures/benchcad-vision2code/cq-solid/` and report measured gains in
  `docs/reports/benchcad-vision2code-cq-solid.md`. Add offline tests for
  those records, frozen input identity and the replay artifacts when supplied.
  Identify any individual scores close to the deadline for step 4.
- [ ] Step 4 **[2] [CI] [conductor-run]** Adapt the replay matrices from
  `71cce02` on the plan ref. Run `replay --record-id
  lobed_knob_006797_s20260505` on the full matched Terra bundle at four
  workers on both architectures before the full matrices. Verify
  Vision2Code, C2 and test/rescore artifacts. Record the tested ref, machine
  settings, digests and CI links.

## Acceptance

- `uv run --locked pytest tests/test_cq_solid.py tests/test_cq.py
  tests/test_reach.py` and `tools/gate.sh` pass. For radius 1, height 6 and
  base `(1, 1, 3)`, default +Z gives centroid `(1, 1, 6)` and explicit −Z
  gives centroid `(1, 1, 0)`. Both give `ok`, volume `6π`, area `14π`, three
  faces and one solid. Bounds are `(0, 0, 3)` to `(2, 2, 9)` for +Z and
  `(0, 0, -3)` to `(2, 2, 3)` for −Z. For an oblique direction the centroid
  is the base plus half the height along the unit direction. On each world
  axis the bounds are the extrema of the two end centers plus or minus
  the radius of the projected disc along that axis.
- Cut a centered `4 × 6 × 4` box with the −Z cylinder based at `(0.5, 1, 3)`.
  Require `ok`, one solid, volume `V = 96 − 4π`, area `128 + 6π`, centroid
  `(-2π/V, -4π/V, 0)` and bounds `(-2, -3, -2)` to `(2, 3, 2)`. Check the
  seam-sensitive selection against the oracle and the tangent control's
  current `OpDegenerateError` verbatim. Compare the legacy Workplane cut
  body digest to step 1. Generate positive dimensions, positions and
  directions for standalone measures and through-bore measures. Vary
  which bindings hold valid or invalid values to check result precedence.
- Run `vision2code.py replay` as in the [11-arm sequence](../../tools/benchcad/README.md#translation-replay)
  at four workers and a 60 s score deadline. Verify the box-centering control
  at `71cce02` against its committed digests and 221 paired and 205 useful
  pairs. Join 720 records by arm and official ID with matching program,
  target and upstream grade hashes. Account for all 28 first blockers and
  all other changed rows. Require zero Gym timeouts and matching Gym and
  comparison digests across both architectures. [Control artifacts](../../tests/fixtures/benchcad-vision2code/box-centered/ci.md#reviewed-revision)
- Run C2 fidelity with `tools/cq_corpus.py --replay-oracle-rows` through its
  workflow using committed oracle reports and verdicts, four workers and
  deadlines of 240 s for BenchCAD and 30 s for CAD-Recode. Validate tables
  and compare to the fixtures with `tools/check_fidelity_replay.py`. Require
  reach of 15,656/17,900 and 968/968, 12,791 and 893 agreements, zero
  unclassified rows, timeouts and in-subset `cq_bug` rows, and matching full
  fidelity digests across both architectures at the same commit.

## Docs to update on completion

- Architecture §Dialects and §The re-scored table, Glossary **Stack**,
  ADR-0039 and its index, `PROVENANCE.md`, the `cq` fixture README and
  `CHANGELOG.md` Unreleased. Land API docs with the change.
- Roadmap C3, `AGENTS.md` current state, the Vision2Code replay report and
  evidence READMEs, and the replay instructions in `tools/benchcad/README.md`.

## Open questions

- *Settled in step 1.* ADR-0039 records the axial seam sides and the
  seam-sensitive chamfer control. Oblique seam keys use the bounded rule.
  The kernel refuses zero and negative radius and height, zero direction
  and the tangent cut. The tangent regression keeps the desired `ok`.
- *Settled in step 2.* Use the isolated body worker's tight bounds query
  for selected standalone cylinders. Its bounds agree with the analytic
  construction and oracle at the existing tolerance. The strict arris
  regression `arris-oblique-cylinder-bounds` tracks changing the shared
  bounds query outside this plan.
- *Settled in step 3.* All 21 cylinder-tool records reach paired scores
  and 20 reach useful pairs. Seven other records reach `Solid.makeCone`
  (three), `Solid.fuse` (three) and `Solid.makeLoft` (one). No score
  approached the 60 s deadline. Use the slowest measured record at 19.03 s
  for the CI timing probe.
  [Replay report](../reports/benchcad-vision2code-cq-solid.md)
