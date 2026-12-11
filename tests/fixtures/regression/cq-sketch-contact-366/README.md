# Cylinder seam and tangent sketch cut

The right-hand extrusion of CAD-Recode validation stem `366` cuts a
polygon out of a circular sketch. Two sides of the polygon meet
on the cylindrical seam after extrusion. The detached left cylinder
can be omitted and the 0.13.0 `OpDegenerateError` still reports tangent
contact. arris 0.14.0 builds one solid and agrees with the locked
CadQuery 2.3.0 and Open CASCADE 7.9.3.0 oracle in `oracle.json`.
The oracle's STEP data digest matches the upstream reduction.
[arris 0.14.0 reduction](https://github.com/arris-labs/arris/blob/v0.14.0/tests/fixtures/boolean/cad-recode-sketch-contact-366/README.md)

`program.py` retains the right-hand extrusion's geometry from CAD-Recode
validation revision `17d554bbc50a23de6cf6a742a3e0ed867f000153`.
This reduction and its measured data are licensed CC-BY-NC-4.0.
[Original corpus and authors](../../c2/cadrecode/)
