# Plan: `Workplane.translate`

- Started: 2026-11-30
- Milestone: C3 re-scored benchmarks, [roadmap](../ROADMAP.md#c3--re-scored-benchmarks)
- Idea: `docs/ideas/workplane-translate.md` (absorbed, decision `ab636fe`)
- CI ref: `plan/workplane-translate`. Run the Vision2Code and C2 replay
  matrices together on x86-64 and aarch64. Use the same ref for timing reruns.

## Goal

The `cq` subset translates the solid on the current stack in world coordinates
with a three-number tuple, including when that solid represents a compound.
Replay the frozen Vision2Code inputs to measure new paired scores and remaining
failures. Gym previously stopped at `Workplane.translate` on 84 upstream-scored
rows across the pilot, matched comparison and expansion.

## Non-goals

The lift covers positional tuples and finished solids. Other vector forms,
points, selected shapes, pending wires, rotation and scale are future lifts.
The replay uses captured predictions, frozen STEP targets and upstream grades
with the existing reward calculation and arris 0.12.0 pin.

## Design deltas

- Add `Workplane.translate(self, vec: tuple[float, float, float], /) -> Workplane`
  to `arris_gym.cq`, with the `Workplane.translate(tuple)` subset declaration.
  Use `Solid.moved` on the current stacked solid, derive a child on the same
  drawing plane and preserve the caller as parent (ADR-0007 and ADR-0016).
  A stack with no solid ends `unsupported_api` naming the context, including
  when an ancestor holds stock. An out-of-form argument also ends
  `unsupported_api`. Valid numeric tuples use the kernel's validation and keep
  any typed refusals verbatim. The body worker checks the returned body.
  [Pinned API](../ARRIS_API.md#solid)
- Move the cylindrical seam records and any applicable full-revolve meridian
  with the body (ADR-0020). Preserve derived-body metadata used for edge
  selection on rounded drafts (ADR-0027). Keep the drawing-plane reference
  and pending placement associated with the chain. Selectors and booleans
  on the child use its moved solid. The source branch still addresses its
  original body. [Architecture](../ARCHITECTURE.md#dialects)
- The C3 lift is driven by captured predictions. The [BenchCAD and CAD-Recode
  references](../../tests/fixtures/c2) contain zero `.translate` calls in
  17,900 and 968 census rows. Reach still matches API forms under ADR-0012.
  Record this scope and the pinned CadQuery behavior in a new ADR and credit
  `Workplane.translate` and `newObject` from `cadquery/cq.py` in `PROVENANCE.md`.
- The search for `translate` found oracle programs under
  `tests/fixtures/fidelity/agree-{box-offset,box-minus-notch,cylinder-offset,l-prism-fuse}`
  and `tests/fixtures/shells/compound*`, plus the census input
  `tests/fixtures/census/keyword-forms/program.py` using a list. Keep those
  oracle and census inputs. The [pilot report](../reports/benchcad-vision2code-baseline.md)
  records the earlier unsupported tuple reduction. Link it to the new replay
  report while preserving the frozen measurement.
- The replay measures execution with the added API form. Reward version 1
  applies under ADR-0021. Use each arm's new `replay` comparison and raw Gym
  rows to count added paired scores and useful pairs and name the new status
  or first blocker on affected IDs. `compare-matched --replays` and `compare-qwen
  --replays` verify the historical digests and are for reproducing those
  historical tables. [Replay commands](../../tools/benchcad/README.md#matched-model-comparison)

## Steps

**[1]** routine, **[2]** careful, **[3]** establishes unproven semantics.
Grades select the corresponding tier in `.agents/tiers.md`.

- [x] Step 1 **[3]** — Probe the pinned oracle using `tools/oracle_run.py` and
  the arris dialect using the sandbox. Record the world-axis box, pilot
  cylinder, two-box compound and translated selector controls. Use a
  branch-sensitive construction and a selected-face chain with ancestor
  stock to establish the boundaries of the lift. Probe zero and non-finite
  displacements. Use `inspect` on the reduced cylinder and record the
  checked controls in the new ADR and index with closed-form measures and
  pinned oracle evidence.
- [ ] Step 2 **[2]** — Land the declaration, translation and derived-body
  handling with the docstring example, fixtures and a Hypothesis property for
  world-coordinate displacement of generated boxes. Cover named planes,
  branch reuse and a boolean with the moved result. Exercise translated seams,
  the compound, and typed failures for malformed tuples and stacks without a
  solid. Verify census matching and sandbox result selection. Update
  architecture, provenance and the `Unreleased` changelog in this commit.
- [ ] Step 3 **[2] [conductor-run]** — Use the offline `vision2code.py replay`
  commands in Acceptance for the pilot, matched, expansion and Qwen probe,
  with four workers and a 60 s score deadline. Build a before/after report
  from the frozen controls and new `comparison.json` and `rescore.json` files.
  Commit the report and a compact record of per-arm digests and changed
  official IDs under `tests/fixtures/benchcad-vision2code/translate/`. Add the replay
  commands and a verification test for retained task IDs, fixed input hashes,
  pair counts and failure statuses. Use the local result to identify any
  cases near the deadline for the cross-architecture timing check.
- [ ] Step 4 **[2] [CI]** — Verify the changed replay and C2 fidelity on
  both architectures. Diagnose any near-deadline Vision2Code rows with
  `replay --record-id`, then time those rows at the intended concurrency
  before the full runs.
  Run the C2 replay commands under ADR-0030 with committed oracle reports,
  four workers and the existing 240 s BenchCAD and 30 s CAD-Recode deadlines.
  Archive the new comparison JSON, digests, fidelity and machine records.
  Record the matching digests, counts and CI evidence in the replay report.

## Acceptance

- `uv run --locked pytest tests/test_cq_translate.py` and the normal gate
  pass. The pilot reduction gives `ok`, volume π/8, centroid
  `(0.5, 0.5, 0.75)`, three faces, one solid and genus zero. The box on `YZ`
  moves from `(1, 2, 3)` to `(8, -3, 6)` with displacement `(7, -5, 3)`.
  Its source branch still gives `(1, 2, 3)`. The moved compound has two
  solids and centroid `(6, -1, 6)`.
- Run `vision2code.py replay` on the extracted pilot bundle, the frozen
  bundles from `prepare-matched` for both cohorts, and the two bundles from
  `prepare-qwen` and `grade-qwen --frozen`. Match all 720 records to their
  original cohort, arm, program hash, target hash and upstream grade. Both
  pilot rows identified in the baseline report must reach paired scoring.
  Report the measured gain for every arm and the status of each affected
  row. The new Gym and comparison digests agree across architectures.
- `tools/cq_corpus.py --replay-oracle-rows` reproduces reach of 15,656/17,900
  and 968/968 and the committed fidelity rows with zero unclassified rows,
  timeouts and in-subset `cq_bug` rows. Compare historical rows with the
  Gym package version omitted from the comparison because it differs from
  the fixture pin and is part of the historical digest. Require matching full
  digests between the new runs at the same commit.
  [Fidelity version finding](../BACKLOG.md#fidelity-digest-hashes-arris-gym-version)

## Docs to update on completion

- `docs/ARCHITECTURE.md` §Dialects and §The re-scored table, with the stack
  contract and replay result.
- `GLOSSARY.md` **Stack**, using the accepted wording in the present tense.
- `PROVENANCE.md`, `CHANGELOG.md` and the new ADR and index entry.
- `docs/reports/benchcad-vision2code-translate.md`, the pilot report and
  `tools/benchcad/README.md`, with the new comparison and replay evidence.
- `docs/ROADMAP.md` C3 and `AGENTS.md` current state, with the measured
  replay outcome and the next item chosen from that evidence.

## Open questions

*Settled* (step 1). Zero displacement preserves the body's measures. NaN
and both infinities give the kernel's typed `OpDegenerateError` refusal.
[ADR-0037](../adr/0037-cq-translate-moves-the-current-solid-in-world-coordinates.md)
records both pins' outcomes. Step 3 reports the remaining first blockers.
