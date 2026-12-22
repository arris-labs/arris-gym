# Two-arc profile cut at the shared axial line

The right-hand extrusion of CAD-Recode validation stem `394` cuts a
rectangle through a section made from two arcs. One corner crosses
their shared axial line. With the detached left box and top cylinder omitted,
arris 0.13.0 still refuses the tangent contact with `OpDegenerateError`.
arris 0.14.0 builds two solids. Their measures agree with the locked
CadQuery 2.3.0 and Open CASCADE 7.9.3.0 oracle in `oracle.json`.
The oracle's STEP data digest matches the upstream reduction.
[arris 0.14.0 reduction](https://github.com/arris-labs/arris/blob/v0.14.0/tests/fixtures/boolean/cad-recode-sketch-contact-394/README.md)

`render.py` adds a detached unit box at `(0, -100, 0)`. The box increases
the body diagonal and therefore the default picture chord. The result
passes body validation. At this chord the kernel reports
`MeshFaceError` for a crossing polygon segment during tessellation.
The strict xfail in `test_picture.py` requires `dump_png` to draw the
checked body.
With the box at `(0, -75, 0)` or `(0, -110, 0)`, the picture succeeds.
[Pin report](../../../../docs/reports/arris-0.14.0.md#cad-recode)

`program.py` and `render.py` adapt the right-hand extrusion's geometry from
CAD-Recode validation revision `17d554bbc50a23de6cf6a742a3e0ed867f000153`.
These reductions and their measured data are licensed CC-BY-NC-4.0.
[Original corpus and authors](../../c2/cadrecode/)

On arris 0.15.0 the checked body also renders a nonempty PNG at the picture chord.
