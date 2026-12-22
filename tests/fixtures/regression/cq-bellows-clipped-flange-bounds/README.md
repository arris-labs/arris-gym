# Bounds of clipped bellows flanges

Reduced from `bellows_000163_s20260507` in
[BenchCAD](https://huggingface.co/datasets/BenchCAD/BenchCAD) `code_gen`,
revision `5919f578ab09ec283603a082fab07c7639ab56eb`,
[CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/).

The profile has two flanges of radius 15.19. Four cutters of radius 1.015
at pitch radius 14.825 remove each cardinal extreme from both ends.
The circle intersection gives the remaining extent
`(15.19² + 14.825² − 1.015²) / (2 × 14.825)`, about 15.159747 on
both horizontal axes. The surviving inner profile has smaller radii.
The Y endpoints survive and the centered through bore gives genus one.

Arris 0.15.0 returns the uncut radial extent of about 15.19 with padding.
The pinned oracle agrees with the independent extent within its padding.
`oracle.json` holds the report from `tools/oracle_run.py`.
