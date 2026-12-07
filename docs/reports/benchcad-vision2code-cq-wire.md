# Vision2Code standalone wire and placed box replay

Standalone polygon wires, XZ prism extrusion and placed boxes bring
Matched Astra's frozen phone stand to useful paired scoring. Matched Luna
builds its first panel and reaches `Solid.rotate`. Across 720 Gym records
and 310 upstream scores, the replay reaches **296 paired scores and 276
useful pairs**, up from 295 and 275. A useful pair has positive voxel IoU
from both graders.
[Factory contract](../adr/0047-cq-standalone-polygon-wires-are-closed-in-xz.md) ·
[Positional Vector control](benchcad-vision2code-workplane-translate-vector.md)

## Local replay

The eleven-arm replay at `3892ac5` uses arris 0.13.0, reward version 1,
four workers, 5 s program and target deadlines and a 60 s scoring deadline.
All frozen inputs match the control and 718 Gym rows agree field for
field. The two changed rows are in the Matched Astra and Matched Luna
arms. Ten arms retain both canonical digests. Luna's score message
changes in the Gym row. The Gym digest and comparison report omit
that message. The mean Gym reward over all 720 records moves from
−0.492333 to −0.490678. The eleven replay commands took a combined
155.55 s on an AMD Ryzen 9 7950X (x86-64).
[Replay sequence](../../tools/benchcad/README.md#translation-replay) ·
[Frozen input hashes, both rows and per-arm digests](../../tests/fixtures/benchcad-vision2code/cq-wire/replay.json)

| Gym score status | Positional Vector control | Standalone wire replay |
|---|---:|---:|
| `ok` | 296 | 297 |
| `unsupported_api` | 80 | 79 |
| `arris_refusal` | 10 | 10 |
| `runtime` | 5 | 5 |
| `syntax` | 329 | 329 |
| `timeout` | 0 | 0 |
| Total | 720 | 720 |

## Changed records and remaining blockers

Astra's `phone_stand_000985_s20260505` advances from
`unsupported_api` at `cq.Wire` to `ok`. It finishes three box cuts and
cleanup with one solid, 25 planar faces and volume
`0.06839770486842105`. The locked oracle for the original gives one
solid, 25 faces and volume `0.06839770486842106`. Volume, area,
centroid and bounds agree under ADR-0005.
[Original and edited programs, measures and licence](../../tests/fixtures/cq-wire/) ·
[Agreement tolerance](../adr/0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)

| Matched Astra | Upstream voxel IoU at 64 | Gym exact IoU | Gym voxel IoU at 64 | Gym reward |
|---|---:|---:|---:|---:|
| Original | 0.0373 | 0 | 0.037255793 | 0.191538302493 |
| Edited Workplane control | — | 0 | 0.037255793 | 0.191538307421 |

Both Gym bodies tessellate to 88 triangles. Their triangle coordinates
and order differ, which changes seeded surface sampling. The surface
term moves from `0.026239788977610937` to `0.026239752468439022`,
accounting for the reward decrease of approximately `4.93e-9`.
The measures and topology terms and both IoUs agree. The field Chamfer
increases from `116.63380474282569` to `116.6354722229996`.
[Edited control comparison](../../tests/fixtures/cq-wire/README.md#placed-box-controls)

Luna's `phone_stand_007788_s20260505` advances from `cq.Wire` through
extrusion to `unsupported_api` at `Solid.rotate`. Its upstream voxel
IoU is zero and its Gym reward remains −1. Of the 310 upstream-scored
records, 14 still lack a paired score. All 14 stop during program
execution. Ten end at a kernel refusal. Six have self-crossing profiles,
three have tangent contacts within a lump, and
`lobed_knob_008476_s20260505` reaches its second fuse and reports
`kernel bug: one curve entered twice on a face was not found`.
[Remaining blockers by arm and record](../../tests/fixtures/benchcad-vision2code/cq-wire/replay.json) ·
[Reduced cylinder bridge](../../tests/fixtures/regression/cq-fuse-cylinder-bridge/)

| First unsupported form | Upstream-scored records |
|---|---:|
| `Solid.rotate` | 1 |
| `Solid.makeLoft` | 1 |
| `Vector.normalized` | 1 |
| `Workplane.add` | 1 |

## Local deadline probe

The standalone score and each of the four concurrent scores reproduce
the Matched Astra replay score digest
`da78c0fbd13442f0b3cdab6e42f1afd88f645230c23e78b36813a6805cfbdeb5`.
The table gives seconds remaining at completion, rounded to three
decimal places.
[Full timing margins](../../tests/fixtures/benchcad-vision2code/cq-wire/replay.json)

| Record | Program | Target | Scoring | Minimum concurrent scoring |
|---|---:|---:|---:|---:|
| `phone_stand_000985_s20260505` | 4.827 | 4.978 | 59.705 | 59.686 |

```sh
uv run --locked --offline python tools/benchcad/timing.py "$root/matched/gpt-6.2-astra" \
  --record-id phone_stand_000985_s20260505
BENCHCAD_CQ_WIRE_BEFORE="$control" BENCHCAD_CQ_WIRE_REPLAY="$root/replay" \
  uv run --locked --offline pytest tests/test_benchcad_cq_wire_replay.py
```

## Cross-architecture verification

The gate and replay matrices pass on x86-64 and aarch64 at
`5dcb04c3ad1e`. The two Vision2Code jobs write identical
`rescore.json` and `comparison.json` files for all eleven arms. Each
architecture reproduces the 296 paired scores and 276 useful pairs at
the established deadlines. The four concurrent timing scores on each
architecture reproduce Astra's committed score digest.
[GitHub Actions run](https://github.com/arris-labs/arris-gym/actions/runs/47915370422)

| Architecture | Program margin (s) | Target margin (s) | Score margin (s) | Smallest concurrent score margin (s) | Artifact |
|---|---:|---:|---:|---:|---|
| x86-64 | 4.777 | 4.951 | 59.529 | 59.219 | [Astra timing](https://github.com/arris-labs/arris-gym/actions/runs/47915370422/artifacts/16102556617) |
| aarch64 | 4.755 | 4.971 | 59.418 | 59.344 | [Astra timing](https://github.com/arris-labs/arris-gym/actions/runs/47915370422/artifacts/16101329348) |

C1 reproduces all 300 fidelity agreements and all 300 exact-IoU-1
scores. C2 reproduces reach of 15,656 of 17,900 BenchCAD programs with
12,824 agreements, and 968 of 968 CAD-Recode programs with 916
agreements. Both C2 corpora have zero unclassified rows, timeouts and
in-subset `cq_bug` rows. The BenchCAD census places all 405
`cq.Wire.makeHelix` calls outside the subset.

| Artifact | Canonical digest on both architectures |
|---|---|
| C1 fidelity | `1d4c45df5c6fe1d78ed31d589a53cbfb79140f00bca0e963310715de4cd27295` |
| C1 rescore | `51725f9290e773ea691a977f590ee48dae4fe0dbf6dec046ce1489bca02f177e` |
| C2 BenchCAD fidelity | `c305ae84738b819ca4c69c17d9cc18de50fdd8216253fede8027c83f40928782` |
| C2 BenchCAD oracle | `db298f073af368bc5a73f6856134cd0c8bcafa4bb3a9f6a7911de668fd49136b` |
| C2 CAD-Recode fidelity | `deb1789fa4e1bfddbc108c3bb58bfb247ee3673221caa9f4637a62e8aa66153d` |
| C2 CAD-Recode oracle | `8d28ce1199f0b98f0878bdd63789fcfed2ee2e2648178b9a7289b17f2c1f195f` |

C2 wall times cover the full corpus jobs in GitHub Actions. The
Vision2Code wall times sum the eleven replay commands.

| Replay | x86-64 wall (s) | aarch64 wall (s) | Artifacts |
|---|---:|---:|---|
| C1 fidelity | 80.19 | 36.86 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47915370422/artifacts/16102028659) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47915370422/artifacts/16102599270) |
| C1 rescore | 472.95 | 336.61 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47915370422/artifacts/16104115507) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47915370422/artifacts/16102993226) |
| C2 BenchCAD | 3570.00 | 2322.00 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47915370422/artifacts/16108257132) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47915370422/artifacts/16105968218) |
| C2 CAD-Recode | 152.00 | 78.00 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47915370422/artifacts/16101189686) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47915370422/artifacts/16101263486) |
| Vision2Code | 449.12 | 239.00 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47915370422/artifacts/16101669916) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47915370422/artifacts/16101759720) |

## Verification after retirement review

The retirement review found that classes resembling lists or numbers
could reach the factories through the shared form checker. The repairs
check the actual types and stored list contents. The concave fixture
also reuses one wire for extrusions in both directions.

The follow-up run at `b1f385a` repeats the gate, the four-worker Astra
timing probe and all eleven Vision2Code arms on both architectures. All
44 replay JSON files match the full CI run byte for byte. The smallest
concurrent score margins are 58.993 s on x86-64 and 59.373 s on aarch64.
The pinned BenchCAD and CAD-Recode sources contain none of the three
factory names, so the corpus results come from the full run above.
[Follow-up run](https://github.com/arris-labs/arris-gym/actions/runs/47934364750) ·
[x86-64 replay](https://github.com/arris-labs/arris-gym/actions/runs/47934364750/artifacts/16112810495) ·
[aarch64 replay](https://github.com/arris-labs/arris-gym/actions/runs/47934364750/artifacts/16112660363)
