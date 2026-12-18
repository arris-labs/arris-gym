# Cadrille RL stem 813 mesh intersection

The two eight-vertex prisms are the welded float32 Manifold inputs from
Cadrille RL stem 813 in the original CAD-Recode validation frame. The
fixtures contain metric vertices and oriented triangles.
[Cadrille capture](../../cadrille/) · [Native replay](https://github.com/arris-labs/arris-gym/actions/runs/50204943866)

Each prism extrudes the quadrilateral at vertex indices `1, 2, 4, 6`
over the same x interval. Compute the IoU from the two yz sections.
For each oriented edge of the prediction section, clip the reference
polygon to its left half-plane. For a segment with signed endpoint
determinants `d` and `e`, its crossing is at fraction `d / (d - e)`
along the segment. Use the exact dyadic coordinates and rational
arithmetic. The shoelace sum gives the areas, and the common extrusion
length cancels in the ratio. `expected.json` records that exact ratio.

The rounded binary64 IoU is `0x1.fabc4ccabd428p-1`. The unmodified
aarch64 Manifold 3.1.1 wheel gives `0x1.fabc4ccabd429p-1`, with two
different binary64 coordinates in the intersection. The strict xfail in
the CAD-Recode wheel environment preserves the desired assertion. The
Cadrille source build exercises it on both architectures.
[ADR-0059](../../../../docs/adr/0059-calibrate-the-cadrille-replay-deadlines.md)

CC-BY-NC-4.0. Cadrille by Maksim Kolodiazhnyi et al. CAD-Recode by Danila
Rukhovich, Elona Dupont, Dimitrios Mallis, Kseniya Cherenkova, Anis Kacem
and Djamila Aouada.
[Cadrille](https://arxiv.org/abs/2505.22914) · [CAD-Recode](https://arxiv.org/abs/2412.14042)
