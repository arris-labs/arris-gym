# CAD-Recode mesh volume

The replay timing job found differences in the last bits of mesh IoU for
stems 26 and 750. The inputs come from the CAD-Recode validation revision
`17d554bbc50a23de6cf6a742a3e0ed867f000153`, CC-BY-NC-4.0, with
frozen model captures in the CAD-Recode validation replay fixture.
[CI run](https://github.com/arris-labs/arris-gym/actions/runs/49387680733) ·
[Frozen replay](../../cadrecode-model/README.md)

The reduction uses analytically triangulated concentric cubes. In the
shared metric frame their side lengths are 1/2 and 1/8, both exactly
representable. The smaller cube is their intersection and the larger is
their union, so the mesh IoU is exactly 1/64. Manifold 3.1.1's native
volume calculation returned an IoU of 0.015624999999999997 on x86-64.
The regression checks the grade from the shared frame through the Boolean
and volume calculation using exact equality.
