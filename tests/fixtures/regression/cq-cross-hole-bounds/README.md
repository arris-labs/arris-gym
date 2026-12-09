# cq-cross-hole-bounds

Shrunk from the 5 `shaft_collar` programs of [BenchCAD](https://huggingface.co/datasets/BenchCAD/BenchCAD) `code_gen` at revision `5919f578ab09ec283603a082fab07c7639ab56eb`, [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/), that end `ok` on both sides and no rule classes (`_004211`, `_004399`, `_007583`, `_017335`, `_017997`, all `_s20260505`); the shape of the programs, not their text. Each is a collar (a cylinder, bored by `faces(sel).workplane().hole(d)`) cut across by a set-screw hole, a thin cylinder along a diameter, at mid-height or (two of them) on an end face. The bore and the `hole` are not at fault: the same cross hole in the solid cylinder, with no `hole`, ends the same. Here a cylinder of radius 2, z 0..2, is drilled across along y at z = 1 by a hole of radius 0.5.

Two kernels, two measures, both held to the closed form of `expected.json`'s `note`:

- arris 0.10.0 builds the closed form's volume, area and centroid (to 3e-10, 6e-10 and 4e-11), but its body box reaches y = +-2.0012288786, 1.23e-3 past the cylinder, where ADR-0005 holds a box to the part's extent plus the kernel's padding (2e-7). `Model.bounds` of each of the two edges the hole leaves on the side wall (NURBS curves) gives that box, and the side wall's box is the union of its edges'; a tessellation at a chord of 1e-4 reaches |y| = 2.000000003. The geometry is the closed form's; its box is not. arris documents a NURBS curve's box as its control hull's, an outer bound (`DATA-MODEL.md`, `Curve::bounds`), so no arris query gives this body a tight box. In the five corpus rows the gap is 5e-4 to 1e-3 along the axis the set screw runs; each row's apex of the cross hole on the collar's outer wall is the part's extent there.
- CadQuery 2.3.0 gives the cylinder's box (to its 1e-7), but a volume 3.1e-5 and an area 1.1e-5 off (relative) and a centroid 2.6e-5 in x off the closed form (V = 22.015212372824433, A = 61.04907558671789, x̄ = 2.58e-5 where the part is symmetric in x): Open CASCADE wrong, as on the other cylinder-cylinder sections of the table (`t_pipe_fitting`). Its record is `oracle.json`, the report of `uv run tools/oracle_run.py tests/fixtures/regression/cq-cross-hole-bounds/program.py` (2026-11-14, `seconds` left out); the fixture holds arris, and the rows' class comes from arris's box.

Since both sides miss the closed form, no closed-form verdict passes `compare` (it holds the exonerated side to it), and the rows are `arris_bug` by this fixture (`tests/fixtures/c2/benchcad/verdicts.json`), each only after `tools/cq_closed_forms.py`'s `check_bounds_cause` has found its cause here: both sides `ok`, arris's box past the oracle's by more than ADR-0005's 1e-6 (the padding alone is 2e-7), volume and area within 1e-4 of each other and the face counts within 2: once arris reports a tight box they are `occt_wrong` by a closed form. A row with another cause stays unclassified until it is read on its own (`shaft_collar_004924` is `occt_wrong` by a closed form of its own, `shaft_collar_016155` `arris_bug` by `cq-chamfers-overlap-on-a-face`).

The regression passes on arris 0.14.0. The transverse bore changes
the cylinder's Y extent by at most 2.03e−7 including kernel padding.
The volume and area are within 1.5e−11 and 2.6e−11 of the closed form.
[Pin report](../../../../docs/reports/arris-0.14.0.md#pre-pin-controls)

Still failing as above on arris 0.11.1, the same words and numbers (plans/bump-arris-0-11 step 3, 2026-11-16).

On arris 0.13.0, four additional previously refused, end-drilled
collars build and show the same loose bounds. Their exact program
hashes and the independent section integrals are checked by
`tools/cq_closed_forms.py`. The published bounds miss the construction
only outward past ADR-0005's limit. The isolated body worker reads the
native bodies and checks them with `Model.tight_bounds`, bringing every
judged measure inside the independent limits. The pinned Open CASCADE
bounds agree with the construction and its default integrated measures differ. The 0.13.0 fidelity
rows keep the published bounds and cite this regression.
[Source-geometry integrals](https://github.com/arris-labs/arris/blob/v0.13.0/tests/fixtures/regression/benchcad-shaft-collars.md#independent-integration-of-the-source-geometry)

Two end-drilled collars still have a loose box on 0.14.0.
[Filleted end control](../cq-cross-hole-through-filleted-rims/)
