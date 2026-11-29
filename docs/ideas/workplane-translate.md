# Idea: `Workplane.translate`

- Status: Accepted (A)
- Raised: 2026-11-30
- Prompt (verbatim from the human): "Workplane.translate"

## Problem

Frozen Vision2Code predictions build solids in convenient coordinates and
then place them with `Workplane.translate`. Gym reports `unsupported_api`
at that call on 90 rows. Of those, 84 reached upstream scoring.

| Frozen cohort | Rows | Gym stopped at `Workplane.translate` | Of those, upstream scored |
|---|---:|---:|---:|
| Pilot | 300 | 3 | 2 |
| Matched | 180 | 43 | 38 |
| Expansion | 180 | 44 | 44 |
| Qwen prompt probe | 60 | 0 | 0 |

The pilot report records its three Gym failures. The other counts join frozen
Gym messages and upstream outcomes by official record ID within each arm.
All `.translate` calls are positional three-element tuples in both upstream-scored
pilot rows, 28 of the 38 matched rows and all 44 expansion rows shown here.
These counts measure the first blocker. Some programs also use later calls
such as `Workplane.val` and `Workplane.scale`. The two pilot scores come from
the same cylinder against two different targets. The third pilot row continues
to `.solid()`, which also fails upstream.
[Pilot](../reports/benchcad-vision2code-baseline.md#two-upstream-scores-both-without-a-gym-geometry-score)
· [Matched fixtures](../../tests/fixtures/benchcad-vision2code/matched/README.md)
· [Expansion fixtures](../../tests/fixtures/benchcad-vision2code/expansion/README.md)
· [Qwen probe fixtures](../../tests/fixtures/benchcad-vision2code/qwen-prompt/README.md)

The saved reference censuses contain zero `.translate` calls across 17,900
BenchCAD `code_gen` programs and 968 CAD-Recode validation programs. The
evidence for this lift comes from captured predictions in C3.
[BenchCAD census](../../tests/fixtures/c2/benchcad/programs.jsonl.gz)
· [CAD-Recode census](../../tests/fixtures/c2/cadrecode/programs.jsonl.gz)
· [C3](../ROADMAP.md#c3--re-scored-benchmarks)

## Constraints it runs into

- CadQuery 2.3.0 translates shapes on the current stack in world coordinates.
  It copies the plane, links the caller as parent, and shares the pending-wire
  context. A pinned-oracle probe moved a box on `YZ` from centroid `(1, 2, 3)`
  to `(8, -3, 6)` with `(7, -5, 3)` and verified the plane and parent. Gym
  already uses a frozen stack and a parent under ADR-0007. Its `transformed`
  places a drawing plane with a plane-local offset.
  [CadQuery source](https://github.com/CadQuery/cadquery/blob/2.3.0/cadquery/cq.py#L1186-L1199)
  · [Stack construction](https://github.com/CadQuery/cadquery/blob/2.3.0/cadquery/cq.py#L1330-L1347)
  · [ADR-0007](../adr/0007-a-cq-workplane-is-a-frozen-stack-over-arris-build.md)
  · [Gym plane changes](../ARCHITECTURE.md#dialects)
- The pinned arris 0.12.0 wheel has `Solid.moved`, which uses `Model.transform`.
  A sandboxed `arris` probe passed the body checker for the pilot cylinder
  with centroid `(0.5, 0.5, 0.75)`, volume π/8 and three faces. A moved
  two-box compound passed with two solids and centroid `(6, -1, 6)`.
  Translating a compound uses its existing one-solid representation. A later
  edge selection also needs the moved body's seam records in world coordinates.
  [Pinned API](../ARRIS_API.md#solid)
  · [ADR-0016](../adr/0016-a-cq-compound-is-one-solid-whose-body-holds-a-shell-per-piece.md)
  · [ADR-0020](../adr/0020-a-cq-edge-selection-ranks-edges-by-their-centre-of-mass-and-a-blend-passes-over-seams-in-one-call.md)
- Full CadQuery compatibility is a `SEED.md` non-goal. A narrow declaration
  records the tuple API form. ADR-0012 leaves stack state and tuple length
  unproved by static reach. An unsupported context in a future in-subset
  fidelity row would count as a `cq_bug` where the oracle builds. The layer
  rule keeps CadQuery in the oracle and the adapter in Gym.
  [SEED §4 and §9](../../SEED.md)
  · [ADR-0012](../adr/0012-reach-is-decided-statically-from-the-subsets-declarations.md)
  · [Layer rule](../ARCHITECTURE.md#modules)
- World placement can change geometry IoU. BenchCAD's normalized field metric
  centers each mesh independently. Any score gained here comes from supplying a
  candidate body to the existing scoring calculation under ADR-0021. The
  comparison uses frozen predictions, targets and upstream grades under
  ADR-0032 and counts every failure.
  [ADR-0021](../adr/0021-an-arris-bump-moves-the-recorded-arris-version-not-the-rewards.md)
  · [ADR-0032](../adr/0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md)

**The words.** The accepted contract extends **Stack** in the glossary.
[Glossary](../../GLOSSARY.md#corpora-and-fidelity)

> `translate` moves the solid on the current stack by a world-space
> displacement. The result has the same drawing plane and the caller as its
> parent. A compound moves as one body.

## Options

### A — Lift positional three-number tuples on solid stacks

Move the current solid or compound with `Solid.moved`. The result keeps
the drawing plane and the source workplane as its parent. A stack with no
solid ends `unsupported_api` naming the call and context. Ordinary follow-on
calls see the moved body, including its seam placement. Closed forms and the
oracle can check world axes, bounds, unchanged volume and topology, and branch
behavior. Cost is 3–4 plan steps including the frozen replay on both CPU
architectures. Stack contexts and argument forms beyond the observed one can
be reconsidered when a scored prediction needs them.

### B — Match the oracle across supported stack types and vector forms

Also support CadQuery's list and `Vector` inputs, two-coordinate vectors and
`vec=`. Cover empty and point stacks, selected faces and edges, and pending
wires. The pinned oracle leaves point locations in place and still extrudes
an original pending wire at its drawing location after translating the visible
wire. Translated selections also need to preserve access to the original
stock in the parent chain. This handles more caller contexts and needs more
modeling of stack objects and pending state. Cost is roughly 7–9 plan steps.
The frozen upstream-scored rows justify the solid-stack case first.

### C — Defer the lift

Zero plan steps. Reference-corpus reach stays at its C2 baseline. C3 keeps the
observed translation failures, including rows with strong normalized upstream
overlap. A later benchmark capture could supply a better reason to revisit it.

## Recommendation

Choose A for C3. The pinned kernel can move the pilot cylinder and a compound,
and the 84 upstream-scored rows justify measuring the gain. Success would give
the two pilot rows checked geometry and show how many other frozen rows reach
paired scoring, with the next status for each remaining failure. Verify the
new replay digest on x86-64 and aarch64, and compare the reference replays
against the C2 reach and fidelity baselines under ADR-0030.
[ADR-0030](../adr/0030-c2-fidelity-replays-committed-oracle-reports.md)

## Decision for the human

Round 1

❓ **Q1 — Translation scope.** Accept A for C3? B is broader stack and vector
compatibility. C defers the lift.

➡️ **A.** The observed tuple form moves a checked solid with the pinned wheel
and addresses a measured C3 first blocker.

A new ADR would record the C3 prediction evidence and the stack contract.

*Later.* No dependent questions in this round.

## Decision

- 2026-11-30, Q1. The human answered “yes”, accepting A for C3. The lift
  covers a positional tuple of three numbers on a stack holding a solid or
  compound. The displacement is in world coordinates. The result keeps
  the drawing plane and the caller as parent.
