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

## Fidelity replay

Each replay used four workers on x86-64 and the locked 0.14.0 wheel.
The oracle reports and their tolerances are the committed inputs.

### C1 slice

All 300 rows still agree, with zero timeouts. A full comparison by stem
finds 54 changed bounds deltas, all from the venturi family. The largest
movement is 6.20e−7 on `venturi_tube_008037_s20260505`. The bound error
drops from 8.20e−7 to 2.00e−7. Every other payload field matches the
0.13.0 controls. The 0.14.0 release includes tighter bounds for smooth
lofts with straight generators or rotated caps.
[arris 0.14.0 notes](https://github.com/arris-labs/arris/blob/v0.14.0/CHANGELOG.md)

| C1 fidelity evidence | arris 0.13.0 | arris 0.14.0 |
|---|---|---|
| Table digest | `1d4c45df5c6fe1d78ed31d589a53cbfb79140f00bca0e963310715de4cd27295` | `c72a4fb7c7ef7132c49d0d4dfaaf24ac687012b7d5671ff01eb375d09c1d5dcd` |
| Pinned oracle digest | `e8879b59d640b3948f0e69abbd4b228414587466cc2dac2c2e2425edfc5065bc` | `e8879b59d640b3948f0e69abbd4b228414587466cc2dac2c2e2425edfc5065bc` |

The reduced tilted drafts, rotated circular caps and straight-ruled
lofts pass their existing extent assertions. The two shell controls
build their checked cavity measures, including the case with a sealed
cavity below the selected opening. The tangent end disc fuses and the
drafted knob's intersecting flutes match the section integral.
The kernel reports the blend trim-fit failure as part of its existing
`OpDegenerateError` message, which the sandbox and fidelity reports
retain verbatim.
[Arris 0.14.0 notes](https://github.com/arris-labs/arris/blob/v0.14.0/CHANGELOG.md)

### BenchCAD

The local run uses the 240 s execution deadline and four workers per
invocation. The run first encountered a stale verdict on a newly
agreeing row. Two earlier checkpoints were replayed after the verdict
checks, and the recovered run reached 9,000 rows before a process
termination. Separate invocations completed disjoint ranges at the
original checkpoint boundaries. The two ranges with new pull-handle
verdicts were replayed with the final verdict inputs. The normal corpus
command assembled the table after verifying the checkpoint inputs.

| BenchCAD fidelity evidence | arris 0.13.0 | arris 0.14.0 |
|---|---:|---:|
| Reach | 15,656 / 17,900 | 15,656 / 17,900 |
| Agree | 12,824 | 13,106 |
| Disagree | 5,076 | 4,794 |
| `arris_bug` | 352 | 54 |
| `arris_refusal` | 881 | 592 |
| `occt_wrong` | 1,598 | 1,903 |
| `cq_bug` | 2,243 | 2,243 |
| `by_design` | 2 | 2 |
| Unclassified, timeouts, in-subset `cq_bug` | 0 each | 0 each |
| Table digest | `c305ae84738b819ca4c69c17d9cc18de50fdd8216253fede8027c83f40928782` | `7369b1772d253a6c15d9545fd0596eead0050c9418e541f0aca5c42d28274263` |
| Pinned oracle digest | `db298f073af368bc5a73f6856134cd0c8bcafa4bb3a9f6a7911de668fd49136b` | `db298f073af368bc5a73f6856134cd0c8bcafa4bb3a9f6a7911de668fd49136b` |

Of the 17,900 rows, 15,453 change only the kernel version and 2,447
change other fields. All 282 outcome moves are disagreements that now
agree. Among the rows that still disagree, 269 move from `arris_bug`
to `occt_wrong`, 36 move from `arris_refusal` to `occt_wrong`, and one
internal wing-nut refusal moves from `arris_bug` to `arris_refusal`.

The refusal field changes on 353 rows. Of these, 290 now build with
status `ok`. Another 50 retain the same refusal kind and entities with
an expanded blend message. Twelve wing nuts now name two edges in
place of two edges and a vertex. The former internal error on
`wing_nut_016440_s20260505` now carries a typed refusal with two edges.

Among rows with numeric deltas on both pins, the deltas change for
1,548 volumes, 1,428 areas, 1,782 centroids and 689 bounding boxes.
The oracle reports, program hashes and licences match exactly.

The local companion runs covering rows 9,000–10,499, 10,500–14,499 and
14,500–17,899 took 729.56 s, 2,037.85 s and 1,665.84 s. The overlapping
pull-handle refresh took 555.44 s and final assembly took 22.38 s. The
longest measured candidate execution among the accepted checkpoints
was 34.62 s on `double_simplex_sprocket_009154_s20260505`, leaving
205.38 s before the deadline.
[BenchCAD fixtures](../../tests/fixtures/c2/benchcad/)

Tighter extents resolve the bounds evidence for 126 clevis pins, 74 shaft
collars, 56 pistons, one cam and one spacer ring. The original Open
CASCADE measures still miss the independent reference, so these rows
move to `occt_wrong`. The construction checks subtract the transverse
bore's chord strips from the revolved stock, integrate first moments
and exposed rim and wall sections, then add the exposed bore wall.
The cam and slotted ring use their existing section integrals. The
checks hold both replay sides to ADR-0005 with the original oracle
reports.
[Upstream bounds replay](https://github.com/arris-labs/arris/blob/v0.14.0/tests/fixtures/query/tight-bounds-cross-hole/README.md) ·
[Closed-form tool](../../tools/cq_closed_forms.py)

The two filleted end-drilled collars `013346` and `017799` retain
`arris_bug` with outward gaps of 3.73e−4 and 1.01e−3. Both agree with
the independent section measures when checked with tight bounds.
Twenty-two propellers now agree directly, eight have construction
verdicts and eleven retain a loose-box verdict. For the XZ props,
the hub loft runs toward the selected +Y cap while the blade
prisms keep the original drawing frame. Four gussets and two knobs
now agree directly, and three knobs match their intersecting-flute
integrals while the pinned oracle still differs.
[Filleted collar](../../tests/fixtures/regression/cq-cross-hole-through-filleted-rims/) ·
[Propeller reduction](../../tests/fixtures/regression/cq-two-pitched-blades-bounds/) ·
[Loft family verdicts](../../tests/fixtures/c2/benchcad/loft-replay/)

The wing-nut fillet repairs bring 105 previously refused programs to
agreement. Another nine builds match the published independent planar
contour and cone-branch section integrals. The pinned oracle's volume
differs in each case. Twelve invalid-oracle controls now give a trim-fit
refusal naming two edges. The separate `wing_nut_016440_s20260505` also
gives that typed refusal, replacing its previous internal error.
[Wing cohort](https://github.com/arris-labs/arris/blob/v0.14.0/tests/fixtures/blend/benchcad-wing-fillet-corner/README.md#oracle-record-and-cohort) ·
[Invalid wing reduction](../../tests/fixtures/regression/cq-wing-fillet-trim-misses-corner/)

The tangent cylinder fusion restores all 176 pull handles. Of these,
149 agree directly and 27 have pinned oracle measures outside the
independent construction limits. Each of those 27 candidates matches
the source integrals for the two cylinder overlaps and any drilled
feet. The 27 source hashes and
the verdicts were checked through the released wheel and the unchanged
oracle reports. The checked body for `pull_handle_005424_s20260505`
has seven faces, one shell, one solid and genus zero.
[Upstream pull-handle integrals](https://github.com/arris-labs/arris/blob/v0.14.0/tests/fixtures/boolean/fuse-pull-handle-cylinder-tangency/README.md#independent-measures) ·
[Tangent end-disc reduction](../../tests/fixtures/regression/cq-tangent-end-disc/)

### CAD-Recode

Reach is 968/968. Agreements rise from 916 to 918. The 50 disagreements
are 28 `arris_refusal` and 22 `occt_wrong`, with zero timeouts,
unclassified rows and in-subset `cq_bug` rows. All 22 independent
verdicts still validate against both kernels. The compressed and
uncompressed oracle files match the committed inputs.

Stems `366` and `394` move from tangent contact refusals to `agree`.
The reduced sketches and their oracle measures identify two fixes
for cuts along axial joins. Full and reduced measures agree with the
pinned oracle. One other refusal, `71`, keeps `OpDegenerateError`
and now names edge `+e49` in a self-contact or nonmanifold-shell report.
Another 25 rows have volume, area and centroid delta changes, with
unchanged classes. The 0.14.0 release includes mass and surface
integration through small trim gaps.
[366 reduction](../../tests/fixtures/regression/cq-sketch-contact-366/) ·
[394 reduction](../../tests/fixtures/regression/cq-sketch-contact-394/) ·
[arris 0.14.0 notes](https://github.com/arris-labs/arris/blob/v0.14.0/CHANGELOG.md)

The full `394` body passes checking and has the oracle's 4 solids,
19 faces and measures. At the default picture chord, arris tessellation
reports a crossing on face `f13`. The cut alone draws. A detached unit
box increases the diagonal and reproduces the failure at the resulting
chord. The picture check is a strict xfail. Fidelity uses the B-Rep
measures.
[Picture regression](../../tests/fixtures/regression/cq-sketch-contact-394/)

| CAD-Recode evidence | arris 0.13.0 | arris 0.14.0 |
|---|---|---|
| Table digest | `deb1789fa4e1bfddbc108c3bb58bfb247ee3673221caa9f4637a62e8aa66153d` | `dfa2e37f2eb63916237e5ffa86bc7f62286532b5d9d58a85e451a09abde9716f` |
| Pinned oracle digest | `8d28ce1199f0b98f0878bdd63789fcfed2ee2e2648178b9a7289b17f2c1f195f` | `8d28ce1199f0b98f0878bdd63789fcfed2ee2e2648178b9a7289b17f2c1f195f` |

## C1 rescore

All 300 self-comparisons score `ok` with exact IoU 1 and zero timeouts.
`tools/rescore_diff.py` against the 0.13.0 control reports its first
difference at surface on 54 rows and at versions on the remaining 246.
The 54 are the same venturi stems as in the fidelity comparison. Surface
sampling uses the reported body bounds to set the tessellation chord.
The largest surface and reward changes are 2.20e−11 and 2.97e−12,
respectively, both on `venturi_tube_004840_s20260505`. Both body digests,
the frozen inputs and the other score terms match on every row.
Mean reward over all 300 programs is 0.9645609971924419.

| C1 rescore evidence | arris 0.13.0 | arris 0.14.0 |
|---|---|---|
| Table digest | `51725f9290e773ea691a977f590ee48dae4fe0dbf6dec046ce1489bca02f177e` | `ff59d6cc2ec6d4b5e240642948376dff2c05b0047d8b432bcab62bd4259cb154` |

## Vision2Code replay

The eleven-arm replay uses the standalone rotation artifacts from the
0.13.0 control. A comparison by arm and official ID checks the frozen
tasks, predictions, source and licence fields, upstream outcomes and
STEP target hashes. All 720 records are present, including all 310
upstream-scored records. There are zero Gym timeouts.
[0.13.0 rotation control](benchcad-vision2code-solid-rotate.md) ·
[Committed row deltas](../../tests/fixtures/benchcad-vision2code/arris-0.14.0/replay.json)

Three former program refusals become paired scores. The box and upright
fuse repair gives a new useful pair on each of matched Sol and expansion
Astra. The cylinder-bridge fuse repair scores matched Luna's lobed knob.
Its Gym voxel IoU is 0.5395624313561663 and its frozen upstream voxel IoU
is zero. Useful pairs rise from 276 to 278 and paired scores rise from 297
to 300. The remaining upstream-scored blockers are seven arris refusals
and three unsupported calls, including the Luna `Solid.makeLoft` call.
[Box and upright fixture](../../tests/fixtures/regression/cq-box-upright-planar-fuse/) ·
[Cylinder bridge fixture](../../tests/fixtures/regression/cq-fuse-cylinder-bridge/) ·
[Luna prefix](#three-section-luna-prefix)

Another 55 rows change numerical scores with the same bodies and status.
All are venturi tubes. Tighter extents and trim integration change
surface and measures terms. Four Terra records also change exact IoU
by at most 5.63e−14. Field metrics and topology match on all 55.
The other 662 rows differ only in the kernel version fields.

| Arm | Records | Version only | Other changes | Paired scores | Useful pairs |
|---|---:|---:|---:|---:|---:|
| `expansion/gpt-6.1-terra` | 90 | 68 | 22 | 86 → 86 | 80 → 80 |
| `expansion/gpt-6.2-astra` | 90 | 68 | 22 | 88 → 89 | 87 → 88 |
| `matched/bonsai` | 30 | 30 | 0 | 10 → 10 | 10 → 10 |
| `matched/gpt-6-luna` | 30 | 27 | 3 | 22 → 23 | 11 → 11 |
| `matched/gpt-6.1-terra` | 30 | 26 | 4 | 30 → 30 | 29 → 29 |
| `matched/gpt-6.2-astra` | 30 | 27 | 3 | 30 → 30 | 29 → 29 |
| `matched/gpt-6.2-sol` | 30 | 26 | 4 | 29 → 30 | 28 → 29 |
| `matched/qwen` | 30 | 30 | 0 | 0 → 0 | 0 → 0 |
| `pilot` | 300 | 300 | 0 | 2 → 2 | 2 → 2 |
| `qwen-compact` | 30 | 30 | 0 | 0 → 0 | 0 → 0 |
| `qwen-default` | 30 | 30 | 0 | 0 → 0 | 0 → 0 |

| Arm | 0.14.0 Gym digest | 0.14.0 comparison digest |
|---|---|---|
| `expansion/gpt-6.1-terra` | `d4b2dcdb0ef96067115b3ef99a23bb7d969e8bf49e82ff5c4f40b4ee20767450` | `b055ad6b74c636bf372778b0c2ffbd1de18c2b51cc8b004c8c1e7850beb08f22` |
| `expansion/gpt-6.2-astra` | `5ecd4a464335213989d849f1756e773ea5ab2f559b888276b2ddac774990fc27` | `44228de2b53f73965151b99c34e60346275eecee8efdbc417dd0c1c4cca0547d` |
| `matched/bonsai` | `555c24a2af713d1b311bc7b6424bab2e31fcd822ca1fd07f9240b615194701e9` | `92e9ed722fda56c11e5b929dc5e37efc3439cd007fd2c0fd347c05436fa6f0ef` |
| `matched/gpt-6-luna` | `abb19088b3a91327fc64c954cbad6fb3cb46279811b1ad2294dcd26a9de1ae19` | `499de1717a301ab74a824973368ca5e9d2e395318fe99baecdac6aed3f2972f8` |
| `matched/gpt-6.1-terra` | `88647e3f0177a23008efad2b9e112a86f19cd31a782fff5efaf16e4cfc0603e0` | `78f4f6b0b9b2ac06f6ff7d24a92fefca95a17de0348e4a54abe2555cda474594` |
| `matched/gpt-6.2-astra` | `17ea0f6dde29e938323846731da2f5ebd9cceec502d1efebf3108eff2dd2eab4` | `e854df095918e35522b0e90e4ea5d04fcec16e29f38b41018a32fe4790b10da5` |
| `matched/gpt-6.2-sol` | `a698daf3b77e532b5023269aeedf1bc644c24a749ceee6b54812ae03729c63b6` | `6770a3f3ed8331b41452d2924110e36e1e209cda075d4d9575839eac5b078bfe` |
| `matched/qwen` | `0b3f2ff7b2427afde018fd434d4001fb81418f045365b9607356b9f55154962b` | `57de432d4ea829c3cb0d83742db6be1b92af6f6bfa088ea7d200f63140ec51fe` |
| `pilot` | `dcafacd34d31dc10d307a8f692f1f7ed1a0ac798f04add45ef5508445b4440df` | `d5b1e8bdf90b9ca6e72aca7f45c956f89e769a6aab8114ac1023a5643bc5a639` |
| `qwen-compact` | `df37b82a6736a8c3bb3b196ed7560c85079e639b32492b7ebae38eef73f1fa8d` | `61294ae063f23e28c8597003c8d787ff526f78ee6fc5a7ec9084d955f4008f77` |
| `qwen-default` | `0b3f2ff7b2427afde018fd434d4001fb81418f045365b9607356b9f55154962b` | `57de432d4ea829c3cb0d83742db6be1b92af6f6bfa088ea7d200f63140ec51fe` |

## Cross-architecture verification

All ten jobs passed at [`b3d5724b45499b9d61db0397cb8677995da469ff`](https://github.com/arris-labs/arris-gym/commit/b3d5724b45499b9d61db0397cb8677995da469ff)
on `plan/bump-arris-0-14`. Its tree differs from the pin at `dd7df8d`
only by the Vision2Code replay workflow. Both runners used four replay
workers and the deadlines from the [probes](#deadline-probes).

- Both [C1 tables](#c1-rescore) matched the committed table under
  `tools/rescore_diff.py`. The rescore took 572.73 s on x86-64 and
  330.65 s on aarch64.
- `tools/check_fidelity_replay.py` verified both [BenchCAD](#benchcad)
  and [CAD-Recode](#cad-recode) tables, oracle rows and reports on each
  architecture. Neither corpus had a timeout, unclassified row or
  in-subset `cq_bug`.
- All eleven [Vision2Code digest pairs](#vision2code-replay) matched
  the local run on each architecture. The replay tests checked each
  downloaded arm against the frozen inputs and committed evidence.

Times below cover entire jobs. The SHA-256 values identify the downloaded
ZIP archives, which include runner-specific evidence. Each matched its
GitHub artifact digest. The gate produces no archive.

| Job | Architecture | Duration | Archive SHA-256 |
|---|---|---:|---|
| [BenchCAD](https://github.com/arris-labs/arris-gym/actions/runs/48895085359/job/150371388706) | x86-64 | 40m 14s | `089707317bce51186bbc36ee9dcb2049280edb6eadd8e4d49ddd76883650e570` |
| [BenchCAD](https://github.com/arris-labs/arris-gym/actions/runs/48895085359/job/150371388711) | aarch64 | 37m 24s | `6197521420b973f5f285f9e3279e03b93e6b60d1a5871867d7d0a29d79e1d97a` |
| [C1 rescore](https://github.com/arris-labs/arris-gym/actions/runs/48895086229/job/150371376422) | x86-64 | 9m 44s | `d8b5c0af50950f1b5bc73c34bf7bd75682b618c45d58b28351198be166c79d48` |
| [C1 rescore](https://github.com/arris-labs/arris-gym/actions/runs/48895086229/job/150371376100) | aarch64 | 5m 42s | `88d424776c3ee03ef41a585942855a5cb2c2a06063893ae12f1f6015dca153bd` |
| [CAD-Recode](https://github.com/arris-labs/arris-gym/actions/runs/48895085359/job/150371388447) | x86-64 | 2m 18s | `7be55cc4731c64b941281535930803e0beb93f4de480f77f6aec96f3e6186013` |
| [CAD-Recode](https://github.com/arris-labs/arris-gym/actions/runs/48895085359/job/150371388772) | aarch64 | 1m 24s | `cfda95c3e00d07e54cbffb6c1a10e863884b4e30fcebdbe528550c62ee451941` |
| [Gate](https://github.com/arris-labs/arris-gym/actions/runs/48895086229/job/150371376297) | x86-64 | 15m 04s | — |
| [Gate](https://github.com/arris-labs/arris-gym/actions/runs/48895086229/job/150371376298) | aarch64 | 15m 01s | — |
| [Vision2Code](https://github.com/arris-labs/arris-gym/actions/runs/48895086535/job/150371377126) | x86-64 | 5m 21s | `27a04ffb2552f40b0b3fcdbbc63225163eb4c66115424685c36061bce3afec71` |
| [Vision2Code](https://github.com/arris-labs/arris-gym/actions/runs/48895086535/job/150371376411) | aarch64 | 3m 59s | `b07bde3a96d8316fea2381883abc31ad1d788c6b944cae203f27a918baf7b574` |
