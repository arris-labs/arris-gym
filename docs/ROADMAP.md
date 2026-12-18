# Roadmap

Every milestone ends with a run that prints numbers, and each retires the
riskiest remaining unknown first. A milestone's "out" list is as binding as
its "in" list. One section per cycle; a finished cycle compresses to its
status line (`/close-cycle`), and the next is appended below.

Spine: **C1** M0 → M5 (the vertical slice), then **C2** (the fidelity gate),
**C3** (re-scored benchmarks), then the later cycles one at a time. Ordering
against arris and laman is `../order-of-work.md`.

---

## Fixtures

The unit of acceptance: a directory `tests/fixtures/<area>/<slug>/` with

- `program.py`: the program, its dialect named in `expected.json`;
- `expected.json`: status and, where applicable, refusal kind and expected
  measures. Expected geometry comes from a closed form or from the part's
  construction.

Measures compare within a named default tolerance unless the fixture's README
cites the ADR that decided another (`tools/check-fixtures.sh`). A message
that the same program's run makes differ by machine (only `crash-abort`'s
signal) is declared per `platform.machine()` as `message_by_machine`, with a
README saying why; a machine with no entry fails to load. A failure
shrunk from a run goes under `regression/` with the desired assertion, strict
`xfail` (`.agents/rules/gym.md`). Corpus programs are not fixtures: a corpus
is pinned by revision and fetched by a command outside the gate; a committed
excerpt keeps its licence's attribution.

---

## C1 — the vertical slice

**Goal.** One path through every module before any is broad.

**The slice.** `BenchCAD/BenchCAD`, config `code_gen` (17,900 programs, 106
families, CC-BY-4.0), at revision
`5919f578ab09ec283603a082fab07c7639ab56eb`. M1's census ranks the families
by how few distinct API forms they need; the first **3** families with at
least 100 programs each, and the first **100** programs of each by `stem`,
make **300** programs, listed in `tests/fixtures/c1/slice.txt`. The census
ranked `phone_stand`, `venturi_tube` and `lobed_knob` first.

**Status: done 2026-11-10.** Retired: can a hostile program cost one status
and nothing else, do `cq`'s stack semantics fit over `arris.build`, and does
the whole path reproduce on another machine? The re-scored table's digest is
equal on x86-64 and aarch64; ADR-0001 to ADR-0011.

### M0 — the sandbox and the harness
Retires: can a hostile program cost one status and nothing else?
- **In:** zygote and program worker (ADR-0001), `ExecResult`, `Status`, the
  `arris` dialect, timeout, memory limit, no network, the filesystem decision,
  result cache, text and PNG dumps, the determinism digest.
- **Out:** `cq`, scoring, corpora.
- **Accept:** a hostile corpus of one program per status, plus a fork bomb, a
  1 GiB allocation under a 512 MiB limit, a connect to a public address and a
  read of a file outside the worker's reach, each returns its expected status;
  an infinite loop under `timeout=1.0` returns within 2 s; 1000 programs, 10%
  of them hostile, give 1000 rows in submission order; a second run makes 0
  executions and identical rows; `run` raises on no text `hypothesis` draws.

### M1 — the census
Retires: what does the corpus actually call?
- **In:** `census`: every API call, selector string and argument form over
  `code_gen`, by family; `arris-gym census`; `slice.txt`.
- **Out:** CAD-Recode (C2), any execution of corpus programs.
- **Accept:** 17,900 programs parsed, each counted or listed as unparsable;
  the same counts on a re-run; `slice.txt` committed with its 300 stems.

### M2 — the oracle and fidelity classes
Retires: can a disagreement be classified, before there is much to classify?
- **In:** `tools/oracle/` on `cadquery==2.3.0`, `cadquery-ocp==7.9.3.0`;
  `fidelity`: the comparer, the five classes, the arris rows' export.
- **Out:** a fidelity target (C2).
- **Accept:** the 300 programs run on the oracle, each with a report; a
  fixture of each disagreement class, planted by construction, comes back in
  that class; the comparison tolerance is measured and decided by ADR.

### M3 — the `cq` subset, first slice
Retires: do CadQuery's stack semantics fit over `arris.build`?
- **In:** `Workplane` and its stack, the sketch calls, `extrude`, booleans,
  `UnsupportedApi`: the 13 API forms the slice's census found (it writes no
  selector, `hole`, `chamfer` or export; those wait for C2's census).
- **Out:** anything the slice does not call.
- **Accept:** the 300 programs run in the sandbox with a status each, every
  disagreement with the oracle classified: **0 unclassified**. Agreement is
  reported, not targeted: the target is set by ADR from this number.

### M4 — reward and metrics
Retires: is the reward right, and bit-stable, on cases with known answers?
- **In:** the IoU and estimator ADRs, the reward weights and τ ADR, and the
  field's metrics from BenchCAD's own scorer.
  [Reward design](ARCHITECTURE.md#the-reward)
- **Out:** tuning the weights on model outputs.
- **Accept**, by closed form:
  - a failure status gives exactly −1.0, −0.5 or −0.3;
  - a body against itself: IoU, surface, measures and topology 1, reward 1.0;
  - boxes `[0,2]×[0,1]²` and `[1,3]×[0,1]²`: IoU 1/3;
  - disjoint bodies: IoU 0, reward at most 0.1 + 0.9·0.4;
  - a cube and a cube scaled by 2 about its corner: IoU 1/8;
  - a plate with a round hole against one with a faceted hole: `topology`
    below 1, and below that of the same plate against itself;
  - voxel IoU and Chamfer ×10³ within the benchmark's own scorer's output on
    10 pairs run through it.

### M5 — the re-scored table
Retires: does the whole path reproduce on another machine?
- **In:** `rescore`'s first adapter, `arris-gym rescore`, one table: the 300
  programs scored against themselves through `cq` and the oracle's STEP.
- **Out:** model outputs and baselines (C3).
- **Accept:** the table's digest equal on two machines of different CPU
  vendor or architecture, from a clean `uv sync --locked`; timeouts counted in
  the table, 0 of them or their rows named.

**Out of C1:** model outputs, baselines, CAD-Recode, a fidelity target,
training.

---

## C2 — the fidelity gate

**Goal.** Grow the `cq` subset in census order and measure its fidelity on
BenchCAD `code_gen` and the CAD-Recode validation split.

**Status: done 2026-11-28.** Reach and classification meet the fidelity
gate, and both tables reproduce on x86-64 and aarch64 against committed
oracle reports (ADR-0012 to ADR-0030).

**In.** Pinned corpora and censuses, reach targets at 85% and 100%, the
admitted `cq` forms including selectors, holes, blends, sketches and
shell, and both classified fidelity tables and arris reports. The consumer
report is filed as `../arris/docs/ideas/arris-gym-c2-fidelity-report.md`.

**Out.** C2 deferred bare `cq.Workplane()`, kept in the [backlog](BACKLOG.md),
and `box(..., centered=False)`. The box keyword is admitted in C3 under
[ADR-0038](adr/0038-cq-box-centering-uses-the-local-workplane-axes.md).
CadQuery assemblies, sketch constraints,
plugins, `.wrapped`, raw OCP calls, model baselines and training.

**Accept.** On arris 0.12.0, BenchCAD reaches 15,656/17,900 with 12,791
agreements, and CAD-Recode reaches 968/968 with 893 agreements. Both have
zero unclassified rows, timeouts and in-subset `cq_bug` rows.
BenchCAD has two `by_design` corner-patch rows under ADR-0025.
The fixture READMEs record the tables and replay commands.
[BenchCAD](../tests/fixtures/c2/benchcad/README.md#the-table) and
[CAD-Recode](../tests/fixtures/c2/cadrecode/README.md#the-table)

## C3 — re-scored benchmarks

**Goal.** Compare arris-gym scores for model outputs with published
benchmark results, counting every failure.

**Status: open since 2026-11-28.** On arris 0.14.0, x86-64 and aarch64
reproduce all 300 BenchCAD self-comparisons with status `ok` and exact
IoU 1 using four workers and a 60 s score deadline (ADR-0031). Across
720 frozen Vision2Code arm records, the graders produce 300 paired
scores and 278 useful pairs. Gym has zero timeouts. [Pin replay](reports/arris-0.14.0.md)

The [offline gate](reports/split-gate.md#final-verification) runs fixed
pytest groups under ADR-0056. Both native CI architectures reproduced
the serial test outcomes in both orders and matched the C1 rescore digest.

**Original comparisons.** In the 300-record Vision2Code pilot, BenchCAD
scores two programs and Gym scores zero on both architectures. The
original run has no paired geometry scores.
The initial matched Vision2Code comparison covers 180 rows
(six configurations, 30 shared tasks). The four API arms yield 39 paired
scores, with positive normalized voxel IoU from both graders on 31. Terra
has 13 of those pairs across all three families.
[Vision2Code pilot report](reports/benchcad-vision2code-baseline.md) ·
[Matched comparison report](reports/benchcad-vision2code-model-comparison.md)

The expansion reproduces 180 further rows on both architectures from 90
held-out tasks shared by Terra and Astra. Terra has 49 paired scores and
44 useful pairs, and Astra has 38 and 37. The paired mean absolute voxel
IoU gap is 0.071668 for Terra and 0.031391 for Astra.
[Expansion report](reports/benchcad-vision2code-expansion.md)

The [Vision2Code retry replay](reports/benchcad-vision2code-retries.md)
matches byte for byte on x86-64 and aarch64 across 300 originals and 17
retries. Nine of eleven eligible failures reach a successful Gym
execution. Across all 300 tasks, mean Gym reward rises from 0.1861 to
0.2106 and mean upstream voxel IoU from 0.4683 to 0.4712. The Astra retry
changes both model and effort, from 6.2 low to 6.3 medium.

The Qwen prompt probe reproduces 60 rows on both architectures. The compact
prompt parses on 26 of 30 tasks, up from 2 of 30 with the default, and
reaches the token ceiling on 9 of 30, down from 26 of 30. Both graders
score zero programs in both arms. The compact arm gains zero upstream
voxel IoU, so the 270-task confirmation is skipped (ADR-0036).
[Qwen prompt report](reports/benchcad-vision2code-qwen-prompt.md)

With `Workplane.translate` (ADR-0037), replays of all 720 frozen
Vision2Code arm records match on x86-64 and aarch64. Paired scores rise
from 126 to 196 and useful pairs from 112 to 180. C2 reach and fidelity
reproduce against the committed oracle reports.
[Translation report](reports/benchcad-vision2code-translate.md)

With `Workplane.box(centered=…)` (ADR-0038), the same 720 frozen arm records
reproduce on x86-64 and aarch64 with 221 paired scores, 205 useful pairs
and zero Gym timeouts. Of the 32 former tuple blockers, 25 reach useful
paired scores, five reach another unsupported call and two reach the same
planar fuse refusal. C2 reach and fidelity reproduce against the committed
oracle reports.
[Box-centering report](reports/benchcad-vision2code-box-centered.md)

With `cq.Solid.makeCylinder` (ADR-0039), the 720 Vision2Code arm records
reproduce on x86-64 and aarch64 with 242 paired scores, 225 useful pairs
and zero Gym timeouts. All 21 former cylinder-tool blockers reach paired
scoring, and the other seven records reach another unsupported call.
C2 reach and fidelity reproduce against the committed oracle reports.
`Workplane.clean` and `Workplane.val` each block 11 upstream-scored records.
[Cylinder replay report](reports/benchcad-vision2code-cq-solid.md)

With `Workplane.clean` (ADR-0040), the 720 Vision2Code arm records
reproduce on both CI architectures with 248 paired scores, 230 useful
pairs and zero Gym timeouts. Six of the 11 former cleanup blockers reach
paired scoring and five reach `Workplane.val`. The C1 rescore and C2
fidelity tables reproduce on both architectures.
[Cleanup replay report](reports/benchcad-vision2code-workplane-clean.md)

With `Workplane.val` and `Solid.BoundingBox` (ADR-0041), the same 720
Vision2Code arm records reproduce on both CI architectures with 250
paired scores, 232 useful pairs and zero Gym timeouts. Two former
`val` blockers reach paired scoring, ten reach `Solid.scale` and four
reach `Solid.translate`. The C1 rescore and C2 fidelity tables also
reproduce on both architectures.
[Val replay report](reports/benchcad-vision2code-workplane-val.md)

On arris 0.13.0, C1 reproduces 300 fidelity agreements and 300 `ok`
scores. C2 keeps its reach with 12,824 BenchCAD and 916 CAD-Recode
agreements. The 720 Vision2Code arm records retain 250 paired scores and
232 useful pairs. Both CI architectures reproduce the new digests with
zero timeouts.
[Pin report](reports/arris-0.13.0.md)

With `Solid.scale`, `Solid.translate` and `Workplane(obj=solid)` (ADR-0042),
all 14 affected records reach useful paired scoring. The 720 Vision2Code
arm records reproduce with 264 paired scores, 246 useful pairs and zero
Gym timeouts on both CI architectures. C1 and C2 also reproduce.
[Scale replay report](reports/benchcad-vision2code-solid-scale.md)

With `Workplane.rotate(start, end, angle)` (ADR-0043), all ten affected
records reach useful paired scoring. The 720 arm records reproduce with
274 paired scores, 256 useful pairs and zero Gym timeouts on both CI
architectures. C1 and C2 reproduce, including all 156 `twisted_drill` rows.
[Rotation replay report](reports/benchcad-vision2code-workplane-rotate.md)

With `Workplane.translate(list)` (ADR-0037), two Matched Bonsai programs
reach useful paired scoring. The 720 arm records reproduce across both
CI architectures with 276 paired scores, 258 useful pairs and zero Gym
timeouts. C1 and C2 also reproduce.
[List translation replay report](reports/benchcad-vision2code-workplane-translate-list.md)

Translation of pending rectangle wires (ADR-0037) brings seven more
Matched Bonsai programs to useful paired scoring. The 720 arm records
reproduce across both CI architectures with 283 paired scores, 265 useful
pairs and zero Gym timeouts. C1 and C2 also reproduce.
[Pending rectangle replay report](reports/benchcad-vision2code-workplane-translate-pending-rectangles.md)

Explicit `cq.Plane` construction (ADR-0044) brings six phone-stand
predictions to useful paired scoring. The 720 arm records reproduce
on both CI architectures with 289 paired scores, 271 useful pairs and
zero Gym timeouts. C1 and C2 reproduce.
[Explicit plane replay report](reports/benchcad-vision2code-cq-plane.md)

Placed cones and measured standalone Boolean forms (ADR-0045) bring three
venturis to useful paired scoring. The 720 arm records reproduce on
both CI architectures with 292 paired scores, 274 useful pairs and zero
Gym timeouts. C1 and C2 reproduce.
[Solid cone and Boolean replay](reports/benchcad-vision2code-solid-fuse.md)

One-tool `Solid.cut` and standalone `Solid.clean()` bring two frozen
Matched Luna knobs to paired scoring. Both upstream voxel IoUs are zero.
The 720 records reproduce on both CI architectures with 294 paired scores,
274 useful pairs and zero Gym timeouts. C1 and C2 reproduce.
[Standalone cut and cleanup replay](reports/benchcad-vision2code-solid-cut.md)

Positional vectors in `Workplane.translate` (ADR-0037) bring one frozen
Matched Bonsai phone stand to useful paired scoring. The 720 records
reproduce on both CI architectures with 295 paired scores, 275 useful
pairs and zero Gym timeouts. C1 and C2 reproduce.
[Positional Vector replay](reports/benchcad-vision2code-workplane-translate-vector.md)

Standalone polygon wires, signed extrusion and placed boxes (ADR-0047)
bring a frozen Matched Astra phone stand to useful paired scoring. The
Matched Luna phone stand advances to `Solid.rotate`. The 720 arm
records reproduce on both CI architectures with 296 paired scores, 276
useful pairs and zero Gym timeouts. C1 and C2 reproduce.
[Standalone wire and placed box replay](reports/benchcad-vision2code-cq-wire.md)

Standalone `Solid.rotate` (ADR-0043) brings the Matched Luna phone stand
to paired scoring with zero normalized voxel IoU from both graders.
The 720 arm records reproduce on both CI architectures with 297 paired
scores, 276 useful pairs and zero Gym timeouts. C1 and C2 reproduce.
[Standalone rotation replay](reports/benchcad-vision2code-solid-rotate.md)

On x86-64 and aarch64, arris 0.14.0 has 13,106 BenchCAD and 918 CAD-Recode
agreements. Three formerly refused fuses now yield paired scores,
two of them useful. The reduced Matched Luna
venturi still exceeds the agreement thresholds with explicit loft section
parameters, so `Solid.makeLoft` remains deferred.
[Pin replay](reports/arris-0.14.0.md) ·
[Luna loft evidence](ideas/solid-makeloft-luna-venturi.md) ·
[Backlog](BACKLOG.md)

The [compound STEP replay](reports/benchcad-compound-step-targets.md)
reproduces all 827 rows on x86-64 and aarch64 with zero timeouts.
Gym admits 86 checked targets, of which 83 pass upstream preflight.
The 51 torsion spring worker crashes remain in the denominator.

**CAD-Recode validation milestone 1 complete.** The
[reference replay](reports/cadrecode-validation-references.md) reproduces
968 usable inputs and 740 checked targets on x86-64 and aarch64 with zero
timeouts. Of the 22 disputed stems, 19 pass the independent checks and
three fail target admission before the checks can run.

**CAD-Recode validation milestone 2 complete.** The
[model rescoring replay](reports/cadrecode-validation-model-rescoring.md)
compares both graders on 968 frozen one-attempt records. It reproduces
all rows and the summary byte for byte on x86-64 and aarch64 with zero
timeouts. Mesh IoU succeeds on 139 stems and Gym IoU succeeds on 25,
all shared with the mesh grader.

The [Cadrille validation replay](reports/cadrille-validation-rescoring.md)
reproduces all 1,936 frozen records on x86-64 and aarch64 with zero
timeouts. Mesh and Gym IoU both succeed on 486 SFT stems and 673 RL stems.
Across the 968 paired inputs, RL retains 451 joint successes, gains 222
and loses 35.

**In.** Re-score BenchCAD first, then CAD-Recode validation. Include
Text2CAD-Bench if its data is released and the licence permits use. Run one-shot
frontier baselines and up to three retries with error feedback, plus open
specialists where their licences allow. Report the benchmark's metrics
beside arris-gym's results.

**Out.** Training and an arris-gym-authored benchmark. Spending on model APIs
and contacting the BenchCAD authors are the human's decisions.

**Accept.** Every task has a result row, including failed programs and
targets. The report tables regenerate bit-identically on two machines, and
every benchmark number cited from the literature is verified against its
paper.

## Later cycles, roughly in order

- **Own benchmark, narrow:** editability through provenance, exact B-Rep reconstruction.
- **Training on one RTX 5090:** CadQuery-on-arris track, then `arris.build`; base model by ADR.
- **Design intent with laman:** constrained sketch → laman → `arris.build` profile; diagnostics as reward terms.
