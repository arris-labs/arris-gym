# Exact-route IoU for one of two unit cubes

The candidate occupies `[0, 1]³`. The target consists of that cube and
a second unit cube moved three units along x. The test generates the
target STEP with the same `two-cubes` construction used in the ADR-0048
geometry controls. It also moves the candidate to the other cube.

The intersection volume is one and the union volume is two for either
candidate, giving IoU 0.5. With arris 0.14.0 both omissions take the
exact route and return `0.49999999999999994`. The regression asserts
the closed form. The companion test pins the observed values and
checks that the pair containing both cubes scores exactly one.
[Reproduction](../../../test_benchcad_compound_replay.py)
