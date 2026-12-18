# Cadrille SFT stem 685 mesh IoU

The [pinned replay row](../../cadrille/replay/rows.jsonl#L634) has a
successful oracle mesh capture, exact Gym IoU 1 and a failed mesh IoU.
The original meshes cover a cylinder, with an axial split on the
prediction side. Manifold 3.1.1 produces an intersection slightly larger
than half the sum of the input volumes.

The synthetic reduction uses a triangle in the yz plane with base and
height both 1/4, extruded along x from 0 to 1. The reference mesh uses
one strip of quadrilaterals, each split into two triangles. The
prediction inserts a second strip at x = 1/2 and uses opposite
quadrilateral diagonals. Both enclose the same prism. The intersection
and union each have volume (1/4 × 1/4) / 2 = 1/32, so IoU is exactly 1.
`expected.json` contains both triangulations in metric coordinates.

The unmarked test fails with `the mesh pair has an IoU outside [0, 1]`
on the x86-64 Manifold 3.1.1 wheel and the pinned Cadrille source build.
For the reduced meshes the intersection is 1/32 + 1/216172782113783808.
The strict xfail exercises the shared-frame mesh grader.
[Mesh recipe and build](../../../../docs/adr/0059-calibrate-the-cadrille-replay-deadlines.md)

The motivating replay row is CC-BY-NC-4.0. Cadrille by Maksim
Kolodiazhnyi et al. CAD-Recode by Danila Rukhovich, Elona Dupont,
Dimitrios Mallis, Kseniya Cherenkova, Anis Kacem and Djamila Aouada.
[Cadrille](https://arxiv.org/abs/2505.22914) · [CAD-Recode](https://arxiv.org/abs/2412.14042)
