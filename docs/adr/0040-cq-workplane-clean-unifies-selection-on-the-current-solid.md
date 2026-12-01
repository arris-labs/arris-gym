# ADR-0040: `cq.Workplane.clean` unifies selection on the current solid

- Status: accepted
- Date: 2026-12-01
- Extends: ADR-0022 rule 2

## Context

`Workplane.clean()` is the first blocker for 11 upstream-scored records in
the frozen Vision2Code cylinder replay. Each calls it on the solid returned
by `cut`, which already cleans by default in CadQuery 2.3.0. CadQuery's
`Workplane.clean` applies `Shape.clean()` to shapes on the current stack and
returns a child. The pinned arris wheel has no corresponding body operation.
The human accepted the solid-stack form and its selector scope in `4d6fe9e`.
[Cylinder replay](../reports/benchcad-vision2code-cq-solid.md) ·
[Pinned arris API](../ARRIS_API.md)

## Decision

`Workplane.clean(self) -> Workplane` accepts a solid or compound on the
current stack. Declare one zero-argument form for the census and runtime.
The operation returns a child on the caller's plane with the same solid,
pending context and seam records. An empty stack or one holding points,
wires, a sketch, faces or edges raises `UnsupportedApi` naming
`Workplane.clean`, even when a parent holds a solid. Arguments are refused
by the form declaration.
[ADR-0007](0007-a-cq-workplane-is-a-frozen-stack-over-arris-build.md) ·
[ADR-0012](0012-reach-is-decided-statically-from-the-subsets-declarations.md) ·
[ADR-0016](0016-a-cq-compound-is-one-solid-whose-body-holds-a-shell-per-piece.md)

`faces()` already applies the unified face rules. Use the same groups for
direct `edges()` and blends on the cleaned solid. Edges between members of
a group drop out of the candidates, and a selector or blend that needs a
joined boundary edge retains the existing `unsupported_api` outcome. The
child records unified edge selection for that solid, sharing the existing
rounded-draft behavior. Deriving with the same solid preserves the record,
and `translate` carries it to the moved solid. The receiver's branch keeps
its prior selection behavior. A newly constructed body does not inherit
explicit cleanup.
[ADR-0022](0022-a-cq-face-key-is-arriss-centre-of-mass-and-faces-of-one-surface-that-share-an-edge-are-one-face.md)

Cleanup retains the arris body bytes and its topology. Results follow the
ordinary worker checker and serialization path. Raw face counts can
differ from CadQuery's after cleanup. Reward version 1 continues to score
the body the program returns.
[ADR-0005](0005-the-agreement-tolerance-is-set-from-a-calibration-set.md) ·
[ADR-0021](0021-an-arris-bump-moves-the-recorded-arris-version-not-the-rewards.md)

## Selector controls

The x86-64 run used the locked oracle with Python 3.12.3, CadQuery 2.3.0
and cadquery-ocp 7.9.3.0. Gym used arris 0.12.0. Two oracle runs gave
equal reports after excluding elapsed seconds. The centered through cut
has volume 60, area 110, centroid at the origin and bounds from
`(-2, -2, -2)` to `(2, 2, 2)`. Gym gives one solid of genus 1. The
two disjoint unit cubes have volume 2, area 12 and two solids. Explicit
cleanup in the oracle gives equal measures and STEP data-section hashes
for both constructions.
[Constructed programs and oracle reports](../../tests/fixtures/workplane-clean/)

The split control starts from the cylinder in
`unsupported-edges-unified-face-boundary`. A shifted cutter leaves just
the segment at `Y ≥ 1` of the radius-5, length-4 cylinder along X.
Gym retains two cylindrical faces that meet along an interior edge.
The oracle with `cut(..., clean=False)` also has five faces, and explicit
cleanup brings it to four. The ordinary cut gives the same four faces
and STEP data-section hash in the oracle.
[Original fragment fixture](../../tests/fixtures/cq/unsupported-edges-unified-face-boundary/) ·
[Split construction](../../tests/fixtures/workplane-clean/split-base.py)

After cleanup, `edges("|X").chamfer(0.25)` bevels the two straight
boundary edges at the junction of the curved side and the cutter's
plane. The oracle gives one solid, volume 117.10221651834222 and area
151.01116357904397. A sandbox probe using the existing rounded-draft
record exercised the same unified selector in Gym and gave one solid,
volume 117.1022165183423 and area 151.01116357904405. Both agree
under ADR-0005. The probe's unmarked branch passes the interior edge to
the blend and gets an `OpDegenerateError` on its tangent dihedral.
Four-view dumps of the unchamfered and chamfered solids were inspected
on both kernels.
[Parallel-edge control](../../tests/fixtures/workplane-clean/split-parallel.py)

The rim selected by `edges(">X")` includes a joined arc in CadQuery.
Gym's existing selector refuses that fragment case with
`Workplane.edges('>X') on a split unified face boundary`. The unfiltered
blend also needs the rim and gives `Workplane.chamfer on a split unified
face boundary`. The existing face-selection fragment fixture retains
its refusal.
[Rim selector control](../../tests/fixtures/workplane-clean/split-fragment.py) ·
[Unfiltered blend control](../../tests/fixtures/workplane-clean/split-fragment-blend.py)

## Frozen prediction prefixes

Rerunning the upstream-scored, unsupported programs from the reviewed
cylinder control isolated 11 first calls to `Workplane.clean`. Prefixes
return the cut or the explicit cleanup. Each of the 22 oracle runs was
`ok` and every before/after pair has identical measures, face counts and
STEP data-section hashes. The 11 pre-clean Gym prefixes were `ok` and
agree under ADR-0005. The predictions have six terminal cleanup calls
and five that subsequently need `Workplane.val`.
[Prefix reports and input hashes](../../tests/fixtures/workplane-clean/vision2code-prefixes.jsonl) ·
[Frozen prediction bundles](../../tests/fixtures/benchcad-vision2code/)

| Cohort / arm | Official record ID | Oracle faces before → after | Gym faces before | Next call |
| --- | --- | ---: | ---: | --- |
| expansion / `gpt-6.1-terra` | `lobed_knob_007598_s20260505` | 11 → 11 | 71 | terminal |
| expansion / `gpt-6.1-terra` | `lobed_knob_007894_s20260505` | 11 → 11 | 76 | terminal |
| matched / `gpt-6.1-terra` | `lobed_knob_008148_s20260505` | 10 → 10 | 65 | terminal |
| matched / `gpt-6.2-sol` | `lobed_knob_001098_s20260505` | 11 → 11 | 64 | `Workplane.val` |
| matched / `gpt-6.2-sol` | `lobed_knob_005851_s20260505` | 11 → 11 | 53 | terminal |
| matched / `gpt-6.2-sol` | `lobed_knob_007888_s20260505` | 12 → 12 | 74 | `Workplane.val` |
| matched / `gpt-6.2-sol` | `lobed_knob_008148_s20260505` | 10 → 10 | 64 | `Workplane.val` |
| matched / `gpt-6.2-sol` | `lobed_knob_008476_s20260505` | 10 → 10 | 31 | `Workplane.val` |
| matched / `gpt-6.2-sol` | `lobed_knob_008970_s20260505` | 8 → 8 | 22 | `Workplane.val` |
| matched / `gpt-6.2-sol` | `lobed_knob_009650_s20260505` | 11 → 11 | 36 | terminal |
| matched / `gpt-6.2-sol` | `lobed_knob_011510_s20260505` | 9 → 9 | 38 | terminal |

[Full cleanup replay and CI evidence](../reports/benchcad-vision2code-workplane-clean.md#cross-architecture-verification)
