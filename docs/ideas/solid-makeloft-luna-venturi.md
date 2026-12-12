# Idea: Solid.makeLoft for the Matched Luna venturi

- Status: Accepted (A)
- Raised: 2026-12-08
- Prompt (verbatim from the human): "Evaluate Solid.makeLoft for the Matched Luna venturi"

## Problem

The frozen Matched Luna prediction for `venturi_tube_002867_s20260505`
has upstream normalized voxel IoU at 64 of **0.0382**. Gym stops at
`Solid.makeLoft` with `unsupported_api` and reward −1. This is one of 13
unpaired upstream scores in the 720-record C3 replay. The program builds
two smooth lofts, each through eight circular sections in tilted planes,
then cuts the inner solid from the outer one.
[Frozen prediction and grade](../../tests/fixtures/benchcad-vision2code/matched/gpt-6-luna/) ·
[Rotation replay control](../../tests/fixtures/benchcad-vision2code/solid-rotate/replay.json)

Python looks up the factory before evaluating the wire list. Evaluating
one section on its own first stops at `cq.Plane(normal=list, origin=list)`.
Supplying tuples and an explicit X direction reaches
`Workplane.val on a stack without a solid`. The locked oracle produces
the same STEP data when the omitted X direction is replaced with
`(-dy, dx, 0)` for the normals in this program. The existing one-tool
`Solid.cut` already accepts the two standalone solids.
[Plane contract](../adr/0044-cq-plane-sets-an-explicit-drawing-plane.md) ·
[Val contract](../adr/0041-cq-val-reads-the-current-solid-and-bounds-are-in-world-coordinates.md) ·
[Standalone cut](../adr/0045-cq-solid-cones-revolve-a-world-space-profile.md)

## Evidence on the pinned wheel

The local x86-64 probe verified the frozen program and target hashes
against the archived grade. It ran the original and the first two and
three outer sections in the CadQuery 2.3.0 / OCP 7.9.3.0 oracle workers.
The arris 0.13.0 program workers used the same stations, radii and normals,
the explicit X direction above, `Sketch.loft(kind="smooth")` and the
original cut. Each arris stage below completed within the 5 s deadline.

| Result | Oracle volume | arris volume | Largest reported bounds gap |
|---|---:|---:|---:|
| First two outer sections | 0.00107386821 | 0.00107386857 | 1.0e−7 |
| First three outer sections | 0.00528236158 | 0.00530655768 | 0.0202751 |
| Eight-section outer loft | 0.01770172279 | 0.01772852457 | 0.0477884 |
| Eight-section inner loft | 0.01125847066 | 0.01126994427 | 0.0430936 |
| Final hollow tube | 0.00644325213 | 0.00645858029 | 0.0477884 |

Both final bodies have one solid and four faces. The checked arris cut took
1.70–1.75 s locally. The volume gap is about 0.237% and is already present
in both operands. The three-section prefix is a smaller reproducer.
These results locate the discrepancy before the cut and leave circle
correspondence, interpolation and bounds to diagnose. The eight-section
ruled controls hit the 5 s body-worker deadline. The three-section oracle
STEP imported for inspection. The full oracle prediction STEP timed out
in the import worker at 5 s and 30 s. The frozen benchmark target
imported within 5 s.
[Agreement thresholds](../adr/0005-the-agreement-tolerance-is-set-from-a-calibration-set.md) ·
[Prior loft evidence](../adr/0026-a-cq-loft-pairs-world-placed-sections-before-smoothing.md)

Against that target, the direct arris probe scored normalized voxel IoU
at 64 of **0.0343793**, original-coordinate IoU of **0** on the sampled
route, and reward **0.169872** under version 1. If the original eventually
replays with those field scores and all other rows reproduce, the totals
would rise from 297 to 298 paired scores and from 276 to 277 useful pairs.
This was a local diagnostic run of the translated program.
[Comparison rules](../adr/0034-aggregate-matched-vision2code-grades-over-frozen-inputs.md)

## Constraints it runs into

ADR-0026 admits the measured two-section Workplane forms and defers
multi-section interpolation gaps. The pinned wheel exposes smooth lofts
without caller-supplied section parameters. ADR-0005 sets the agreement
thresholds and ADR-0006 requires a verdict for disagreements. SEED §4
and §9 limit compatibility to observed forms and keep CadQuery semantics
in `cq`. The layer rule places any CadQuery frame or wire behavior in
Gym and any kernel capability request with arris. A future admission
would extend the program-facing `Plane`, `Workplane.val` and `Wire`
contracts, with static declarations under ADR-0012. Reward version 1
already scores the resulting geometry.
[Seed](../../SEED.md) · [Wheel API](../ARRIS_API.md#sketch) ·
[Fidelity classes](../adr/0006-a-fidelity-row-is-classed-by-its-statuses-or-by-a-verdict.md) ·
[Static reach](../adr/0012-reach-is-decided-statically-from-the-subsets-declarations.md) ·
[Standalone wire contract](../adr/0047-cq-standalone-polygon-wires-are-closed-in-xz.md)

## The words

The glossary's **loft section** is a closed profile in its drawing frame,
supplied in drawing order. For a future standalone loft, extend the entry
to say that `Workplane.loft` uses drawing order and `Solid.makeLoft` uses
the order of the supplied standalone wires. The current row is an
`unsupported_api` outcome. A positive diagnostic score indicates the
potential for a **useful pair** once the frozen program itself scores.
[Glossary](../../GLOSSARY.md)

## Options

### A — Defer admission and file the measured kernel evidence

Use the three-section prefix to isolate the geometry and bounds gaps,
retain the desired oracle geometry in a regression and send the reduced
evidence to arris. This costs about two Gym plan steps and leaves the
C3 row unpaired while the evidence is resolved. The kernel work depends
on the diagnosis.

### B — Admit the measured smooth circular form now

Support origin and normal lists with implicit X for the observed plane
form, expose one placed circle through `val()`, and accept a list of
placed circular wires for the default smooth factory. This costs about
five to six plan steps including the original replay and corpus checks.
It could add one useful pair sooner. Accepting the observed geometry gap
as policy would need a new ADR and an explicit fidelity verdict. Luna's
other scored venturi, `venturi_tube_000483_s20260507`, still needs
`Vector.normalized` and uses `ruled=True`.
[Frozen Luna programs](../../tests/fixtures/benchcad-vision2code/matched/gpt-6-luna/)

### Do nothing

Park the measurement. Zero plan steps, one upstream-scored row still
blocked at `Solid.makeLoft`, and the reduced evidence stays here.

## Recommendation

Choose A. The probe demonstrates scoring headroom, and the volume gap
starts before the cut. Diagnose the three-section prefix and revisit
admission when correspondence, interpolation and bounds have evidence
consistent with ADR-0026 and ADR-0005. The original prediction would
then need a checked replay within the existing deadlines and matching
comparison digests on x86-64 and aarch64.

## Decision for the human

❓ **Q1 — Admission timing.** Defer admission and take the reduced loft
evidence to arris (A), admit the measured smooth form with an explicit
fidelity decision (B), or park the idea (C)?

➡️ **Yes selects A.** The three-section prefix already exceeds the
fidelity tolerances before the current cut is involved.

*Later*, if the reduced evidence supports admission, decide the precise
plane, wire and loft contract and its glossary wording in a new round.
A new ADR accompanies admission.

## Decision

- **Q1 (2026-12-08)** “yes”. Defer `Solid.makeLoft` admission and file the
  reduced evidence in arris. The consumer report is
  `../arris/docs/ideas/arris-gym-tilted-circle-loft.md` relative to the Gym
  repo root. It records a compact reproducer on 0.13.0 and identifies
  Arris ADR-0129 and ADR-0130 as the next replay candidates. Revisit
  admission and the glossary wording after that replay.

Arris tracks the remaining [measure gaps](https://github.com/arris-labs/arris/blob/50635a4feea093caa45dd33434a630221d7556ee/docs/BACKLOG.md#tilted-venturi-loft-measures-and-admission).
The arris 0.14.0 replay derives the middle section parameter independently
from the oracle STEP. Passing it improves volume, area, centroid and
the tight bounds, with the three measure deltas still outside ADR-0005.
The default loft keeps the 0.13.0 body and its measure errors.
[Three-section prefix](../reports/arris-0.14.0.md#three-section-luna-prefix)
