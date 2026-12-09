# World bounds of a hub and two pitched blades

This reduction keeps two pitched blade prisms and their hub from
BenchCAD `propeller_000368_s20260505`. The hub and a single blade have
the expected bounds. With a second blade, arris 0.14.0 reports the
minimum X past the part by 6.0941127878. Each extremum of the union
is an actual vertex of a blade prism or a stock extremum. The exact
placement and independent section integrals in `tools/cq_closed_forms.py`
give the expected measures. The locked oracle records the same extents
in `oracle.json`.
[Pin report](../../../../docs/reports/arris-0.14.0.md#benchcad)

Adapted geometry from BenchCAD `code_gen` revision
`5919f578ab09ec283603a082fab07c7639ab56eb`, CC-BY-4.0.
[Data attribution](../../c2/benchcad/)
