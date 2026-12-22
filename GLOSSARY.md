# arris-gym glossary

The words this project uses for its own concepts, one meaning each. A term
here is used as written in code, docs, plans and commits; the words under
_Avoid_ are the synonyms it replaces. Definitions say what a thing **is**;
how it works lives in the design doc named beside it. Standard CAD and RL
vocabulary (B-Rep, IoU, Chamfer distance, GRPO) means what the literature
means; arris's own terms mean what `../arris/GLOSSARY.md` says.

## Programs and outcomes

**Program**:
The text of one CAD script, in one dialect, as a model or a corpus wrote it.
Hostile input until proven otherwise (ARCHITECTURE.md §The sandbox).
_Avoid_: script, snippet, code sample

**Dialect**:
The API a program is written against: `arris` (`arris.build`) or `cq` (the
CadQuery subset).
_Avoid_: language, backend, frontend

**Status**:
The typed outcome of running a program, one of eight (ARCHITECTURE.md
§Outcomes). Every program has exactly one.
_Avoid_: result code

**Refusal**:
The kernel declining an operation with a typed `ArrisError`: status
`arris_refusal`, its **kind** the exception's class name. An answer, not a
crash.
_Avoid_: kernel error

**Crash**:
A worker that ended without delivering a valid frame.
Distinct from a refusal: something died.
_Avoid_: panic

**Measures**:
What the kernel measures of a body (volume, area, centroid, bounds, face,
shell and solid counts, genus and counts by face kind), read by the body
worker and carried on the result beside the body.

**Failure**:
Any status but `ok`. Failures are counted in every aggregate. An error is
something else: a Python exception.

**Target**:
The checked body a result is scored against. C1 reads the oracle's STEP of
the same program (ADR-0011). Vision2Code reads the frozen upstream export
(ADR-0032).
A **compound target** is one checked body representing every separate
material piece of a single part in the frozen STEP, each in its original
position. A sealed cavity adds an inner shell and no material piece
(ADR-0016). Every pair must be apart and the combined body must preserve
the component measures and counts through readback (ADR-0048).
_Avoid_: gold

**Reconstruction description**:
The surface kinds and parameters, face adjacency and measures of a checked
target shown to the model in C4. Exact parameters and measures preserve
each finite arris binary64 value through serialisation and readback.

**World trim image**:
The exact geometry of a trim in world coordinates under the kernel's
certified interpretation, including the direction and extent of each use.

**Boundary agreement**:
Two checked bodies have the same oriented boundary in world coordinates,
including every trimmed region, regardless of how faces are subdivided or
parameterised.

**Reconstruction grade**:
The comparison of a checked candidate and its private target. It records
a match, a proven difference or an undecided comparison. A match earns one
point (ADR-0061).

**Candidate**:
The body a program made, scored against its target; the other side of a
score worker's pair.

## The sandbox

**Sandbox**:
The whole of what runs a program in isolation: the zygote, and the wardens
and workers it forks (ADR-0002).
_Avoid_: jail

**Zygote**:
The clean interpreter that imports everything, builds nothing and forks a
warden per job, which forks its worker (ADR-0001, ADR-0002).
_Avoid_: master

**Job**:
One worker's run as the caller hands it to the zygote. It specifies the
kind, deadline, memory limit, payload and pipes for status and result.
Job kinds include program execution, body readback or transformation,
STEP reading, tessellation, scoring and exec on another interpreter.
_Avoid_: request (a kernel task is a thread or process)

**Frame**:
The one JSON document a worker writes to its result pipe to say how its job
ended. The caller parses it and trusts none of it
beyond what costs only that program (ARCHITECTURE.md §The sandbox).

**Backstop**:
The time past a job's deadline after which the caller gives up on its status
and replaces the zygote: a bound on a zygote that stops answering, never on
a program, which its warden ends at the deadline.

**Warden**:
The process between the zygote and one worker: it enters the worker's
namespaces, owns its deadline and reports how it ended (ADR-0002).
_Avoid_: supervisor, monitor

**Program worker**:
The process forked for one program, ended with it (ADR-0001); PID 1 of its
own namespaces (ADR-0002).
_Avoid_: runner, executor

**Body worker**:
The worker that reads a program worker's body bytes back, checks and measures
them, under the same limits: nothing a program delivers is trusted (ADR-0002).
A body transform job scales and translates the body, then checks and measures
the serialized result under its own deadline (ADR-0053).
A reconstruction job collects the checked target's surface records, adjacency
and measures under the body worker's limits (ADR-0060).
_Avoid_: verifier

**Comparison worker**:
The worker that reads the candidate and private target for reconstruction
grading into separate fresh models and runs the full check on each under
the usual limits. Its frame carries a boundary grade or readback failures
by side. An undecided grade can carry the native body JSON write refusal
for either side (ADR-0061).

**Mesh worker**:
The worker that tessellates a body's bytes for a picture (`dump_png`), under the
same limits as the others: the caller parses what it writes and trusts none of it.
_Avoid_: renderer

**Score worker**:
The worker that reads a candidate's and a target's body bytes into one fresh
model and computes the reward's four terms, under the same limits as the
others; the caller computes the reward from its frame and trusts none of it.
_Avoid_: scorer process, evaluator

**Step worker**:
The worker that reads a STEP text into a fresh model with `read_step` and
writes the bytes of one body. For multiple solids it verifies placement,
separation and preservation before serialization. A body worker independently
checks and measures the result under the same deadline (ADR-0048).
A STEP from the oracle is a hostile program's output (ADR-0011).
_Avoid_: STEP reader, importer

**Exec spec**:
What an exec job's worker runs once isolated: an interpreter, its arguments
and environment, and the paths it may read and execute, in place of the
zygote's (ADR-0004).

**Oracle worker**:
A program worker that, once isolated, execs the oracle environment's
interpreter on `tools/oracle/worker.py` to run one program on the oracle; it
keeps every limit of the worker it replaced (ADR-0004).
_Avoid_: oracle process, oracle sandbox

**Oracle zygote**:
An oracle worker that imported CadQuery once and serves programs one at a
time over its channel, forking a child for each and acting as that child's
warden: it kills the child at its deadline, then every process left in its
PID namespace, and writes the warden's record. The child keeps every limit it
inherits (ADR-0013).
_Avoid_: oracle server, oracle pool

**Oracle report**:
What one program did on the oracle: an `OracleStatus`, the exception's words,
Open CASCADE's measures, the STEP hash and, for `ok`, the STEP text with its
timestamp and counter blanked. The caller parses the oracle worker's frame.
A frame that contradicts its status, its job or its STEP's hash is a
`crash`. The data section and the last bits of measures can vary between
live runs. An oracle replay uses committed reports (ADR-0030).
_Avoid_: oracle result

## Scoring

**Reward**:
The single number a result gets, by SEED.md §7.1, under a versioned config.
_Avoid_: fitness

**Score**:
What `score` returns: the reward, its terms and the field's metrics.
_Avoid_: evaluation

**Reward config**:
The frozen `RewardConfig` holding everything a reward depends on besides the
two bodies: weights, τ, N, seed, the IoU's budget and chord, the topology
split, and the version written into every `Score` (ARCHITECTURE.md §The reward,
ADR-0008, ADR-0009).
_Avoid_: reward settings, hyperparameters

**Exact route**:
The IoU from the kernel's `interference` under a step budget: exact up to the
kernel's rounding, where the kernel answers (ARCHITECTURE.md §The reward,
ADR-0008).
_Avoid_: boolean IoU, analytic IoU

**Sampled route**:
The IoU estimated from seeded points classed by a winding number on each
body's mesh: what answers when the exact route refuses or spends its budget
(ADR-0008).
_Avoid_: Monte Carlo IoU

**Surface sample**:
A point drawn uniformly by area on a body's mesh from a seed, for the
`surface` term (ADR-0009). Never a part of a corpus: that is a slice.
_Avoid_: surface point cloud

**Noise floor**:
The `surface` term's distance between two samplings of one surface from two
seeds: what a part built two ways meets. τ is held at least five times it
(ADR-0009).

**Field metric**:
A metric computed the way a published benchmark defines it, so its numbers
compare with theirs. Kept apart from ours.
_Avoid_: baseline metric

**Invalidity rate**:
The share of all rows whose status is not `ok`, failures and scoring
failures counted (`invalidity_rate`): BenchCAD's measure, over every row.

**Digest**:
The SHA-256 of a body's bytes, or of a report's rows without anything
wall-clock. Equal digests are what determinism means here.
_Avoid_: checksum, fingerprint

## Corpora and fidelity

**Corpus**:
A pinned set of programs from one source, with its licence.
_Avoid_: dataset (a dataset is what a host publishes)

**Census**:
The count of every API call, selector string and argument form in a corpus.
It decides what `cq` implements and in what order.
_Avoid_: audit

**Unparsable**:
A program the census could not parse, kept with its exception's class and
message verbatim. A census outcome, not a status: nothing ran (ADR-0003).
_Avoid_: invalid program

**Receiver**:
What the census says a call is made on: `cq`, a root constructor
(`Workplane`), `Sketch` for calls after `sketch()` through `finalize()`,
`builtin`, an imported module, or `?` when it cannot place it. The chain
returns to its root receiver after `finalize()` (ADR-0003). A call on
the value from `Workplane.val()`, `cq.Solid.makeCylinder()` or
`cq.Solid.makeCone()` has receiver `Solid`. Standalone `fuse` and `cut`
continue with that receiver (ADR-0045), as does `Solid.clean` (ADR-0046).
A call on the value from `Solid.BoundingBox()` has receiver `BoundBox`,
and its `center` property has receiver `Vector` (ADR-0041, ADR-0042).
`cq.Wire.makePolygon()` produces receiver `Wire`.
`cq.Solid.extrudeLinear()` and `cq.Solid.makeBox()` produce receiver `Solid`
(ADR-0047).

**API form**:
A call with its argument form, the kinds of its arguments:
`Workplane.extrude(num; both=bool)` (ADR-0003).
_Avoid_: signature, overload

**Subset**:
The calls and API forms `cq` implements, grown in the knee's bundle order
(ADR-0014); a call
outside it ends `unsupported_api` naming it (ADR-0007). `cq.Subset` exposes
its declarations, selectors, end forms and whether to defer polygon lofts
as frozen data (ADR-0012).
_Avoid_: coverage

**Subset declaration**:
One `cq.CensusForm`: a call name, the runtime kinds of each positional
argument, and optional or required keywords. The same frozen record
supplies the runtime decorator and static form matching (ADR-0012).
A required keyword must appear in that API form. For example, the
keyword-only form `cq.Workplane(obj=call)` requires `obj` (ADR-0042).

**Drawing plane**:
A `cq.Workplane`'s world-space origin and right-handed local axes.
Sketch coordinates use local X and Y, and positive extrusion follows
local Z (ADR-0007). A frozen `cq.Plane` supplies the origin, x direction
and normal for a fresh `cq.Workplane` (ADR-0044).

**Stack**:
A `cq` `Workplane`'s objects, the ones its call made, newest last. Its
result is the one solid on it (ADR-0007). `pushPoints` puts a **stack of
points** on it in the plane's local coordinates. `rarray` places a grid
about the plane's origin and `polarArray` places points on a circle about
it (ADR-0019). A bore (`hole`, `cboreHole`, `cskHole`) cuts at each point
(ADR-0018). `circle`, `rect` and `slot2D` draw a profile at each point for
`extrude`, `cutBlind` or `cutThruAll`. `center` leaves one point at the new
origin and preserves the placement of pending wires (ADR-0024).
A **pending wire** is a drawn profile queued for consumption. Its drawing
placement is distinct from the position of a visible wire on the stack.
When translation moves a visible rectangle independently, plain extrusion
uses the pending wire at its drawing placement.
`workplane` and `transformed` empty the stack and append its single closed
profile to the carried sections. Sections keep their drawing order and
world placement on each branch. `loft` consumes them on its result and
puts the new solid on the stack, fused with the nearest stock by default
(ADR-0026).
`mirrorY` puts the closed profile of a reflected half outline on the stack
in the plane where it was drawn (ADR-0028).
`edges` puts a **stack of edges** on it, the solid's, the stacked faces' or
the stacked edges' own, which `fillet` and `chamfer` blend (ADR-0020).
`shell` uses only the current stack's face groups as openings. Its
result holds the hollowed solid on the same plane, with the caller as
parent (ADR-0029).
`clean` derives a child with the solid or compound on the current stack
and uses unified face boundaries for its edge selections and blends
(ADR-0040).
`translate` moves a solid or a visible rectangle on the current stack by a
world-space displacement. The result has the same drawing plane and the
caller as its parent. A compound moves as one body (ADR-0037).
`rotate` turns the solid or compound on the current stack by signed
degrees about a directed world line. The result has the same drawing
plane and pending placement, and the caller as its parent (ADR-0043).
`box` uses the drawing plane's origin or a lone `moveTo` point as its
reference point. Each true `centered` flag centres the box on that point
along its local axis, and each false flag starts it at the point along the
positive axis. The result puts the solid on the stack, fused with stock
further up the chain (ADR-0038).
`val()` wraps the first solid or compound on the current stack as a
`cq.Solid` value. A `cq.Solid` from `val()` or a cylinder, cone, extrusion or box factory can
be a `cq` result or a tool for `Workplane.cut`, which puts the cut solid
on the stack (ADR-0039, ADR-0041). `Solid.rotate` returns a standalone
copy turned by signed degrees about a directed world line (ADR-0043).

**Standalone wire**:
A frozen `cq.Wire` value carrying an ordered chain of edges in world
coordinates. A solid factory can consume it directly.

**Vector**:
A frozen `cq` value with three numeric components. Addition sums two
vectors component by component. Multiplication by a scalar scales each
component. Both produce a new vector (ADR-0045).

**BoundBox**:
A read-only box in world coordinates, returned by `cq.Solid.BoundingBox()`.
Its lengths are the differences between the tight bounds along each axis
and its center is their midpoint (ADR-0041).

**Sketch**:
A mutable `cq` value on a workplane's plane, with an ordered fold of
placed regions, a selection of plane-local points, and free edges.
`finalize` puts that sketch on a workplane's stack for `extrude` (ADR-0023).

**Loft section**:
A closed profile in the world frame where it was drawn, passed to a loft
in drawing order (ADR-0026).

**Draft**:
An extrusion whose sections offset the drawing profile as the sides
slope. In `cq`, the **slant length** is the length along a drafted side
before any collapse. Its projection along the drawing normal is the
axial height (ADR-0027).

**Edge key**:
What an axis selector ranks an edge by: its centre of mass along the axis,
exact on a line, a circle and an arc, bounded on a seam whose face's axis
crosses the selector's unless `cq` placed it, estimated on an ellipse arc or a
B-spline (ADR-0020).

**Face key**:
The centre-of-mass coordinate an axis selector ranks. A single planar face
normal to the axis uses its exact plane offset. Other keys use arris's
`surface_properties` quadrature with an interval half-width of
√area × `_CENTRE_ERROR` (ADR-0022).

**Unified face**:
Faces of one surface linked by shared edges. The selector ranks them as one
by their area-weighted centre and omits internal edges. This models
CadQuery's same-domain cleaning (ADR-0022).

**Seam**:
An edge with one face on both sides, where a closed surface (a cylinder, a
sphere) meets itself. Where it lies is the kernel's choice; a blend passes
over it. `cq` ranks a seam where Open CASCADE places it when the construction
establishes its location, including cylinders and verified full revolves
on planes with exact world axis directions (ADR-0020).

**Compound**:
CadQuery's several solids held as one value. In `cq` it is one solid
whose body holds an outer shell per material piece and an inner shell for
each sealed cavity. The solid count on each side counts material pieces
(ADR-0016).

**Selector string**:
The string a program passes to `faces`, `edges` and the other selector
methods, as written: `'>Z or <Z'` (ADR-0003).

**Slice**:
The 300 BenchCAD programs C1 runs end to end: the first 100 by stem of each
of the 3 families the census ranks first among those with at least 100
programs, listed in `tests/fixtures/c1/slice.txt` (ADR-0003).
_Avoid_: sample

**Oracle**:
CadQuery on Open CASCADE, run out of process under `tools/oracle/`, never
imported.
_Avoid_: reference implementation

**Oracle replay**:
A fidelity comparison that runs selected corpus programs under `cq` against
committed oracle reports. Each report is matched by stem, program SHA-256,
family, revision and licence. Its versions, STEP hash and measures are held
fixed across candidate runs (ADR-0030).

**Agreement tolerance**:
The four constants in `fidelity` (volume, area, centroid, bounds) inside which
`cq` on arris and the oracle measure the same part. Agreement between two
`ok` results also requires equal solid counts. Face counts are diagnostic
(ADR-0005, ADR-0016).
_Avoid_: epsilon

**Fidelity**:
How far `cq` on arris agrees with the oracle on the same programs, as a table
of classified rows.
_Avoid_: compatibility

**Fidelity table**:
The fidelity rows of a corpus under their program names (`FidelityTable`),
sorted by name and counted over every row, with a digest that the order the
rows arrive in does not move. Its arris-facing cut is the **arris report**:
refusals by kind then reason, and arris bugs with their fixture.
_Avoid_: scoreboard

**Disagreement**:
One program on which `cq` on arris and the oracle differ, and which gets a
disagreement class.
_Avoid_: mismatch

**Disagreement class**:
Why a disagreement exists, one of five (`DisagreementClass`): `cq_bug`,
`arris_refusal` (with the refusal's kind), `arris_bug`, `occt_wrong` (Open
CASCADE wrong) or `by_design` (a semantic difference by design). The rule
classes what the two statuses settle; a verdict classes the rest (ADR-0006).
_Avoid_: category, bucket

**Verdict**:
A disagreement class and its one piece of evidence: a closed form, a second
oracle's record, signed solids (for `occt_wrong` alone), a doc or ADR anchor
(for `by_design` alone), or a regression fixture. `compare` checks a closed
form and signed solids against the measures (ADR-0006).
_Avoid_: ruling, judgement

**Signed solids**:
The signed volume of each solid of an `invalid` oracle shape, from a
boundary flux independent of Open CASCADE's mass properties
(`SignedSolids`). A negative one is a solid turned inside out: evidence that
Open CASCADE is wrong where arris built the part (ADR-0006, amended
2026-11-23).
_Avoid_: orientation evidence, inverted volumes

**Fidelity row**:
One program's comparison of arris with the oracle (`FidelityRow`): `agree`,
`disagree` with its disagreement class, or `unclassified`, with both statuses,
the measure deltas and any verdict. An unclassified row makes a cycle red.
_Avoid_: fidelity result

**In-subset program**:
A parsable corpus program whose forms, selectors and end form are admitted,
with no unknown receiver, only admitted foreign calls and no deferred
literal polygon loft. Membership is decided statically from the census
(ADR-0012) and does not promise successful execution.

**Reach**:
The share of a corpus's programs that are in-subset, over all its programs: a
property of a corpus against the subset, not of the subset alone.
`census.Reach` carries the in-subset count and sorted stems with the count of
all programs, unparsable ones included (ADR-0012).
_Avoid_: coverage

**Reach curve**:
Initial reach followed by the in-subset count after admitting each missing
census item (an API form, selector or end form), chosen greedily by programs
immediately unlocked, then by programs still missing it, then kind and key.
Zero-gain items stay in the curve; unknown receivers and foreign calls
outside the admitted list stay fixed. Every count uses all corpus programs
as its denominator.

**Knee**:
The reach curve's item at which a corpus's reach first clears its T; the
items up to it are those C2 must lift (ADR-0014).

**Lift**:
Admitting a census item to the subset: `cq` runs it as CadQuery 2.3.0 does,
its `census_form` declares it, its fixtures come from closed forms, and both
corpora are re-run with every new in-subset row classed.

**Reach report**:
One corpus's fidelity table joined with its reach: reach, agreement over all
programs, timeouts, and the in-subset rows by outcome and class, with
`in_subset_cq_bug` and `in_subset_by_design` named (`fidelity.ReachReport`).

**Fidelity target**:
The minimum reach T for a corpus and zero `cq_bug` rows among its in-subset
programs. In-subset `by_design` rows require an explicit exception
(ADR-0014, ADR-0025). Fidelity reports give the agreement count over the
whole corpus alongside these checks.
_Avoid_: pass rate

**Stage**:
Where a re-scored program's failure happened: `none`, `program` (it did not
end `ok`), `target` (its target could not be read into a valid body) or
`scoring` (both bodies valid, scoring the pair failed). A `Score` carries a
status, not the stage that decided it, so the row does (ADR-0011).
_Avoid_: phase

**Re-scored table**:
The result of `rescore`: a row per program with its statuses, stage, digests
and `Score`, and aggregates over all of them, failures included, with its own
digest, the same on every machine (`RescoreTable`, ADR-0011).
_Avoid_: results table, leaderboard

**Official record ID**:
The identifier the upstream benchmark assigns to a task. BenchCAD
Vision2Code uses the `code_gen` stem as its official record ID (ADR-0032).

**Frozen STEP**:
The captured STEP bytes used as the common target by both graders and
as the source of the canonical render. The capture records a full-file
SHA-256 alongside the STEP data-section hash (ADR-0011, ADR-0032).

**Upstream grade**:
BenchCAD's per-record voxel IoU at its regrader's reported precision and
the observed outcome of the isolated grading path (`UpstreamGrade`,
ADR-0032).

**Preflight**:
The verification of a selected ID's frozen STEP, checked target, render,
mesh evidence and upstream self-grade before model dispatch. An ID enters
dispatch eligibility when every required check passes (ADR-0048).

**Vision2Code manifest**:
The versioned record of official record IDs, sources, licences, input hashes
and upstream pins that defines the denominator of a BenchCAD replay.

**Held-out task**:
A Vision2Code task whose official record ID was excluded from the earlier
matched comparison and unused by the configurations being extended. The
pilot may already hold its frozen inputs and predictions from other
configurations.

**Captured prediction**:
The model pin, prompt, render hash, decoding settings and raw response for
one official record ID, with its extracted program or capture failure. Both
graders use the same captured program.

**Cadrille validation cloud**:
The frozen sequence of 256 XYZ positions supplied to Cadrille for one
validation stem, identified by reference mesh hash, sampling recipe,
seed, transform and payload hash.

**CAD-Recode prediction**:
The model and tokenizer revisions, frozen point cloud hash, decoding
settings and raw response for one validation stem and sampling, with
its extracted program or capture failure.

**Reference frame**:
The shared coordinates for grading a validation prediction against its
reference. Each stem's frozen cloud transform records the scale and midpoint
that place the prediction in world millimetres for Gym and in the reference
mesh's normalized coordinates for mesh grading. CAD-Recode and Cadrille use
different conversions from generated units (ADR-0053, ADR-0058).

**CAD-Recode mesh grade**:
The volumetric mesh IoU and scaled squared Chamfer distance outcomes
for one CAD-Recode prediction and its complete reference mesh, in the
shared frame defined by ADR-0053.

**Mesh IoU**:
Volumetric intersection over union of the frozen reference and prediction
meshes in the reference frame. The CAD-Recode and Cadrille replays use
Manifold Boolean operations and exact signed-volume reduction (ADR-0054).

**CAD-Recode Gym grade**:
The reference admission and the execution, world alignment and score
outcomes for one CAD-Recode prediction. A checked aligned body and an
admitted target are required to score it (ADR-0053).

**Joint IoU**:
A validation stem and checkpoint for which both the mesh and Gym grades
return an IoU. A returned zero counts as a success in this tally (ADR-0058).

**One-shot generation**:
One model generation per official record ID within a configuration. The
model receives the prompt text and the frozen render. The response is
finalized before grading or execution feedback. Each configuration produces
its own captured predictions.

**Vision2Code comparison**:
The ordered join of each manifest row, its frozen prediction outcome, the
upstream grade and the Gym row, with aggregates and a canonical digest.

**Paired score**:
A Vision2Code comparison row with an upstream `scored` grade and a Gym
score containing geometry IoU and field metrics. It includes an upstream
metric return of zero.

**Useful pair**:
A paired score whose upstream voxel IoU and Gym `voxel_iou_64` are both
positive. Both metrics measure overlap after normalizing each body.

## BenchCAD Vision2Code

**Cohort**:
The official record IDs shared by all configurations in one matched
Vision2Code comparison (ADR-0034, ADR-0035).
The Qwen prompt comparison's **probe** uses the 30 matched IDs. Its
**confirmation** uses the 270 remaining pilot IDs with the compact prompt
if the probe passes the gate (ADR-0036).

**Arm**:
One configuration in a matched Vision2Code comparison. The Qwen prompt
comparison has a default arm and a compact arm (ADR-0036).

**Vision2Code retry**:
One additional generation for the same official ID after a failed Gym
program execution, given the preceding program and its execution diagnostic.
Record the model for each attempt and identify any change of model.
The one-shot prediction is attempt 1. Replaying a grade or resending an
HTTP request does not count as a model repair.

**Qwen generation telemetry**:
The generated token count and stop reason for one Qwen prediction. The
count excludes the input prefix and includes a terminal special token.
The stop reason is EOS, token cap, or unexpected. Both values are absent
when generation telemetry is unavailable (ADR-0036).

**Rate snapshot**:
The dated Standard token prices used for reservations and cost estimates
in the Vision2Code expansion (ADR-0035).

**Reservation**:
The estimated upper cost of one API request, entered in the journal before
dispatch. Every journaled reservation counts toward the cap, including a
probe or uncertain delivery (ADR-0035, ADR-0057).
