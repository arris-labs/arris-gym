# ADR-0046: `cq.Solid.clean` unifies edge selection when wrapped

- Status: accepted
- Date: 2026-12-07
- Extends: ADR-0040 and ADR-0042

## Context

The second Matched Luna knob reaches `Solid.clean()` after the one-tool
subtraction in ADR-0045. CadQuery solids and compounds inherit
`Shape.clean` in `cadquery/occ_impl/shapes.py`. It returns a new shape
through Open CASCADE's same-domain unification. The pinned arris wheel
has no body operation for that unification. The oracle keeps the knob's
STEP data-section hash through cleanup. Gym keeps the same checked B-Rep
bytes and reward version 1 score in the native probe.
[Measured stages](../../tests/fixtures/solid-cut/) ·
[Pinned wheel API](../ARRIS_API.md#solid) ·
[Standalone subtraction](0045-cq-solid-cones-revolve-a-world-space-profile.md#amendment-2026-12-07--one-tool-subtraction)

## Decision

`Solid.clean(self, /) -> Solid` takes no arguments and returns a frozen
copy with the receiver's body, topology, seam records and bounds policy.
Any arguments raise `UnsupportedApi`. The census declares the zero-argument
form and carries the `Solid` receiver through it.

`Workplane(obj=solid)` uses ADR-0040's unified face boundaries to select
edges and apply blends on the cleaned body. The original branch keeps
its selection behavior. Standalone translation and scaling carry the
selection behavior to the placed copy. New standalone Boolean results
use ordinary selection and can themselves be cleaned. Raw face counts
can differ from CadQuery's. Selectors and blends that need a joined
boundary edge retain the `unsupported_api` outcome. The body worker
checks and serializes the result through its ordinary path.
`Workplane.val()` extracts the body and seam records under ADR-0041.
[Current solid extraction](0041-cq-val-reads-the-current-solid-and-bounds-are-in-world-coordinates.md) ·
[Workplane cleanup](0040-cq-workplane-clean-unifies-selection-on-the-current-solid.md) ·
[Placement and wrapping](0042-cq-solid-scale-copies-about-the-world-origin.md)

## Measured controls

The split cylinder keeps five native faces through cleanup. The locked
oracle merges its split cylindrical side, leaving four. Once wrapped,
parallel-edge chamfers agree under ADR-0005 on the cleaned body and on its
translated and scaled copies. The original branch and a new cut reach
the kernel's tangent-dihedral refusal when the parallel selector keeps
the interior edge. Explicit cleanup of the new cut restores agreement.
A selected rim and an unfiltered chamfer need a joined boundary in the
oracle. Strict regression fixtures keep those oracle outcomes and the
oracle's retained topology through a new cut as the desired results.
The placed cylinder seam retains the seam-only chamfer refusal on both
workers through subtraction, cleanup and wrapping.
[Constructed controls and regressions](../../tests/fixtures/solid-cut/)

The terminal cleanup keeps identical body bytes, judged measures and
score for `lobed_knob_008970_s20260505`. The frozen upstream zero voxel IoU
permits a paired score while the useful pair count stays the same.
[Frozen stage scores](../../tests/fixtures/solid-cut/stages.jsonl)

## Amendment 2026-12-07 — reading a wrapped solid

The Workplane keeps unified selection while operating on the supplied
cleaned solid. `Workplane.val()` extracts a fresh standalone value with the
body and seam records under ADR-0041. Wrapping that value starts with
ordinary edge selection. Call `clean()` on the extracted value to use
unified selection in its new Workplane.

In the split-side parallel-chamfer control, replacing `base.clean()` with
`cq.Workplane(obj=base.clean()).val()` as the chamfering Workplane's input
selects the interior tangent edge and reaches `OpDegenerateError`.
Calling `clean()` on the extracted value reproduces the body hash of the
original wrapped chamfer.
[Split-side control](../../tests/fixtures/solid-cut/#constructed-controls)

## Amendment 2026-12-08 — rotating a cleaned solid

`Solid.rotate` carries unified edge selection to the standalone copy.
Wrapping that copy in `Workplane(obj=solid)` uses unified face boundaries
on the turned body. The split-cylinder control chamfers the two edges
parallel to Y and agrees with the locked oracle under ADR-0005.
[Rotation decision](0043-cq-workplane-rotate-turns-the-current-solid-about-a-world-line.md#amendment-of-2026-12-08) ·
[Standalone controls](../../tests/fixtures/solid-rotate/)
