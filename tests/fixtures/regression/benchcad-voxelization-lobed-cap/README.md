# BenchCAD voxelization of a lobed cap

Reduced from GPT-6 Luna's BenchCAD Vision2Code prediction for
`lobed_knob_001098_s20260505`. The matched capture has the exact program
and the target's corpus attribution. This reduction keeps the central
cylinder and the first two intersecting lobes and removes the bore,
boss and placement along Z. The upstream helper exports one solid.
Its normalized voxel IoU against itself should be 1.
[Matched capture](../../benchcad-vision2code/matched/README.md)

The pinned upstream scorer returns 0.0000 on x86-64 with the locked
oracle environment and the 2.5 GiB address-space limit in ADR-0032.
The local run's `diagnostic-reduced.txt` traces a `MemoryError` in the
first voxelization when Trimesh requests a 513 MiB array with shape
`(7471104, 3, 3)` and dtype `float64`. The central cylinder alone and
the first union alone each scored 1.0000 when compared with themselves
under the same limit.
[Diagnostic run](../../benchcad-vision2code/matched/README.md#grading-evidence) ·
[Isolation and pins](../../../../docs/adr/0032-freeze-benchcad-vision2code-targets-from-the-pinned-regrader.md#isolation-and-pins)

Run the regression offline with the pinned upstream checkout and oracle
environment.

```sh
BENCHCAD_CHECKOUT=.scratch/benchcad-v2c-upstream \
  uv run --locked pytest tests/test_benchcad_vision2code.py -m oracle \
  -k lobed_cap_identity
```
