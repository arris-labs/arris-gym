# arris 0.14.0 replay

## Pre-pin controls

The x86-64 control used Python 3.12.3, the repository's 0.13.0 environment,
and a separate Python 3.12.13 environment synced from the same lock before
replacing arris with the published 0.14.0 wheel. Both used NumPy 2.3.4.
Each row used Gym's 5 s deadline for execution and body validation.
All five 0.13.0 regression cases reproduced their strict xfails. On
0.14.0, each passed its existing closed-form assertions in five distinct
executions. The initial local probe took at most 1.12 s per candidate,
including the Luna prefix. The two-architecture timing work uses separate
controls. [arris 0.14.0 release notes](https://github.com/arris-labs/arris/blob/v0.14.0/CHANGELOG.md)

| Control | arris 0.13.0 | arris 0.14.0 |
|---|---|---|
| [Cylinder with a transverse bore](../../tests/fixtures/regression/cq-cross-hole-bounds/) | `ok`, Y bounds extend past the stock by 0.00122888 | `ok`, excess falls to 2.03e−7 |
| [Axis norm underflow](../../tests/fixtures/regression/arris-rotate-axis-norm-underflow/) | `arris_refusal`, `OpDegenerateError` | `ok`, correct quarter-turn |
| [Axis norm overflow](../../tests/fixtures/regression/arris-rotate-axis-norm-overflow/) | `ok`, box stays in its original orientation | `ok`, correct quarter-turn |
| [Subnormal squared axis norm](../../tests/fixtures/regression/arris-rotate-axis-norm-subnormal/) | `checker_fail`, edge, vertex and pcurve violations | `ok`, correct quarter-turn |
| [Scale provenance lookup](../../tests/fixtures/regression/arris-scale-provenance-lookup/) | `runtime`, the bulk map and point lookups disagree for nine edges and eight vertices | `ok`, all edge and vertex lookups agree with the bulk map |

The axis cases all rotate the same box. The expected volume is 48 and
area is 88 for both orientations. Checked bodies have six planar faces,
one shell and one solid. In the following table, recurring bounds are
shown to nine decimal places and axes are ordered XYZ.

| Control and wheel | Volume | Area | Centroid | Lower bounds | Upper bounds |
|---|---:|---:|---|---|---|
| Transverse bore, 0.13.0 | 22.01588786030525 | 61.049775010697424 | (1.69e−10, −1.71e−16, 1) | (−2.000000200, −2.001228879, −0.000000200) | (2.000000200, 2.001228879, 2.000000200) |
| Transverse bore, 0.14.0 | 22.015887866282537 | 61.04977497483367 | (−8.92e−13, −1.31e−16, 1) | (−2.000000200, −2.000000203, −0.000000200) | (2.000000200, 2.000000203, 2.000000200) |
| Overflow axis, 0.13.0 | 48.00000000000001 | 88.00000000000004 | (3, 5, 7) | (1.999999800, 2.999999800, 3.999999800) | (4.000000200, 7.000000200, 10.000000200) |
| All three axes, 0.14.0 | 48 | 88.00000000000004 | (−5, 3, 7) | (−7.000000200, 1.999999800, 3.999999800) | (−2.999999800, 4.000000200, 10.000000200) |
| Scale provenance, 0.14.0 | 7.999999999999999 | 24.000000000000007 | (1, 1, 1) | (−0.000000400, −0.000000400, −0.000000400) | (2.000000400, 2.000000400, 2.000000400) |

The transverse bore has two cylindrical and two planar faces, one shell,
one solid and genus 1 on both wheels. Its body digest stays
`c4a1f18ed191251d6ab52193a6b0906cb0533def5a46c1fdb7a48ff4075a426c`.
The physical Y extrema are ±2, reached on uncut stock above or below the
bore. The 0.14.0 volume and area are within 1.5e−11 and 2.6e−11,
respectively, of the fixture's independent integrals. The fixture's oracle
report also has small volume, area and centroid errors against those
integrals. On 0.13.0, the underflow, subnormal and provenance cases ended
before they produced checked measures.

The API generated from the installed wheels differs only by the optional
keyword-only `section_parameters` on
`Model.loft` and `Sketch.loft`. Gym's two-section ruled draft and
two-section smooth Workplane loft both omit the keyword.
[Draft call](../../src/arris_gym/cq/_draft.py) ·
[Workplane call](../../src/arris_gym/cq/_workplane.py)

## Three-section Luna prefix

These checks use the first three outer circles of the frozen Matched
Luna prediction for `venturi_tube_002867_s20260505` (BenchCAD CC-BY-4.0,
prediction under OpenAI API terms). The reduced arris program is:

```python
from arris.build import Sketch, Workplane

sections = (
    ((-0.43, -0.07, 0), (0.75, -0.18, 0), 0.105),
    ((-0.3994860799999999, -0.07570496, 0), (0.775344, -0.106272, 0), 0.105),
    ((-0.25137056, -0.06995072000000001, 0), (0.863256, 0.149472, 0), 0.075),
)

profiles = [
    Workplane.of(origin, normal, x_axis=(-normal[1], normal[0], 0)).circle(radius)
    for origin, normal, radius in sections
]
result = Sketch.loft(profiles, kind="smooth")
```

The locked CadQuery 2.3.0 and OCP 7.9.3.0 oracle workers use
`cq.Workplane(cq.Plane(origin=origin, normal=normal)).circle(radius).val()`
for each section and `cq.Solid.makeLoft(wires)` for the loft. This
reproduced the recorded STEP data digest
`2cf21e9854d05f5798b35b6b6fc7083a558691f72737f1224783513c76528613`.
The default arris bodies shared digest
`a34bb5641960dda0d8eee5127eb61487f202a94ce485372f46d90d0493f6ca69`
and identical measures. The explicit-parameter body digest is
`8311e3ed7fbb5359f61fd14ad79ee374e3d08241d488847d1b9b45c7dc5100d8`.
All runs were `ok` with three faces and one solid.
[Deferred CadQuery admission](../ideas/solid-makeloft-luna-venturi.md)

| Loft | Volume | Area | Centroid (XYZ) |
|---|---:|---:|---|
| Oracle | 0.005282361577924689 | 0.1632128206476805 | (−0.349999299968078, −0.0825658487199235, 3.29e−17) |
| Default, both wheels | 0.005306557681738822 | 0.16354284063617336 | (−0.349829701007760, −0.0828008914250598, −8.52e−19) |
| Explicit, 0.14.0 | 0.005282362830290307 | 0.16321282109026655 | (−0.349999512584927, −0.0825695114490767, −2.34e−18) |

| Loft | Lower bounds (XYZ) | Upper bounds (XYZ) |
|---|---|---|
| Oracle | (−0.454504259677, −0.182127419777, −0.105271815346) | (−0.238574673864, 0.032100766708, 0.105271815346) |
| Default, both wheels | (−0.454504360010, −0.202402490596, −0.107999572008) | (−0.238574573690, 0.032100866708, 0.107999572008) |
| Explicit, 0.14.0 | (−0.454504360010, −0.201717784363, −0.108139831056) | (−0.238574573690, 0.032100866708, 0.108139831056) |

### Oracle section parameter

The oracle STEP side surface (`#40`) is an unweighted Bézier patch of
degree 12 around the ring and degree 2 along the loft. Its first row,
`#41`, `#42`, `#43`, is the seam from the first to the last section.
The endpoints are on the input circles' positive X axes in their drawing
frames. Let `d0`, `d1` and `d2` be the three poles' signed distances from
the middle drawing plane. The unique root in (0, 1) of
`d0*(1-t)**2 + 2*d1*t*(1-t) + d2*t**2` is `0.17308586586083582`.
At that parameter, the other Bézier pole rows locate the same plane within
2.8e−13. The seam agrees with the exact middle circle's positive X point
within 2.0e−14. Sampling the transverse polynomial in 2,001 evenly spaced
positions gives a maximum middle-circle radius error of 1.45e−8.

Passing `section_parameters=(0.0, 0.17308586586083582, 1.0)` to the reduced
arris program drops the relative volume gap from 0.00456 to 2.37e−7, the
relative area gap from 0.00202 to 2.71e−9 and the centroid distance over
the box diagonal from 7.84e−4 to 9.92e−6. Gym's recorded box, from
`Model.bounds`, still exceeds the oracle box by up to 0.0195904.

A separate `Model.tight_bounds` query on the 0.14.0 checked body bytes
reports lower Y of −0.182434540832 and upper Z of 0.105249926820 with
default parameters. Its largest box difference from the oracle is
0.000307121. With explicit parameters those coordinates reach
−0.182127325843 and 0.105271729686, and the maximum difference is about
1.00e−7 across all six coordinates. The explicit parameter resolves the
tight box within the ADR-0005 bounds tolerance. The volume, area and
centroid still exceed their agreement thresholds even with that box, and
`Solid.makeLoft` stays deferred.
[ADR-0005](../adr/0005-the-agreement-tolerance-is-set-from-a-calibration-set.md)

## Deadline probes

The four-worker probes on x86-64 and aarch64 support keeping the existing
deadlines for the full replays. The smallest measured wall margins were
205.99 s at 240 s for BenchCAD execution, 40.07 s at 60 s for C1 scoring,
and 4.16 s for the program, 4.87 s for the target and 42.41 s for
four concurrent scores on the Vision2Code Terra record. Terra used 5 s
for the program and target and 60 s for scoring. CAD-Recode keeps the
30 s execution deadline from ADR-0030 and is checked in its full replay.
[ADR-0030](../adr/0030-c2-fidelity-replays-committed-oracle-reports.md) ·
[ADR-0031](../adr/0031-calibrate-the-benchcad-slice-score-deadline.md)

The successful run used plan-ref commit
`840bcf3fa632af92c5d4e7654c7eafb2872eb780`. Each job installed the locked
environment under `RUNNER_TEMP` and replaced only arris with the 0.14.0
wheel. The probes recorded NumPy 2.3.4 and reward version 1. Both jobs had
affinity to logical CPUs 0–3. The CPU quota file was unavailable. The
first submission failed workflow validation before any job started.
Moving the temporary environment path into the install step resolved the
invalid job-level reference to the `runner` context.
[Initial run](https://github.com/arris-labs/arris-gym/actions/runs/48404386859) ·
[Successful run](https://github.com/arris-labs/arris-gym/actions/runs/48406426889)

| Architecture | CI image label | CPU | Python | glibc |
|---|---|---|---|---|
| x86-64 | `ubuntu-latest` | AMD EPYC 9V45, 2 cores × 2 threads | 3.12.16 | 2.43 |
| aarch64 | `ubuntu-24.04-arm` | ARM Neoverse-V3, 4 cores × 1 thread | 3.12.3 | 2.39 |

The artifacts contain the machine settings, selected stems, JSON timings
and canonical replay tables. The margins subtract the measured elapsed
wall time from the corresponding deadline. C2 measures candidate program
execution and body validation together. The score and Terra timings
include call overhead.
[x86-64 job](https://github.com/arris-labs/arris-gym/actions/runs/48406426889/job/148669843781) ·
[x86-64 artifact](https://github.com/arris-labs/arris-gym/actions/runs/48406426889/artifacts/16333599926) ·
[aarch64 job](https://github.com/arris-labs/arris-gym/actions/runs/48406426889/job/148669843015) ·
[aarch64 artifact](https://github.com/arris-labs/arris-gym/actions/runs/48406426889/artifacts/16336373362)

### C2 BenchCAD candidate execution

`cq_corpus.py --slice` selected the same four stems as the 0.13.0 probe
and used the full pinned oracle and verdict inputs. The primary verdict
file includes the unselected stem
`double_simplex_sprocket_009154_s20260505`. The pre-pin controls above
found no new slow row. All four candidates and oracle reports were
`ok`, with zero timeouts. The selected oracle rows were identical to the
0.13.0 control on both architectures.
[0.13.0 timing export verification](arris-0.13.0.md#timing-export-verification)

| Stem | x86-64 elapsed / margin (s) | aarch64 elapsed / margin (s) | Fidelity |
|---|---:|---:|---|
| `double_simplex_sprocket_006913_s20260505` | 3.04 / 236.96 | 2.33 / 237.67 | `occt_wrong` |
| `double_simplex_sprocket_011623_s20260505` | 32.75 / 207.25 | 34.01 / 205.99 | `occt_wrong` |
| `double_simplex_sprocket_013358_s20260505` | 32.94 / 207.06 | 33.80 / 206.20 | `occt_wrong` |
| `lobed_knob_006797_s20260505` | 2.52 / 237.48 | 2.19 / 237.81 | `agree` |

The four fidelity rows match across architectures. Every measured delta
matches the 0.13.0 timing control. The change from `unclassified` to
`occt_wrong` for `double_simplex_sprocket_006913_s20260505` reflects the
independently adjudicated verdict already present in the full 0.13.0
replay. The other three rows differ from the timing control only in
`versions.arris`. All four agree with the corresponding rows of the
committed full replay after updating `versions.arris`.
[0.13.0 full BenchCAD replay](arris-0.13.0.md#benchcad) ·
[BenchCAD verdicts](../../tests/fixtures/c2/benchcad/verdicts.json)

### C1 lobed knob score

`rescore_timing_probe.py` built `lobed_knob_006797_s20260505` and read its
frozen C1 STEP. Its program, candidate, target and STEP digests match the
0.13.0 control. Each architecture made three rounds at one worker and
three rounds at four workers. All 15 scores per architecture returned
`ok`, exact IoU 1.0 and reward 0.9394295282786637. The 0.14.0 score digest
matches the committed C1 score with only `versions.arris` updated.

| Architecture | One worker elapsed (s) | Minimum margin (s) | Four workers elapsed (s) | Minimum margin (s) |
|---|---:|---:|---:|---:|
| x86-64 | 11.28–11.72 | 48.28 | 18.27–19.93 | 40.07 |
| aarch64 | 14.70–14.79 | 45.21 | 14.80–14.91 | 45.09 |

### Vision2Code matched Terra score

The selected replay and `tools/benchcad/timing.py` used the same
`lobed_knob_006797_s20260505` official record from the frozen matched Terra
bundle. The program and target were `ok` with the 512 MiB worker memory
limit. The timing call and selected replay agree on the program, candidate,
target and STEP digests and the full score. The serial score and all four
concurrent scores returned `ok` with the same score digest across both
architectures. The replay rows and comparison match their 0.13.0 controls
after updating `versions.arris` and recomputing the derived digests.

| Architecture | Program elapsed / margin (s) | Target elapsed / margin (s) | Serial score elapsed / margin (s) | Four concurrent scores elapsed (s) | Minimum margin (s) |
|---|---:|---:|---:|---:|---:|
| x86-64 | 0.84 / 4.16 | 0.13 / 4.87 | 12.11 / 47.89 | 17.43–17.59 | 42.41 |
| aarch64 | 0.84 / 4.16 | 0.08 / 4.92 | 12.46 / 47.54 | 12.59–12.65 | 47.35 |

### Digests

Each column gives the common digest from both architectures for that pin.
[0.13.0 control run](https://github.com/arris-labs/arris-gym/actions/runs/47082503916)

| Evidence | arris 0.13.0 | arris 0.14.0 |
|---|---|---|
| C2 fidelity slice | `b7ea0e99ee26bddad627b44c098fee918a2e0484c381260b6bdffaa7f5c4962d` | `09136d92877e5e456e990d1e731e7c7a5fb48d1a0fbe260720b4a6b410bce47e` |
| C1 score | `3ef64ae5a583dbc2144b777739fb8928ef7e4e644f918e3cf6a461cd3c1d481b` | `d1620bb2b8bcb4725cf1f513f6d38ebb3da8d37d993e10ae68176bec4842f13d` |
| Terra score | `d90150257b44c5de42824d681b394be5d202a94db96d62ed4674c631b91b5423` | `ad226ff1ac587b3126037319568cf5a80da76d7dd1a383ae63776cab3323b721` |
| Terra Gym table | `c98b564786b743a49e4d868ec89bc222ef9099d661362ace8b13f82f43f71115` | `bf829936f3d54aa79e250792f241572c89a9879596f04751bffcc29c8094c47f` |
| Terra comparison | `fc9e4a3c95368f18e171133fc9b5ebe97f831867708b57f7feebcf8170eb8811` | `6d561cd220486e7987230e5f33bfe688119707d42076c399a4816f93d9c2b49c` |
