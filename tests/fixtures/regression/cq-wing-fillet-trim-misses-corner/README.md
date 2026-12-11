# Wing fillet trim misses its corner

The right wing and bored tapered hub of
`wing_nut_000078_s20260505` reproduce the corpus refusal after the
opposite wing is omitted. arris 0.14.0 returns the trim-fit refusal
with two edge entities. The locked CadQuery 2.3.0 and Open CASCADE
7.9.3.0 oracle builds an invalid body, recorded in `oracle.json`.
[arris invalid control evidence](https://github.com/arris-labs/arris/blob/v0.14.0/tests/fixtures/blend/benchcad-wing-fillet-corner/invalid-refusals.json)

Adapted geometry from BenchCAD `code_gen` revision
`5919f578ab09ec283603a082fab07c7639ab56eb`, CC-BY-4.0.
[Data attribution](../../c2/benchcad/)
