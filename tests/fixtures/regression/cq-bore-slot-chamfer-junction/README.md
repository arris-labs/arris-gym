# Chamfer at a bore and slot junction

Reduced from `mounting_plate_016379_s20260505` in
[BenchCAD](https://huggingface.co/datasets/BenchCAD/BenchCAD) `code_gen`,
revision `5919f578ab09ec283603a082fab07c7639ab56eb`,
[CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/).

A 5 mm bore intersects the rectangular through-cut. The top chamfer
crosses their shared junction. Arris 0.14.0 reports
`OpDegenerateError` at `+e44`, `+e31` and `+v20`. Arris 0.15.0
returns a checked solid whose measures agree with the recorded
CadQuery 2.3.0 report. The opening is connected and passes through
the stock, giving one shell of genus one. The stock extrema survive
on the unchamfered face and at the upper face away from the cuts.

`oracle.json` is the report from `tools/oracle_run.py` on this fixture.

The regression is active on arris 0.15.0 and requires every repeat to preserve the recorded measures.
