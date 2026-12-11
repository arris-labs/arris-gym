# Transverse cut through the filleted end of a collar

The remaining loose bounds of BenchCAD shaft collars
`013346` and `017799` occur when a transverse bore opens at the top
of a filleted annular stock. This reduction uses a radius-8, length-4
annulus with a radius-4 bore, radius-1 fillets and a radius-1.1 cross bore.
Removing the opposite rim fillet makes the reduced overrun disappear.

The collar reaches ±8 in both radial axes beyond the transverse cut and
±2 on its axis. The annular section and bore surface integrals in
`tools/cq_closed_forms.py` give the expected volume, area and centroid.
The locked oracle reports the expected box in `oracle.json`.
arris 0.14.0 makes one solid. Its reported Z bounds reach ±8.0014879513.
[Pin report](../../../../docs/reports/arris-0.14.0.md#benchcad)

Adapted geometry from BenchCAD `code_gen` revision
`5919f578ab09ec283603a082fab07c7639ab56eb`, CC-BY-4.0.
[Data attribution](../../c2/benchcad/)
