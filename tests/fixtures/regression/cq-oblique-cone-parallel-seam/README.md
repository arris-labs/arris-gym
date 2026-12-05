# cq-oblique-cone-parallel-seam

This frustum has radii 2 and 1, height 1, and world direction ((1,1,0)).
The axial and radial components of its seam direction have equal magnitude.
The meridian can put the seam parallel to Y, as in the locked oracle, or
give it a nonzero component in Z, as in the native revolve. The oracle
selects the seam and the chamfer reports
`Standard_Failure: There are no suitable edges for chamfer or fillet`.
The original Gym selection was empty. Its chamfer raised the caught
`ValueError` and the program returned the original cone.

The desired Gym outcome is `unsupported_api` at the parallel selector.
[Locked oracle report](oracle.json) ·
[ADR-0020](../../../../docs/adr/0020-a-cq-edge-selection-ranks-edges-by-their-centre-of-mass-and-a-blend-passes-over-seams-in-one-call.md)

```sh
uv run --locked --offline python tools/oracle_run.py --out /tmp/oblique-cone.jsonl \
  tests/fixtures/regression/cq-oblique-cone-parallel-seam/program.py
```

The recorded report omits elapsed time.
