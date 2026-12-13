# CAD-Recode STEP open-loop regressions

These single-solid targets derive from the frozen CAD-Recode validation
references, CC-BY-NC-4.0, revision
`17d554bbc50a23de6cf6a742a3e0ed867f000153`.
[CAD-Recode attribution and capture](../../cadrecode-references/README.md)

| Target | Source stem | Reduction |
|---|---|---|
| `arc-profile` | `47` | Keep only the extruded arc profile and its first subtractive face. This leaves 1 solid and 12 faces from 2 solids and 27 faces. |
| `tangent-join` | `402` | Replace the larger outline with a rectangle and remove the rectangular hole from the smaller prism. The remaining 1 mm radius bore is tangent to the plane at which the prisms join. This leaves 1 solid and 13 faces from 1 solid and 21 faces. |

Both reduced programs agree with the locked oracle under ADR-0005 and the
oracle's exported shapes pass its checker. The matching `fidelity.json`
and `oracle.json` record those checks. Each STEP matches its oracle DATA
hash. arris 0.14.0 refuses both STEP imports with kind `Topology`, reporting
an open loop. The desired result is a checked single-piece body whose
whole-body measures agree with the oracle.
[Measure agreement](../../../../docs/adr/0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)

```sh
uv run --locked --offline pytest -rx tests/test_cadrecode_reference_regressions.py
```
