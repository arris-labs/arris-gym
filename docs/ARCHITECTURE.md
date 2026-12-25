# Architecture

arris-gym is a Python library: it runs model-written CAD programs on the
`arris` kernel in a sandbox, returns a typed outcome for every program, and
scores the result against a target. This document is the design the code is
held to. The roadmap says what lands when; a sentence here describes what a
milestone must build until that milestone lands.

`⚠ OPEN:` marks a question left for implementation time; an ADR closes it.

## Modules

```
src/arris_gym/
  sandbox/   zygote, program worker, ExecResult and Status, result cache
  cq/        the CadQuery-compatible subset over arris.build
  describe/  private reconstruction description and boundary grade records
  reward/    iou, surface, measures, topology, field metrics, the reward
  census/    parses a corpus and counts the API forms it writes (`arris-gym census`)
  fidelity/  oracle comparison and the disagreement classes
  rescore/   per-benchmark adapters, the re-scored table (`arris-gym rescore`)
  _cli.py    the `arris-gym` command; _markdown.py, the code span fidelity and rescore share
tools/oracle/  its own uv env: CadQuery/OCP, run and never imported
tools/benchcad/  Vision2Code prediction capture and offline replay (ADR-0032)
tools/cadrecode_references.py  CAD-Recode validation reference capture and offline replay
tools/cadrecode_model.py  CAD-Recode prediction capture, oracle mesh capture and offline comparative replay
tools/cadrecode_model_report.py  reproducible report from verified CAD-Recode replay rows
tools/cadrecode_inference/  locked CAD-Recode CUDA decoder environment, invoked as a subprocess
tools/cadrille_inference/  locked Cadrille point-cloud CUDA decoder, invoked as a subprocess
tools/cadrille.py          capture shared validation clouds, replay two checkpoints and generate their report
tools/gate_groups.py  run the offline gate's fixed pytest groups
```

Later cycles add `synth/`, `train/` (behind the `[train]` extra)
and `sketch/` (SEED.md §7, Layout). None exists until its cycle opens.

**The layer rule**, held by `tools/check_layers.py` in the gate:

| Module | May not import |
|---|---|
| everything in `src/` | `cadquery`, `OCP`, `tools` |
| `sandbox`, `reward`, `cq` | `arris_gym.train`, `arris_gym.rescore` |
| `rescore` | `arris_gym.train`, `tools` (it imports `sandbox`, `reward`, `census`) |
| `cq` | anything but the standard library, `arris` and `arris_gym.cq` |
| `reward` | `@`, `**`, `np.dot`, `np.linalg`, `np.exp`, `np.sin` and their kin, `math.exp` and its kin, `random` (§Determinism) |

`cq` keeps its boundary so it can become its own package (`arris-cq`) once
fidelity is good. It never moves into the `arris` repository, whose API is
not shaped by CadQuery's semantics.

## Outcomes

`run` never raises on a program. It returns a frozen `ExecResult`:

```python
class Status(enum.Enum):
    OK, SYNTAX, RUNTIME, UNSUPPORTED_API, ARRIS_REFUSAL, CHECKER_FAIL, TIMEOUT, CRASH

class ArrisRefusal(BaseModel):   # set exactly when status is ARRIS_REFUSAL
    kind: str                    # the exception's class name: "OpDegenerateError"
    message: str                 # str(exception), verbatim
    entities: tuple[str, ...]    # the ids it names, as the message writes them

class ExecResult(BaseModel):
    status: Status
    message: str                 # what a model sees on a retry; verbatim
    refusal: ArrisRefusal | None
    body: BodyRef | None         # set exactly when status is OK or CHECKER_FAIL
    measures: Measures | None    # set exactly when status is OK
    violations: tuple[str, ...]  # the checker's, for CHECKER_FAIL
    program_sha256: str
    dialect: Dialect
    versions: Versions           # arris, numpy, arris-gym
    seconds: float               # outside every digest: wall-clock is not a result
```

`BodyRef` is the worker's `write_body` bytes and their SHA-256, which it
checks on construction. `Measures` is the volume, area, centroid, bounds,
face, shell and solid counts, genus and a face-kind histogram (kind and
count pairs, sorted by kind), so a fixture or a digest needs no worker.
The body worker uses tight bounds for selected `cq.Solid` factory and
Boolean results and for their transformed or cleaned copies. Other
program results use the kernel's padded bounds.
`Measures.solids` counts the body's outer shells. For a body with several
shells, the body worker gets the count from arris's STEP writer, which
groups shells by orientation and nesting (ADR-0016). A refused export
leaves the solid count unknown. `ExecResult`
refuses a combination its status contradicts: a refusal without
`ARRIS_REFUSAL`, a body without `OK` or `CHECKER_FAIL`, measures without `OK`, violations without
`CHECKER_FAIL`.

`status` is a plain enum so that `result.status is ag.Status.OK` holds as in
SEED.md §5; the refusal's kind lives beside it. **The kind is the exception's
class name.** The wheel has no finer vocabulary: a fillet too large for its
edge raises `OpDegenerateError` with a `reason`, so the seed's illustrative
`blend-too-large` is not a kind that exists. The refusal histogram groups by
class and, within it, by `reason` where the class carries one.

How each status is decided, always from a type or from how the process ended,
never from a message's wording:

| Status | Decided by |
|---|---|
| `syntax` | `SyntaxError` or `UnicodeEncodeError` from `compile`, before anything runs |
| `unsupported_api` | `cq.UnsupportedApi`, raised by the subset, naming the call |
| `arris_refusal` | an `arris.ArrisError` subclass; `arris.build`'s `SelectionError` and `SketchError` are subclasses too |
| `runtime` | any other exception, `SystemExit` and `MemoryError` included; a program that ends without a result; or body bytes the body worker cannot read for any reason but the checker's |
| `checker_fail` | the body worker's `read_body` raises `BodyRejectedError`, or its `check(body, "full")` is not `ok` |
| `ok` | the body worker read the body back and the checker accepts it |
| `timeout` | the deadline passed; the warden killed the worker |
| `crash` | a worker ended without delivering a valid frame: a signal, an exit (`os._exit`, a kernel abort), a frame missing, oversized, unparseable or contradicting its status |

A crash's message names the worker and the signal or exit code, then the
last `STDERR_TAIL_BYTES` (4 KiB) of the worker's stderr, where a kernel abort
writes its reason; stdout goes to `/dev/null`. An `abort` in the program
worker ends by `SIGSEGV` on x86-64 and by `SIGTRAP` on arm64: the kernel
does not deliver the `SIGABRT` to PID 1 of a namespace, and glibc falls back
to its abort instruction, `hlt` on one and `brk` on the other.

[Reconstruction grading](#reconstruction-grading) keeps the candidate and
target execution statuses separate from the comparison. A failed build
skips comparison. A failed comparison job leaves both statuses intact.
Neither case receives a grade, and both count as zero credit.

**Where a program's result comes from.** In the `cq` dialect, the argument of
its last `show_object` call, else module-level `result`, else module-level `r`
(ADR-0015). A present value wins even if invalid: `result = None` does not
fall through to `r`. BenchCAD programs assign `result` and end in
`show_object(result)`. In the `arris` dialect, the
module-level `result`, an `arris.build.Solid`. The census counted BenchCAD's
end forms: all 17,900 programs end in `show_object(result)`. A `cq` result
resolves from a `cq.Solid` value or from the solid on a `Workplane`'s
stack (ADR-0007, ADR-0039, ADR-0041). A missing or invalid result is `runtime`. A CadQuery
**compound** is that one solid, its body holding an outer shell per
material piece and a shell for each sealed cavity (ADR-0016).
CAD-Recode's original validation split ends in `r = …` on all 968 programs.
The subset admits that end form (ADR-0015). The CAD-Recode reach curve
starting from the C1 subset ranked it first, a bridge that unlocked no
program without further API forms.

## The census

`arris_gym.census` parses a corpus and counts what its programs write; it runs
none of them (ADR-0003).

- **Parse, never run.** `census_program` reads one `CorpusProgram` with
  `ast.parse` in the caller's process. Any exception out of parsing or
  counting (`SyntaxError` including a NUL byte, `RecursionError`,
  `MemoryError`) makes the program an `Unparsable` with the class and message
  verbatim; the census never raises on a program. Parsing and counting run
  on a fresh thread with a fixed stack, because `ast.parse`'s depth limit
  follows the C stack depth of its caller; every traversal is iterative.
- **What is counted.** Per program: calls as `receiver.name`
  (`Workplane.extrude`), each with its **API form** (the argument kinds and
  sorted keyword names), the **selector string** of a `faces`-style call,
  calls on a receiver the census cannot place (`?`, listed with their text),
  calls on `builtin` and other modules (`foreign`, counted, not ranked), and
  the program's end form. A chain carries its root constructor's receiver,
  switches to `Sketch` after `sketch()`, and returns to the root receiver
  after `finalize()`. Standalone solid factories and `Workplane.val()`
  give subsequent calls the `Solid` receiver. Standalone `fuse`, `cut`,
  `clean`, `scale`, `translate` and `rotate` preserve that receiver.
  The declared standalone cut forms take one or two positional tools.
  An assigned name carries its receiver when all its bindings agree.
- **The ranking.** Per family: distinct calls, then distinct selector
  strings, then distinct API forms, ascending, ties by name. `select_slice`
  takes the first 3 families with at least 100 programs and the first 100
  stems of each.
- **The report.** `CensusReport` is a frozen model of sorted `(key, count)`
  tuples; its `digest` is the SHA-256 of its canonical JSON, and input order
  does not move it. A report whose digest disagrees with its content is
  refused.
- **The corpus.** `census.benchcad` downloads `code_gen` at the pinned
  revision with `huggingface_hub` and reads `stem`, `family` and `code` with
  `pyarrow`; both are the `[corpus]` extra, imported lazily. A row count other
  than 17,900 raises. `census.cadrecode` reads only `val/*.py` from the
  authors' `filapro/cad-recode` original release at revision
  `17d554bbc50a23de6cf6a742a3e0ed867f000153`, under CC-BY-NC-4.0. Its exact
  count is 968 (the source card says approximately 1k); another count or
  duplicate stem raises. It keeps the original file stem and labels the
  family `validation`, since the source supplies no families. Downloads
  list only the validation directory, avoiding the million training files;
  text is read without newline translation.
- **Reach** (ADR-0012). `census.reach(programs, cq.subset())` returns a
  frozen `Reach`: the count of all programs, the in-subset count and its
  sorted stems. It accepts source records or saved per-program census
  outcomes. A program must parse, match every non-foreign API form, use only
  admitted selectors and end forms, and have no unknown receiver.
  Arguments to `cq.Plane` follow the same kind rules as other calls:
  `origin`, `xDir` and `normal` are required keywords that take tuples.
  `cq.Workplane` declares separate positional forms for a name string and a
  `Plane` value, plus a keyword-only form requiring `obj`. A `Plane` value
  reaches the positional form through a name, expression or call. These
  dynamic kinds may also represent a string, so runtime decides which form
  applies (ADR-0044). Addition and multiplication on an established
  `Vector` receiver use the declared operator forms. The cone and Vector
  factories also resolve through direct callable assignments (ADR-0045).
  `cq.Wire.makePolygon` declares one positional list and gives calls on
  its result receiver `Wire`, including through aliases and assignments
  (ADR-0047). `cq.Solid.extrudeLinear` declares positional wire, list and
  vector arguments. `cq.Solid.makeBox` declares three numbers and a vector.
  Both give calls on their results receiver `Solid` (ADR-0047).
  `Solid.rotate` declares two positional tuples and one number and retains
  the `Solid` receiver for subsequent calls. A solid from an aliased
  factory or `Workplane.val()` also admits the form. Receivers obtained by
  calling a local function stay unresolved (ADR-0043).
  Foreign calls must belong to the fixed Python builtins
  or standard-library roots in `census/_foreign.py`. The current subset
  defers literal polygon lofts beyond the limits in ADR-0026. The static proof counts edges
  after applying `close()`'s endpoint tolerance.
  `ProgramCensus.deferred_polygon_loft` records the recognized chain,
  and `Subset.defer_polygon_lofts` applies the flag. Unparsable and
  deferred programs stay in the denominator. Duplicate stems are refused.
  The C1 slice has reach 300/300, checked offline from
  `tests/fixtures/c1/reach-programs.jsonl.gz`.
- **Reach curve.** `census.reach_curve(programs, subset)` returns a frozen
  `ReachCurve`: initial reach and `ReachStep` records, each admitting one
  missing census item (`kind` `form`, `selector` or `end_form`, and the exact
  `item`). Each step chooses the item unlocking the most programs
  immediately; among ties, zero included, the item missing from the most
  still-unlockable programs, then kind and key. Programs needing several
  items are so bridged in the order they share them, never alphabetically.
  Unknown receivers and foreign calls outside the admitted list stay fixed:
  items only such programs use come last with zero gain. Every program
  remains in the denominator. On BenchCAD the C1 subset has reach
  1,871/17,900; seven forms reach 4,523, the first selector (`>Z`) comes
  fifteenth, and twenty-four items pass half (9,061); all 17,900 after 57. On
  CAD-Recode the C1 curve's end form `r = …` comes first: 37/968 after
  three items, 104 after four, 697 after 17 and all 968 after 20.
  Input order cannot move the curve's canonical-JSON digest.
- **The command.** `arris-gym census --corpus benchcad|cadrecode [--out DIR]`
  writes `census.json`, `programs.jsonl.gz` and `reach.json` (`slice.txt` for
  BenchCAD only), and prints totals and the census digest. Per-program rows
  carry the census outcome, family, program SHA-256 and corpus source,
  revision and licence, never program text. Gzip uses a zero timestamp. The
  C2 BenchCAD census and reach curve live under `tests/fixtures/c2/benchcad/`;
  CAD-Recode's under `tests/fixtures/c2/cadrecode/`. Without the extra it
  exits 2. The committed run is `tests/fixtures/c1/`: 17,900 parsed, none
  unparsable, 106 families, slice `phone_stand`, `venturi_tube`, `lobed_knob`.

## The sandbox

**A program runs alone, on a fresh model, in a forked process** (ADR-0001),
**as PID 1 of its own namespaces, under a warden** (ADR-0002).

```
caller ─ socket ─▶ zygote ──fork──▶ warden ──fork──▶ program worker (PID 1)
                   arris, numpy,    namespaces,      setsid → stdio → fds closed
                   cq imported;     mounts read-only; → rlimits → Landlock
                   builds nothing   deadline, status   → seccomp → compile → exec
                                                       → write_body → result pipe
```

- The **zygote** is a clean interpreter started by `subprocess`: forking the
  caller would be unsafe, since a training loop has threads. Its environment
  is `OPENBLAS_NUM_THREADS=1` and `PYTHONHASHSEED=0`, nothing else from the
  caller's. It imports everything once and never builds, so every fork starts
  with `arris.build`'s default model unmade. It serves many forks and is
  replaced if it dies. Before serving, it probes that it can isolate a
  worker; where it cannot, starting it raises `SandboxUnavailable`.
- **Transport**: one job is one message on a `SOCK_SEQPACKET` socket pair:
  its kind, deadline and memory limit, with four descriptors passed by
  `SCM_RIGHTS`, the write ends of the job's status, result and stderr pipes,
  which the caller creates, and a memfd holding the payload, which the worker
  reads. A program job's payload opens with one byte naming its dialect
  (ADR-0007), then the program's text. An exec job may carry a fifth
  descriptor, its channel, which its worker keeps across the exec
  (ADR-0013). The zygote forks the warden, closes its own copies and reaps it; it
  never reads a status, a result or a worker's stderr, which run from the
  warden and the worker straight to the caller. The warden and the worker close every descriptor
  they were not given, the job socket among them. The caller reads at most
  `MAX_RESULT_BYTES` (64 MiB) of a result and keeps none of one past it; it
  waits for the status a **backstop** (2 s) past the deadline, then gives the
  job up and replaces the zygote. A warden outlives its zygote and keeps its
  deadline, so a zygote's death costs only the jobs it held unforked.
- The **program worker** reads the text, compiles and runs it, decides the
  status by type (the table above) and writes one JSON **frame** to the
  result pipe. The frame carries status, message, refusal and, when there
  is a result body, its base64 `write_body` bytes and bounds policy. Frame
  writing is restricted to the worker's PID so its own child processes
  cannot return through the worker's frame writer. The program reaches the
  `Solid`'s model in its own process. A frame with a
  body goes to a **body worker**, a second job under the same limits and the
  same deadline, which reads the bytes into a fresh model, runs the checker
  and the measures, and writes a frame of its own (status, message,
  measures, violations). The caller parses each, and a frame that is
  missing, oversized, unparseable or contradicts its status is a `crash`,
  whole; so is a program frame claiming a status only the body worker or
  the caller decides. A worker's frame counts only if the warden saw it
  complete its isolation and exit with code 0.
- The **score worker** (`reward/_job.py`) is a job of its own kind, `score`,
  under the same warden and limits: its payload is both bodies' bytes and the
  reward config, which it reads into one fresh model to compute the four
  terms, and its frame holds the terms and the IoU's route. The zygote's entry
  (`sandbox/_zygote_main.py`) registers its handler before serving, so the
  zygote module never imports `reward`. The caller parses the frame strictly:
  one that is not whole, contradicts its status or holds a term that is not a
  finite number in [0, 1] is a `crash`; the caller computes the reward from the
  terms itself. Its deadline is 30 s by default, above the 17 s ADR-0008
  measured for the slowest exact answer under 30 concurrent processes.
  The caller can set it through `score(timeout=…)` or the replay option.
- The **step worker** (`sandbox/_step.py`) is a job of its own kind, `step`,
  under the same warden and limits: a target's STEP text is the output of a
  hostile program (ADR-0011). It runs `read_step` on a fresh model. For one
  solid it serializes the body directly. For several it verifies one shared
  coordinate system and unique use of each solid, checks every component
  and requires every pair to be `apart`. It combines the world-space bodies
  in file order with `fuse_many`. Zero solids or insufficient evidence give
  `runtime`. Native refusals retain their kind, message and entities.
  The independent body worker checks the serialized body under the same
  deadline. Both the combination and its readback must preserve volume,
  area, centroid, bounds, material piece count and shell count
  ([ADR-0048](adr/0048-admit-verified-compound-step-targets.md)).
  Only `ok` admits a target. A `checker_fail` retains the complete diagnostic
  body and violations ([ADR-0050](adr/0050-checker-failures-preserve-the-diagnostic-body.md)).
  `read_target` returns
  a `TargetResult` (status, message, refusal, body, measures, violations,
  `step_sha256` of the text's data section, versions). A step frame that is
  not whole or contradicts its status is a `crash`, as any frame is.
- A **body worker** on a transform job (`sandbox/_body.py`) reads the candidate
  into a fresh model, scales it about the world origin, translates it and
  reads the serialized result into a fresh model for the same full check
  and measures as a body worker. It preserves native refusals and checker
  reports, and runs under its own deadline and memory limit.
- A **body worker** on a reconstruction job (`sandbox/_body.py`) reads a
  target's body bytes into a fresh model, runs the same full check, and
  collects whole-body measures, surface fields and face adjacency. The
  opt-in job uses the usual worker limits. It sends frozen, validated
  records to `describe/` with geometry present only on success. A rejected
  body keeps the kernel's diagnostic text in the job outcome.
- The **comparison worker** (`sandbox/_comparison.py`) receives the
  candidate and private target body bytes in one job under the same worker
  limits. Only this worker receives the pair for reconstruction grading.
  Program jobs carry the dialect and program text. The comparison worker
  reads each body into its own fresh model and runs the full check on
  both. The caller validates one reply containing a grade or the readback
  failures by side. A worker that exits successfully with a missing or
  malformed reply still costs the job a `crash`.
- The **warden** is one fork per program. It enters new user, network, PID,
  mount and IPC namespaces, makes every mount read-only, forks the program
  worker and reports how it ended on a status pipe the worker never holds,
  with whether the worker completed its isolation before the program ran.
- The **program worker** is PID 1 of that PID namespace. Nothing survives it:
  when it ends the kernel kills every process it left, `setsid` or not, so
  there is no state to reset and no worker to recycle after a crash.
- **Timeout**: the warden owns the deadline, polls the worker's pidfd until it
  and then sends `SIGKILL`. A worker that ignores every signal still ends.
- **Memory**: `RLIMIT_AS` before the program starts. An allocation past it
  raises `MemoryError` (`runtime`); a failure inside the kernel that aborts
  is `crash`. `RLIMIT_CORE` is 0. `memfd_create` and `shmget`, whose memory
  the limit does not count, are refused.
- **Network**: an empty network namespace, in which a connect fails with
  `ENETUNREACH`; a socket of any family but `AF_INET` and `AF_INET6` is
  refused, Unix sockets included (seccomp).
- **Filesystem**: Landlock allows reading only beneath the interpreter's
  prefixes, the site-packages directories and `arris_gym`'s own directory;
  nothing is written anywhere, since every mount is read-only, and no file is
  `execve`d. An exec job (ADR-0004) reads its spec's paths instead (the
  interpreter's prefixes and the shared libraries its loader lists for it,
  which a standalone build keeps outside them), and its `execve` reaches its
  interpreter and that interpreter's ELF loader alone.
  The loader runs any file the job can read (Landlock cannot refuse
  `mmap` with `PROT_EXEC`), under every other limit here.
- **Processes**: `RLIMIT_NPROC` is 4, counted per user namespace: the warden,
  the worker and two more tasks. A fork bomb stops there.
- **Concurrency**: the caller's `workers=N` bounds the live forks. Results
  come back in submission order whatever order workers finish in.

Where user namespaces, Landlock, `mount_setattr` or seccomp are missing, the
sandbox refuses to start rather than run unisolated. It is Linux-only, on
x86-64 and AArch64. ⚠ OPEN: macOS and Windows, or a statement that scoring is
Linux-only and other platforms use a container; Docker's default seccomp
profile refuses the user namespace the sandbox needs.

**Threat model.** A program is hostile. The boundary is the process and the
namespaces; nothing relies on restricting Python's builtins inside it. Every
limit is one the program cannot lift: rlimits are hard, its capabilities are
dropped, and the read-only mounts are locked against a nested namespace. A
program can reach its own result pipe, so nothing it delivers is trusted:
a **body worker**, forked under a warden with the same limits, reads the body
back with `read_body` and runs the checker, and the caller only reads what
the body worker reports. A successful `cq` frame can request tight bounds.
The isolated body worker computes them from the checked body (ADR-0039).
Outside the readable directories, a program can see path metadata such as
existence, size and timestamps. Syscall filtering beyond ADR-0002's list
waits until a hostile program shows the need.

**The cache** maps `hash(program, dialect, memory, nproc limit, arris, numpy,
arris-gym versions)` to the result. SEED.md §6 keys it on the program, dialect
and arris version; the limits join them because a program can catch
`MemoryError` and go on, and arris-gym's version stands for `cq`'s until they
split. `timeout` is not in the key, since no outcome that depends on it is
stored: never `timeout`, `crash`, or a `MemoryError` (known by type: a frame
says it ended on one). `Sandbox(cache_dir=None)` keeps results in memory; given
a directory, one JSON (the result without its body) and one body file by key,
each written by rename with the JSON last. A torn entry or an older entry
whose measures lack the `solids` field is a miss. `executions` counts programs
actually run. Nothing the cache holds is reachable by a worker.

## Reconstruction description

The reconstruction description presents a checked target's surfaces,
face adjacency and whole-body measures. The target stays private for the
grader. Surface records contain every available geometric field from
[`SurfaceInfo`](ARRIS_API.md#surfaceinfo), including the frame origin and
basis vectors. [ADR-0060](adr/0060-preserve-binary64-reconstruction-parameters.md)
specifies the fields present by kind. Coordinates and lengths are in
world-space mm, areas in mm², volumes in mm³, angles in radians and
directions are dimensionless.

The body worker builds adjacency from `edges_of` and `faces_of`. Each
unordered pair of distinct faces sharing an edge appears once. A seam
on one face contributes no pair. Faces use local indices and pairs are
sorted. Version 1 has four keys in order: `version`, `faces`,
`adjacency` and `measures`. Each face starts with its `kind`. The private
reader requires the unavailable fields listed in ADR-0060 to be omitted.
It rejects duplicate object keys, requires JSON numbers in numeric
fields, and checks the version, surface fields, measure finiteness,
face count and adjacency references.

## Reconstruction grading

[ADR-0061](adr/0061-grade-proven-reconstruction-boundary-agreement.md)
requires proof of [boundary agreement](../GLOSSARY.md#programs-and-outcomes)
in world coordinates. The comparison worker returns an undecided grade
when proof runs out, including for identical body bytes without a proof.
Readback failures carry native exception class, message and entities when
available, and any checker violations, for each side independently. A
worker crash or timeout carries its own job outcome. These failures have
no grade. A refusal to write native body JSON after successful readback
or a refusal from the world trim query leaves the grade undecided and
carries the same native diagnostics by side. Incomplete trim evidence
retains the native reason and local entity when present. A local witness
can prove a difference even when whole-body trim evidence is incomplete.

The frozen table keeps one row per attempt in input order, including
failed builds. Comparison requires a successful build on both sides. Rows keep
the source, licence, program and body digests, dialects, versions,
available measures and verbatim diagnostics. They contain no body bytes
or timings. The grading version tracks the proof and credit rule. Each
proven match earns one credit. The lower bound divides the total credit
by all attempts. Counts keep each execution status, readback failure,
worker failure and grade at its own stage and side. Counts group native
body JSON write refusals and trim query refusals by side and exception class,
and incomplete evidence by side and reason. An invalid target blocks
publication whether it fails during execution or comparison readback.
Rows include proof diagnostic fields only when present.

Grading version 4 uses the vertical solid cylinder proof in
[ADR-0063](adr/0063-grade-proved-cylinder-boundaries.md) and the two-bore
plate proof in [ADR-0064](adr/0064-grade-proved-two-bore-plates.md) on arris 0.15.0.
The worker reconciles complete `Model.world_trim_images` evidence with
the native topology of each checked solid. Two complete outward-facing
disks cap a wall tiled exactly once in every angular sector of every
height band. Opposite directed uses close both seam copies, generators,
interior axial rims and cap rims. Exact separation of multiple shells
lets the worker compare sorted collections of axis locations, radii
and cap heights.

The two-bore plate proof joins the cap perimeters and four sides along
the twelve box edges. Each cap has two complete inner
rings using the spatial centers certified by the world trim query.
Their circles agree between caps and have strict clearance to each
other and the sides in exact dyadic coordinates. Every inward wall
belongs to one of the two cap circles. Directed wall loops verify the
rims and generators. The same count as for cylinders proves multiplicity
one in every angular sector of every height band in each bore. Opposite
uses close the cap rims, seams and interior joins. The six box bounds and
the sorted bore centers and radii determine agreement between proved plates.
A vertical planar patch proves a difference from every proved collection
of solid cylinders.

A checked body's exact, nonzero horizontal disc or rectangle strictly
between a proved plate's cap heights proves a difference. The witness
resolves a reachable face and its oppositely directed edge uses from
native JSON. The frame, row and counts keep the incomplete whole-body
trim diagnostic on the side that reports it. The single-bore reproducer
and mixed-axis cylinder regressions remain undecided.

## Dialects

`dialect="arris"` runs `arris.build` as it is. `dialect="cq"` runs the subset.
Both yield the same `ExecResult`.

`cq` is an API-compatible reimplementation over `arris.build`, nothing copied:
the **subset**, grown in the knee's bundle order, riskiest first (ADR-0014).
The constructor accepts a named plane, `Workplane("XY")`,
`Workplane("YZ")`, `Workplane("XZ")` or `Workplane("ZX")`, each with an
optional `origin=`. `Workplane(obj=solid)` starts at the world origin on
XY, with the supplied solid or compound and its seam records on the
stack. It starts with a fresh drawing context (ADR-0042).
`cq.Plane(origin=…, xDir=…, normal=…)` takes three finite three-number
tuples to specify a world-space origin and two perpendicular directions.
The normal gives local +Z, the x direction gives local +X to within
roundoff and Z × X gives local +Y. Pass the frozen plane as the only
argument to `cq.Workplane` to start an empty stack and fresh drawing context
on its axes. The same plane can start multiple independent workplanes.
Invalid numeric values end `runtime`, and unsupported API forms end
`unsupported_api` (ADR-0044). Other forms include `Vector`,
`transformed`, `workplane` (with an optional `offset=`), `faces` with the six
axis selectors `>X <X >Y <Y >Z <Z` (a second `faces(sel)` ranks only the faces
the first kept), `edges` and `edges(sel)`, `fillet`, `chamfer`, `shell`, `pushPoints`,
`rarray`, `polarArray`, `hole` (a diameter, with `depth=`), `cboreHole`,
`cskHole`, `cutBlind`, `cutThruAll`, `center`, `box`, `cylinder`, `sphere`,
`circle`, `rect`, `slot2D`, `polygon`, `extrude`, `loft`, `clean`, `translate`,
`rotate`, `val`, `union`, `cut`, `moveTo`, `lineTo`, `threePointArc`,
`polyline`, `close`, `mirrorY`, `revolve` and
`Workplane.sketch()`. The edge selectors include the six axis selectors,
`|X |Y |Z` and `'>Z or <Z'`. Edge selections rank by centre of mass.
`fillet` and `chamfer` blend selected edges, or every edge of the stacked
faces or solid, in one call that skips seams (ADR-0020). `cutBlind` cuts
pending profiles in one call (ADR-0019).

`shell(thickness)` takes one positional number and uses the nearest solid
in the chain. Only selected faces on the current stack supply openings.
Each selected group contributes its constituent kernel faces in order.
A negative thickness requests an inward offset on convex planar stock
or a full circular cylinder with one flat end selected. A planar shell
with an empty opening list has a sealed cavity. The result holds one
solid on the caller's plane and keeps the caller as parent. Its
selectors use the new solid, and the caller's branch retains its
original selection. Outward arc joins, unverified inward joins,
explicit join arguments and a visible pending wire or drawn path end
`unsupported_api`. Missing stock and stock with multiple boundary
shells end `runtime`. The kernel validates zero and non-finite
thickness and decides whether it can build the offset. Its refusals
are verbatim (ADR-0029). The pinned wheel can refuse stock with
coplanar subdivisions or a cavity that closes below the rim.
[Backlog findings](BACKLOG.md#inward-shell-offset-limits)

`clean()` derives a child with the solid or compound on the current stack.
It preserves the arris body, the drawing plane, pending sections and seam
records. The child uses the boundaries of unified faces for direct
`edges` selections and blends. Selectors and blends that require a joined
boundary edge return `unsupported_api`. The selection rule follows the
same solid through derivation, translation and rotation. The caller's branch
keeps its prior selection behavior, and newly built bodies use their own
selection rules. Arguments and stacks without a solid return
`unsupported_api`, including when the chain holds stock (ADR-0040).

`translate((dx, dy, dz))`, `translate([dx, dy, dz])` and
`translate(cq.Vector(dx, dy, dz))` move the current stack's solid in world
coordinates, including a compound as one body. Tuples and lists require
three numbers and exclude booleans. A genuine Vector or its subclass
supplies its three stored components. The result keeps
the drawing plane and pending placement and links the caller as its parent.
The source branch keeps its solid. Selectors and booleans use the moved
solid, and cylindrical seam records and an applicable full-revolve
meridian move with it. Cleaned solids and rounded drafts keep their
unified edge selection. The kernel validates numeric displacements and
the body worker checks the result (ADR-0037).

On a stack holding one plain pending rectangle, the same forms move the
visible wire in world coordinates, including along the plane's normal.
The source branch keeps its wire. The translated child keeps the drawing
plane, its reference plane and the pending wire at its original placement.
Plain `extrude(distance)` on the child uses that pending wire and combines
with stock in the chain. Its result has consumed the pending wire.
Other operations on the translated rectangle end `unsupported_api`,
including using it as a tool and supplying `both=` or `taper=` to
extrusion. Other argument forms and stack contexts also end
`unsupported_api`. A returned wire-only stack has the usual no-solid
`runtime` status. A nonfinite translated sketch origin ends with the
kernel's `OpDegenerateError` at translation (ADR-0037).

`rotate(start, end, angle)` turns the current stack's solid or compound by
a signed angle in degrees about the directed world line from `start` to
`end`. The two points are positional three-number tuples. The child keeps
the drawing plane and pending placement and links the caller as parent.
The source branch keeps its solid. Cylindrical seam records and unified
edge selection follow the copy. A verified full-revolve meridian keeps
its placement when its axis aligns with a world axis within the model's
angular tolerance. An oblique axis uses the selector interval. Other
argument forms and stacks without a solid end `unsupported_api`. The
adapter scales nonzero directions if squaring their length would overflow
or lose precision in the subnormal range. Oblique placement preserves the
radial displacement when an endpoint has a large component along the axis.
The kernel validates the axis and angle, and the body worker checks the
result (ADR-0043).

For verified full revolves of a cylinder or rivet profile on a plane
with exact world axis directions, `edges` ranks the seams from the
meridian placement and its applicable translations and rotations. The
placement applies to the revolved solid and selections on it (ADR-0020,
amendment of 2026-11-24, ADR-0037 and ADR-0043).
The sketch forms are `push`, `reset`, `circle`, `rect`, `face`, `segment`,
`arc`, `close`, `assemble` and `finalize` (ADR-0023).
CadQuery STEP export ends `unsupported_api`.
Every implemented call checks its form (`cq/_forms.py`): a keyword, count or
kind of argument outside the declaration ends `unsupported_api` naming
the form. A program's result is the last `show_object` argument, else
module-level `result`, else module-level `r` (ADR-0015). A
`cq.Solid` value or the solid on a `Workplane`'s stack resolves to one kernel
solid. An invalid selected value ends `runtime`.

`Workplane.val()` reads the first object on the current stack when it is a
solid or compound. It returns a frozen `cq.Solid` holding the same body
and seam records. The value works as a result with its source Workplane's
measures policy and as a tool for `Workplane.cut`. The census reads calls
on the returned value as calls on `Solid` through chains and assignments.
Arguments and other stack contents end `unsupported_api`, including
when the parent chain holds stock.

`Solid.BoundingBox()` reads the tight world-space bounds of a standalone
solid or compound. The read-only `cq.BoundBox` provides the six
coordinates `xmin`, `ymin`, `zmin`, `xmax`, `ymax` and `zmax`, the interval
lengths `xlen`, `ylen` and `zlen`, and the interval midpoint as a
`center` vector. Arguments, direct construction and other public
members end `unsupported_api` (ADR-0041).

`Solid.scale(factor)` returns a copy of the solid or compound, including
at factor one. It multiplies world coordinates and cylindrical seam
radii by a positive finite factor. The kernel validates numeric values
and preserves provenance through the operation. The copy keeps its
source's result measures policy and can be used as a cut tool
(ADR-0042).

`Solid.translate(vec)` copies a solid or compound with a world-space
displacement and carries its cylindrical seam placement. It accepts a
three-number tuple or a vector. Unary minus on a `Vector` returns the
three negated components, so `solid.translate(-solid.BoundingBox().center)`
centers the solid's tight bounds at the world origin (ADR-0042).

`Solid.rotate(start, end, angle)` copies a solid or compound about a
directed world line. Pass two positional three-number tuples and a
positional signed angle in degrees. Boolean coordinates and angles and
other argument forms return `unsupported_api`. An integer too large
to convert to a float returns `runtime`. The kernel validates the axis
and angle. A valid zero turn returns a copy. The source remains usable.
The copy keeps the bounds and unified edge selection policies, and its
cylindrical seam records follow the body (ADR-0043).

`cq.Solid.makeCylinder(radius, height, pnt[, dir])` places a full cylinder
at the world-space vector `pnt`. Its height extends along the unit
direction of `dir`, which defaults to +Z. Calling the factory on a cylinder
value ends `unsupported_api`. `Workplane.cut` accepts this cylinder as a
tool and carries its seam placement when the direction is axial. The body
worker reports tight bounds for a selected factory cylinder (ADR-0039).
`cq.Solid.makeCone(radius1, radius2, height, pnt, dir)` places a full cone
along the supplied world direction and reports tight bounds when selected
as a standalone result. One radius may be zero to give a tip.
`Vector + Vector` and `Vector * number` produce frozen component-wise
copies, including the placement expression `pnt + dir * height` (ADR-0045).
Parallel edge selectors end `unsupported_api` if the unknown meridian
of a conical seam can change which edges the selector keeps (ADR-0020).
`Solid.fuse` joins one or four positional solid tools, and `Solid.cut`
subtracts one or two. Each returns a frozen solid or compound with tight bounds
when selected directly. The receiver and tools remain reusable. Their
cylindrical seam records carry through the Boolean for later Workplane
selection (ADR-0045).
`Solid.clean()` returns a frozen copy of a solid or compound with unified
edge selection on that body. The body bytes, topology, bounds policy and
seam records carry through cleanup. `Workplane(obj=solid)` uses that
selection for edges and blends on the supplied body. Translation, scaling
and rotation preserve the selection behavior. A new Boolean result uses
ordinary edge selection. Selectors and blends that require joined edge
fragments return `unsupported_api` (ADR-0046).
`cq.Wire.makePolygon(vertices)` snapshots a list of world-space vectors
at one Y coordinate. The simple XZ polygon must enclose area and repeat
its first vertex at the end. Invalid polygon data ends `runtime` at
construction. Other wire forms, including `Wire.makeHelix`, end
`unsupported_api`. A standalone wire adds nothing to a Workplane stack
and produces the existing non-solid `runtime` outcome when selected as
the program result (ADR-0047).
`cq.Solid.extrudeLinear(wire, [], displacement)` builds a solid in either
world Y direction from the wire's XZ plane. Winding preserves the region,
and the same wire can be extruded again. The inner-wire argument must be
an empty list. A zero or nonfinite displacement ends `runtime`. Other
directions, nonempty inner lists and taper end `unsupported_api`. Native
kernel refusals keep their details (ADR-0047).
`cq.Solid.makeBox(length, width, height, point)` extends from its lower
world corner along +X, +Y and +Z. Dimensions must be integers or floats,
finite and greater than `1e-7`. Both corners must be finite. Other forms,
including a supplied axis or a missing corner, end
`unsupported_api` (ADR-0047).
A `union` of disjoint solids, or a `cut` that splits its base,
leaves a compound: the one solid `fuse` or `cut` returns, with an outer shell
per piece. Later calls act on it as on any solid (ADR-0016). A `union` on a chain
holding no solid is its operand's solid where it stands, on the caller's
plane; a `cut` there ends `runtime`, both as in CadQuery. Inside the worker
a module exposing its CadQuery names is installed as `sys.modules["cadquery"]`,
so `import cadquery as cq` runs, and
`show_object` is bound in the program's namespace; under `arris` neither
exists. A call outside the subset raises `UnsupportedApi` naming it as the
census writes it (`cq.Sketch`, `Workplane.text`, `cq.occ_impl` for
`import cadquery.occ_impl`), via `__getattr__`, never `AttributeError`; a
name with a leading underscore is Python's and stays `AttributeError`
(ADR-0007). A `Workplane` is a frozen value holding its plane, its
**stack** of objects and its parent.
The `YZ` plane maps local x, y and normal to world +y, +z and +x, the `XZ`
plane to world +x, +z and -y, the `ZX` plane to world +z, +x and +y;
offsets, sketches and extrusion use that directed frame, as CadQuery does.
`origin=`, three numbers, is a world point: the named plane's origin moves
there and its axes stay; a `transformed` offset is then local to it. `circle` on an empty stack is centred on
the plane's origin, and on a stack holding only a `moveTo` point on that
point, in the plane's axes. A second `circle` on a stack holding one circle is
concentric with it, and the two make a ring for `extrude` or `revolve`, the
larger outside (CadQuery's `eachpoint` over the first wire's centre, both wires
pending); radii of one size or a zero radius, and any other stack, end
`unsupported_api`.
`box(length, width, height, *, centered=True)` uses the drawing plane's
origin, including after `center`, or a lone `moveTo` point. A scalar
`centered` flag applies to all three axes. A tuple gives one boolean per
local x, y and normal in that order. Each true flag centres its dimension
on the point. Each false flag starts that dimension at the point and
extends it along the positive local axis. The result fuses with stock further
up the chain. A malformed flag or a stack holding a drawn path, sketch,
solid, stack of points, or selected faces or edges ends `unsupported_api`.
[ADR-0038](adr/0038-cq-box-centering-uses-the-local-workplane-axes.md)

`cylinder(height, radius)` is centred on the origin or a lone `moveTo`
point. It extends `height / 2` in either direction along the plane's normal
(CadQuery's `centered=True`) and fuses with a solid further up the chain.
A drawn path, a sketch, a
pending circle, a solid or a compound on the stack ends `unsupported_api`
(CadQuery centres it on the object's `Center()`, not modelled). A height
not positive or a negative radius ends `runtime`, as CadQuery raises
`Standard_ConstructionError`. `cylinder(h, 0)` ends `runtime` by design:
CadQuery builds a zero-volume shape its own checker rejects (`invalid`),
and `cq` builds nothing, so the row is `by_design` on this anchor.
`sphere(radius)` is centred as `cylinder` is, its poles on the plane's
normal through the centre (CadQuery's `direct=(0, 0, 1)` in plane axes),
and fused with a solid further up the chain. arris has no sphere
primitive: `cq` revolves a half disc, an arc from pole to pole closed by
the diameter, a full turn about that normal, one spherical face. A drawn
path, a closed outline, a pending circle, a solid or a compound on the
stack ends `unsupported_api` (CadQuery centres it on the object's
`Center()`, not modelled). A negative radius ends `runtime`, as CadQuery
raises `Standard_ConstructionError`; `sphere(0)` ends `runtime` by design,
as `cylinder(h, 0)` does: CadQuery builds a zero-volume shape its checker
rejects, and the row is `by_design` on this anchor.
`faces(selector)` keeps the faces of the solid on the stack as
CadQuery's `DirectionMinMaxSelector` does (ADR-0017): by centre of mass along
the axis, greedy clusters of `1e-4`, `>` the last and `<` the first. A planar
face normal to the axis is ranked by its exact plane offset. Other face keys
come from arris's surface centroid quadrature. Faces of one surface and sense
that share edges transitively rank as one unified face, by their area-weighted
centre. Its key has a half-width of 1e-12 times the square root of its area.
Edges inside a unified face are excluded from `edges()`, `fillet()` and
`chamfer()`. An edge selection or blend that depends on joining boundary
fragments ends `unsupported_api`. Cone faces with different reference
circles share a surface when their axes, opening angles and reconstructed apices agree within the
model's tolerances. A second selector ranks only the unified faces already kept.
A half torus cut across its seam can retain two quarter faces in CadQuery.
`cq` currently groups them (`regression/cq-workplane-on-a-cut-torus-crossing-its-seam`).
A selection whose membership
can change within the quadrature's error bound ends `unsupported_api`
(ADR-0022 rule 1). `workplane()` on
one planar face is that face's plane (x `(0, 0, 1)` crossed with the normal,
the parent origin projected onto it) and keeps the solid in the chain; on
several planar faces with a common outward normal it is their area-weighted
plane when every face order passes CadQuery's co-planar test (ADR-0022 rule 3).
Mixed planar and curved faces, distinct curved faces or planar faces that fail
the co-planar test whichever comes first end `runtime` with CadQuery's
`ValueError`. The test uses the normals and the signed separation of the
faces' centres. Order-dependent or uncertain planar selections end
`unsupported_api`. A unified cylinder, cone, sphere or torus face places
the plane through its centre of mass, oriented by the outward normal at
the centre's foot on the untrimmed surface (ADR-0022 rule 4). The parent
origin projects onto that plane. A singular foot ends `runtime`. An unstable
foot or an unsupported surface ends `unsupported_api`. If the normal is
almost vertical, the frame projects global +x onto the plane to set its
local x axis. `workplane(offset=)`
on faces moves the plane along its normal, as on a solid. `faces` on a stack
whose objects have no faces (an empty stack, a `moveTo` point, a drawn path, a
sketch) is `runtime` with CadQuery's `ValueError`, even where the chain holds a
solid; on a compound, the faces of every piece are candidates.
`hole(diameter)` cuts CadQuery's cylinder from the chain's solid: it starts at
the plane's origin on an empty stack, at a lone `moveTo` point on the plane, or
at the centre of mass of a solid on the stack; it runs against the plane's normal
for the diagonal of the solid's box (`cutEach` of `largestDimension()`), so it
bores what lies below the plane and leaves what lies above. A zero diameter
cuts nothing, a negative one is `runtime`, and selected faces and a drawn path
or sketch on the stack are `unsupported_api` (CadQuery bores at their centres) and a hole that leaves
nothing is the kernel's refusal (CadQuery's checker cannot measure its empty
result, an oracle `crash` row). A `depth=` keyword sets the bore's length.
On a point stack from `pushPoints`, `rarray` or `polarArray`, bores start at
each point and cut in one operation. `cboreHole` and `cskHole` pass the bore
and its wider piece as separate tools in that cut (ADR-0018, ADR-0019).
`polygon(nSides, diameter)` is a pending closed sketch centred as `circle`
is (the origin of an empty stack or a lone `moveTo` point): `nSides`
vertices on the circle of `diameter`, the first on the plane's +x, the
others counterclockwise, each offset from the centre computed by
CadQuery's own expression in its order (`radius * cos(2.0 * pi / nSides *
i)`), so it carries its bits on the same libm, as `transformed`'s turn does. CadQuery's closing vertex,
the first repeated, is left to the kernel's closed loop; a negative
diameter turns it by π, as CadQuery's does. A drawn path, a closed outline,
a pending circle, a solid or a compound on the stack ends `unsupported_api`,
as `circle`'s does (CadQuery centres a polygon on the object's `Center()`,
not modelled); its keywords (`forConstruction`, `circumscribed`) are
outside the subset. `nSides` of 0 and a float raise CadQuery's own
`ZeroDivisionError` and `TypeError`; fewer than three sides and a zero
diameter end `runtime` (`ValueError`), as CadQuery raises `StdFail_NotDone`.
`polygon(2, d)` ends `runtime` too, where CadQuery extrudes the wire out and
back along one diameter into a zero-volume solid its checker passes: a
`cq_bug` row, since the form is admitted (ADR-0012), held by the strict
`xfail` `regression/cq-polygon-two-sides`.
`extrude(distance, both=True)` grows the pending sketch `distance` to each
side of its plane: CadQuery's `_extrude` fuses the sweep of `distance` with
that of `-distance` and `clean()` merges the side faces, which is arris's one
`Sketch.extrude(distance, both=True)` prism of height `2 * |distance|` (the
same volume, centroid and bounds on the oracle, `ok-extrude-both-*`, and the
same faces for a polygon profile, while a full circle's glued halves leave the
oracle one face more, 4 against 3: face counts are carried, never judged,
ADR-0005); a negative distance is the same prism, `both=False` is
plain `extrude`. A zero distance, `both` or not, ends `runtime`
(`ValueError`), where CadQuery raises `Standard_ConstructionError`; `both` on
a stack with no pending sketch is `No pending wires present` on both sides.
`extrude(d, True)` (CadQuery's second positional argument is `combine`)
and the `combine=`, `clean=` and `until=` keywords end `unsupported_api`.

`extrude(distance, taper=angle)` drafts a single pending circle or rectangle
and fuses it with the nearest stock. For a nonzero angle in degrees strictly
between −90 and 90, the signed distance is a slant length. With the angle
converted to radians, the axial cap offset is `distance * cos(angle)`.
The inset per side is `abs(distance) * sin(angle)`. A negative inset
expands the profile and rounds a rectangle's corners. Edge selection
uses the boundaries of unified faces on the rounded draft (ADR-0027).
An inward draft can end at an apex or ridge. A point selection placing
one circle or rectangle works with nonzero taper.
Angles outside the open interval, nonfinite inputs and unverified profile
contexts end `unsupported_api`. Inner wires, zero slant length and a
nonpositive circle radius end `runtime`. Zero taper uses the straight
sweep. The subset declares `taper=` and `both=` independently and refuses
a call giving both (ADR-0027).

`sketch()` on an empty stack returns a mutable sketch attached to a new
workplane on the same plane. `push` replaces its plane-local selection
and `reset` clears it. Each `circle` or `rect` places a region at each
selected point, or at the origin for an empty selection. `segment` and
`arc` draw free edges in plane coordinates. An implicit start continues
from the last end, and `close` draws a line back to the first start.
`arc` with collinear points ends `runtime` at the drawing call.
`assemble` orders and reverses the edges as needed to form one closed
loop using exact endpoint equality. It retains those edges and places
the region at every selected point, or at the origin for an empty selection.
Assembly requires one closed loop and otherwise ends `runtime`. `face(tool)` places
a snapshot of another sketch's section in plane-local coordinates, including
its holes. Its workplane frame and later edits have no effect. An empty
tool ends `runtime` and an argument other than a sketch ends
`unsupported_api`. For `circle`, `rect` and `face`, the mode adds
(`a`), subtracts (`s`) or intersects (`i`) the current section with the
union of that call's placements. `finalize()` returns the workplane with
the live sketch on its stack. `extrude(d)` combines the prisms in drawing
order along the signed normal and fuses the result with the chain's solid
when present. Subtraction and intersection require a section at the drawing
call. Their tools extend beyond both caps, and each intersection placement
acts on the section as it was before the call. An empty section ends
`runtime` at extrusion. The `both=`
keyword, `cutBlind`, `revolve` and bores on a sketch end `unsupported_api`
(ADR-0023).

`center(x, y)` moves the workplane origin in its own axes and leaves one
point at that origin. The chain's solid and pending closed profiles keep
their placements. Later drawing and drilling use the shifted coordinates
(ADR-0024 §C). Extrusion and cutting can consume carried profiles directly.
Drawing after a centre shift allows disjoint circles across the shift.
Other mixed sets and revolutions of multiple carried wires end
`unsupported_api`.

`cutThruAll()` looks up the chain's nearest solid, including a compound,
and cuts pending circles, rectangles, slots, polygons or closed paths along each
profile plane's normal. Circles, rectangles and slots can be placed at points.
Sweeps extend past the projected stock bounds at both ends, including
from planes outside the stock. A through cut preserves its profile's
alignment across a distant normal offset and measures the sweep's span
from the stock when projected bounds lose precision. A miss leaves the
stock intact. An overhanging tool removes only its intersection with the
stock. All tools are cut in one call. Missing stock, missing wires,
concentric circular rings and nested sections with rectangles end
`runtime`. A finalized sketch or a keyword form ends `unsupported_api`
(ADR-0024 §A).

A `rect(xLen, yLen)` draws a centred rectangle using absolute dimensions.
It uses the origin, a `moveTo` or `center` point, or each in-plane point
of an array. At a polar point it uses that point's rotation. Extruding an
array fuses its sweeps as a group. A strictly nested concentric pair with
at least one rectangle forms a section with a hole for extrusion,
revolution and blind cutting. A zero dimension leaves a wire the kernel
refuses when consumed (ADR-0024 §B and §D).

`slot2D(length, diameter, angle)` uses the same point placements. Its angle
in degrees adds to the rotation of a polar point. Each slot is swept on its
own for extrusion, blind cutting or through-cutting. Touching or overlapping
slots at points, points off the drawing plane, slots drawn on pending wires,
negative dimensions and slot revolutions with stock end `unsupported_api`. With nonnegative
dimensions, equal dimensions or zero diameter end `runtime`. The kernel
refuses a nonnegative length shorter than a positive diameter (ADR-0024 §E
and its slot amendment).

A `polyline` of fewer than two points ends `unsupported_api`. A lone pen
point on the stack comes from `moveTo`.
A `polyline` after a lone `moveTo` point is `polyline` alone: it starts at its
first point and the `moveTo` point, no pending wire, is dropped (read on the
oracle: `ok-polyline-after-moveto-*`). After a drawn path or a polyline
CadQuery joins the edges into an invalid part, so the call stays
`unsupported_api` on a pending wire.
A pending path is its start and its segments, each a line to a point or a
circular arc to a point through a middle one. `threePointArc(point1,
point2)` goes on from where `lineTo` would (the path's end, a `moveTo`
point, the plane's origin on an empty stack) through `point1` to `point2`,
each two numbers in plane coordinates. Like `lineTo`, it ends `runtime`
after a closed outline, a pending circle, a solid or a compound, where
CadQuery's `_findFromPoint` raises. Three points on one line (two that
coincide, or an arc that ends on its own start) reach the kernel, which
refuses the profile (`arris_refusal`, its words verbatim); CadQuery raises
at the call (`runtime`), and the rule classes the pair as agreeing. No
check in `cq` mirrors Open CASCADE's threshold, read on the oracle as an
angle between the two chords of 1.4e-8 to 2e-8, the same at chords of
0.002, 2 and 2000; the kernel refuses that band and a wider one, so an arc
Open CASCADE builds nearly flat is an `arris_refusal` row. `close` makes
the loop with `Loop.path`: a line back to the start, unless the last
segment, a line or an arc, ends within CadQuery's 1e-6 of it, when it
ends on the start.

`mirrorY()` reflects one open half outline across the active plane's
local y axis and joins the two halves into a closed profile (ADR-0028).
Lines and circular arcs retain their kinds. On-axis terminal line runs
are omitted from the boundary, and straight edges across the axis are
joined for extrusion and edge selection. Horizontal end segments can
join across a reflected endpoint gap of at most 1e-7 drawing units.
With two unjoined pairs the call raises the oracle's open-wire error.
A single joined pair, a curved or sloped end that would need snapping,
carried wires and other stack contexts raise `UnsupportedApi`. The profile
feeds the existing straight sweeps and revolution, and the source branch
keeps its path. Lofting through the mirrored profile raises
`UnsupportedApi` because the oracle loft uses the unsimplified wire.

`workplane(offset=d)` keeps the axes and empties the stack: on an empty
stack its origin is the old one moved `d` along the normal; on a stack
holding one solid it is the old origin projected onto the plane through
the solid's centroid (a compound's: all its pieces'), then moved `d`
(CadQuery's `ProjectedOrigin`). When the stack holds a single closed disc,
rectangle, polygon or path, `workplane` offsets the active plane along its
normal, including the frame inherited from a face. Both `workplane` and
`transformed` carry that section at its drawing position and append it to
the earlier sections in drawing order. Each branch has its own tuple of
sections. Slots, nested profiles, multiple wires on the visible stack and
open paths raise `unsupported_api` on either plane change.

`extrude` and `cutBlind` accept one section carried across a plane change
when its normal agrees with the active plane's. Nonzero taper uses this
context for circles and rectangles. `cutThruAll` uses the
section's normal even if the active plane is tilted. `revolve` reads its
axis in the active plane's coordinates and requires it to lie in the
section's drawing plane. These calls consume the sections on the result
while preserving the source branch. With multiple sections carried across
plane changes, these calls raise `unsupported_api` (ADR-0026).

`loft()` takes two closed sections in drawing order at their original
placements. It matches the starts of coaxial circles with the same normal
and pairs the vertices of straight-sided sections of equal edge counts.
It builds a smooth solid, fuses it with the nearest stock by default and
consumes the sections on the result. `loft(combine=False)` puts the loft
alone on the stack. Both forms keep the active frame and the original
workplane branch. With zero sections or one section it raises CadQuery's
`ValueError`. With more than two sections, nested wires, unverified section
combinations or more than 48 nonplanar side faces from polygons it raises
`UnsupportedApi` (ADR-0026).

`cq.subset()` exposes the subset as frozen `Subset` data (ADR-0012): the
`CensusForm` declarations the decorators themselves enforce, the admitted
selectors, and end forms (`r = …`, `result = …` and
`show_object(…)`, which includes the census's `show_object(result)`
family for a positional argument that is a variable name).
`Subset.admits(form)` matches counts, keyword names and literal kinds.
`CensusForm.required_keywords` names keywords required by the declaration.
The named-plane and solid-backed constructors use separate declarations
(ADR-0042).
A `name`, `expr` or `call` may
supply any runtime kind; starred arguments are outside. Values and stack
context are unproved: static membership does not predict successful
execution. A context that returns `unsupported_api` against oracle `ok`
or `invalid` counts as `cq_bug`, including for in-subset programs.
ADR-0025 permits `by_design` for differences confined to vertex-blend
corner patches. These
metadata exports belong to the caller's `arris_gym.cq`; the program-facing
module exposes `UnsupportedApi`, `Vector`, `BoundBox`, `Plane`, `Wire`,
`Solid` and `Workplane`.
The metadata uses
frozen standard-library dataclasses to keep `cq`'s import boundary.

## The reward

SEED.md §7.1 is the definition:

```
status ∈ {syntax, runtime, unsupported_api, timeout, crash} → -1.0
status = arris_refusal(kind)                                → -0.5
status = checker_fail                                       → -0.3
valid body                                                  →  0.1 + 0.9·S
S = 0.6·IoU + 0.15·surface + 0.15·measures + 0.10·topology
```

`score(result, target)` gives a failure status the table's reward with no
kernel call. A valid body is scored in a **score worker** (§The sandbox),
which reads both bodies into one fresh model like any other kernel call on a
body a program made: a kernel crash in scoring costs a status, not the run.
When scoring fails the `Score`'s status is `runtime` (the kernel's words,
verbatim: a target it cannot read, say), `timeout` or `crash`, and its reward
−1.0, so a scorer that fails never pays. Weights, τ and N live in a frozen
`RewardConfig`. Each `Score` records its config's version. Changes to the
scoring calculation or its configuration bump that version. Kernel and
NumPy pins are tracked in `versions`. Changes to the program dialect can
change the execution result passed to the same scorer (ADR-0021).

**The field's metrics sit beside ours** under `s.field` (`FieldMetrics`,
`reward/_field.py`), computed in the score worker as BenchCAD's own scorer
computes them (`benchcad_core/scoring/iou.py` and
`Vision2Code/scoring/composite_metrics.py` at `77fd16a8`, with trimesh
4.12.2's voxeliser reimplemented on numpy), so numbers compare with published
ones; they never move the reward. Each body is tessellated at an absolute
chord of 0.05, normalised to its own mesh's box (centre 0.5, longest side 1),
subdivided until no edge passes half a voxel, every vertex rounded to its
voxel, the shell's holes filled (faces-only connectivity) and the occupied box
centred in 68³: `voxel_iou_64` counts both grids. `chamfer_x1000` is the mean
squared nearest distance both ways between 2,048 surface samples per
normalised body, ×1000. Theirs are unseeded; ours come from `PCG64(seed)`, so
a body against itself is exactly 1 and 0. Both are scale-blind: a cube
against its double is `voxel_iou_64` 1 where our IoU is 1/8. Theirs and ours
never share a name. Against BenchCAD's scorer itself on ten pairs the field
agrees within 0.04 on the voxel IoU and 2.0 + 10% on the Chamfer, whose floor
(their independent sampling against our shared seed) is the larger part
(ADR-0010).

**`invalidity_rate(scores)`** is the corpus aggregate beside it: the share of
all rows whose status is not `ok`, failures and scoring failures counted,
none dropped; no rows raise, since a rate over nothing has no value.

**The IoU has two routes** (ADR-0008, `reward/_iou.py`). The **exact route**
asks the kernel's `interference` under a step budget, 10⁷ by default: `apart`
or `touching` is 0, both containment flags is 1, one flag is the smaller volume
over the larger, otherwise `v∩ / (vA + vB − v∩)`. Any `ArrisError`, the spent budget's
`Interrupted` included, sends the pair to the **sampled route**: one PCG64
point in each of k³ equal cells of the box holding both bodies (k³ ≤ N,
10,648 by default), classed by a winding number on each body's mesh at 1/200
of its own diagonal. A step count decides the route, so it is the same on
every machine; the score names the route. On the C1 slice the exact route
answers 1,645 of 1,800 pairs by construction, the 155 others a cone face
against a cone face, and the sampled route's RMSE against it is 0.009. The
seed's near-surface points feed only `surface`, never the IoU.

**The surface term is exp(−d/τ)** (ADR-0009, `reward/_surface.py`). Each body
draws N/2 surface samples (5,324) by area on its mesh at the IoU's chord, from
a fresh `PCG64(seed)`, so bodies that mesh alike draw the same samples and
score exactly 1. d is the mean of the two one-way mean nearest-sample
distances, over the target's diagonal. Two samplings of one surface sit at a
d of at most 0.0083 on the slice, the noise floor a part built two ways
meets; τ is 0.05, six times it. `exp` is a fixed polynomial with `ldexp`.

**The measures and topology terms** (ADR-0009, `reward/_measures.py`,
`reward/_topology.py`). `measures` is the mean of four min/max ratios: volume,
area, 1 − the centroid gap over the target's diagonal, and the sorted
principal moments about the centroid (fixed Jacobi sweeps). `topology` blends
the overlap Σmin/Σmax of the faces-per-kind counts with 1/(1+|Δgenus|) by a
weight, so a round hole and a faceted one differ.

**The reward** (`reward/_config.py`, `reward/_score.py`). `RewardConfig`
(version 1) holds the weights 0.6/0.15/0.15/0.10 (refused unless they sum to
1), τ 0.05, N 10,648, the seed, `iou_budget` 10⁷, the chord 1/200 and the
topology weight ½. `Score` is a frozen record whose constructor enforces the
table: a failure status carries exactly −1.0, −0.5 or −0.3 and no terms, an
`ok` one carries four terms in [0, 1] and a reward in [0.1, 1]; the table is a
`match` on `Status` ending in `assert_never`. Four terms of 1 give exactly 1.0.

## Determinism

With the same dependency pins and limits, successful runs are intended
to reproduce the same body bytes, IDs and score. The cross-architecture
measurements below give the tested scope.

- Reconstruction descriptions use versioned compact UTF-8 JSON with fixed
  key and array order. Finite binary64 fields use shortest round-tripping
  decimals that preserve signed zero. Face records sort by kind and
  parameter bits and keep the fresh readback's traversal order on exact
  ties. Nonfinite data is refused. Repeating the same frozen input in
  fresh workers must preserve description bytes. The encoding makes no
  equivalence claim for different build histories
  ([ADR-0060](adr/0060-preserve-binary64-reconstruction-parameters.md)).
- The [reconstruction grade digest](../tests/fixtures/reconstruction/README.md#grade-verification)
  hashes compact UTF-8 JSON rows in frozen attempt order with sorted keys
  and one LF per row. Both executions retain their versions in the table.
  The digest omits only the arris-gym version from each side (ADR-0011).
  Grading version 4 decodes defining coordinates as exact dyadics for
  clearance tests and local witness calculations. Plate proofs use
  sorted world-space bore centers and radii with signed zeros equal.
- The [CAD-Recode reference replay](reports/cadrecode-validation-references.md)
  regenerates each cloud from its frozen mesh and per-stem PCG64 seed.
  At a 10 s target deadline, the local run and both CI architectures
  reproduce the same 968 canonical rows and summary. The capture manifest
  binds each STEP, mesh and cloud to its uncompressed SHA-256.
- CAD-Recode prediction capture pins the assets, prompt, greedy decoding,
  seed, precision and CUDA environment. Cross-architecture scoring uses
  the frozen response and program bytes from that capture. The
  [model rescoring replay](reports/cadrecode-validation-model-rescoring.md)
  reproduces all 968 canonical rows and the summary on x86-64 and
  aarch64 with zero timeouts at the limits in ADR-0055.
- The CAD-Recode mesh grade uses digests of the two frozen mesh payloads
  and records the metric recipe and its dependency versions. The Chamfer
  draws use independent per-stem, per-side PCG64 seeds and the distance
  reduction follows a fixed order (ADR-0053). Mesh IoU reduces the returned
  Boolean triangles to exact signed volumes, then rounds the ratio once
  (ADR-0054).
- A Cadrille validation cloud uses a separate per-stem PCG64 seed and
  fixed float64 distances to select 256 XYZ rows from 8,192 area-weighted
  candidates. Candidate zero starts the selection and the lowest unused
  index wins ties. The recipe encodes the resulting selection order as
  little-endian float32. [ADR-0058](adr/0058-freeze-cadrille-clouds-and-grade-in-the-reference-frame.md)
- **Body bytes depend on the model's history** (ADR-0001), and a fresh model
  reproduces them exactly: across processes, under different `PYTHONHASHSEED`,
  with `write_step` likewise. So the body's digest is the SHA-256 of the
  worker's `write_body` bytes.
- **Those bytes are not stable across a round trip.** `read_body` renumbers
  ids, so `write_body` after it gives other bytes (once: a second trip changes
  nothing), while measures keep their bits. A digest is never taken from a
  body that has been read back.
- **On a score's path, `numpy` keeps to operations IEEE 754 rounds exactly or
  that do not round**: elementwise `+ − × ÷`, `sqrt`, comparisons, `min`,
  `max`, `sort`, `count_nonzero` and `PCG64` draws. Sums go through
  `math.fsum`, which is exactly rounded and so independent of order.
- **Outside that set**: `@`, `np.dot` and `np.linalg.*` follow the BLAS build;
  `np.exp`, `np.sin` and friends follow the CPU's SIMD dispatch; `math.exp`
  follows the platform's libm, as do `math.pow`, `math.log*`, `math.hypot`,
  `math.atan2` and `**` of any kind. So `exp(−d/τ)` and the principal moments'
  eigenvalues are written in `reward/` from the exact operations alone (a
  fixed polynomial, fixed Jacobi sweeps). A transcendental whose result only
  feeds a threshold, as a winding number's does, is allowed. The gate
(`tools/check_layers.py`) refuses the listed operations in `reward/`.
- **Reported, not hidden**: a `timeout` is the one status a slower machine can
  change. The score's IoU route is decided by the kernel's `budget`, a step
  count the same everywhere (ADR-0008), so scoring has no wall-clock switch.
  ⚠ OPEN: whether a program's own run can be given such a work limit, leaving
  wall-clock as a backstop.

The execution digest hashes the results in program order. It includes the
statuses, messages, refusal data, body digests, measures as hex floats,
and arris and NumPy versions. `dump_text` also prints the arris-gym version.
Wall-clock time is excluded from both. The re-scored and fidelity tables
have their own digests and order rows by name.

**Measured.** On arris 0.10.0 the re-scored table's digest (§The re-scored
table) matches on three machines: AMD Ryzen 9 7950X and AMD EPYC 7763
(x86-64), ARM Neoverse-N2 (aarch64), glibc 2.39 to 2.43.
So `Workplane.rotated`'s libm did not move body
bytes on the slice. The digest moves with any version it covers: a new
`arris` or `numpy` version, or the reward's, changes it (arris-gym's own
version is recorded in each row but not hashed, ADR-0011), and the
committed `rescore.json` is recommitted in a `fixtures:` commit with it.

The C2 fidelity workflow runs an oracle replay for each corpus on x86-64
and aarch64 (§The oracle). Each job validates the full
`FidelityTable`, including its measure deltas and refusals, and compares its
canonical digest with the committed table. It also compares the uncompressed
oracle rows and the reach and arris reports with their committed contents,
and checks the C2 reach and classification requirements and zero timeouts.
The job uploads the reports and machine details before these checks. The
corpus replays run outside the offline gate. To check a downloaded artifact
directory, run `uv run --locked python tools/check_fidelity_replay.py --corpus
CORPUS --replay-dir DIR`. The workflow uses the same command.

[Run 45990557026](https://github.com/arris-labs/arris-gym/actions/runs/45990557026) matched
both committed fidelity digests on x86-64 and aarch64 with zero timeouts.
The [BenchCAD](../tests/fixtures/c2/benchcad/README.md) and
[CAD-Recode](../tests/fixtures/c2/cadrecode/README.md) READMEs record the
tested commit, replay commands and full digests.

The original Vision2Code pilot replay on x86-64 and aarch64 matched the
local Gym and comparison digests, comparison JSON and both rendered tables.
Each replay counted all 300 frozen predictions. Every Gym row ended at the
program stage, with zero timeouts. The four-record timing smoke exercised
the Gym scoring stage on both architectures.
[Baseline evidence](../tests/fixtures/benchcad-vision2code/baseline/README.md#ci-replay-evidence)
· [Timing evidence](../tests/fixtures/benchcad-vision2code/timing/README.md#ci-evidence)

The offline gate runs three fixed pytest groups. Each group writes its own
report, and the gate waits for all group outcomes. Oracle tests run in a
separate stage when the oracle environment is present. Both native CI
architectures reproduced the serial test outcomes in both orders and the
300-program rescore digest under the grouped gate (ADR-0056).
[Gate report](reports/split-gate.md#final-verification)

## The oracle

`tools/oracle/` is its own `uv` environment holding CadQuery and OCP. It takes
a program, runs it on Open CASCADE out of process, and reports JSON: status, the
message verbatim, volume, area, centroid, bounds, face and solid counts, the
STEP hash and its versions. Library code never imports it
(`tools/check_layers.py`); `fidelity/` reads its reports. It pins BenchCAD's
own `cadquery==2.3.0` and `cadquery-ocp==7.9.3.0`, so the comparison is with
the kernel the benchmark's numbers came from. Those need `numpy<2`, one more
reason it cannot share an environment with the library. It also holds
BenchCAD's locked `trimesh` and `scipy` for `tools/oracle/benchcad_score.py`,
which runs BenchCAD's own scorer on the field metrics' pairs (ADR-0010).

The Vision2Code pilot calls the pinned BenchCAD export, voxel IoU,
four-view, prompt and extraction helpers in disposable jobs using the same
oracle environment. Export gets the extracted program and private writable
scratch. Scoring gets the exported candidate and the frozen target as
read-only STEP inputs in a separate job. The one-shot model runs in its own
environment with the system and user text and the canonical render as its
inputs. The official record ID joins both grades to the same frozen STEP
and extracted program (ADR-0032).

The oracle worker selects the last `show_object` argument, else module-level
`result`, else module-level `r`, by presence even when invalid, exactly as
the `cq` program worker does (ADR-0015).

A program runs on the oracle in an **oracle worker** (ADR-0004): a program
worker forked and isolated as any other, which then execs the oracle's
interpreter on `tools/oracle/worker.py` and keeps every limit across the exec.
Its reach is the oracle environment's prefixes and its interpreter's shared
libraries, its memory limit 1.5 GiB (the import of cadquery and OCP maps
875 MiB), and Open CASCADE's thread pool is held to one thread so a boolean
runs within `RLIMIT_NPROC`. Started fresh, a program pays about 1.5 s of
start-up. `tools/oracle_run.py` builds the exec spec and sends the job; the
frame comes back on the result pipe and is trusted no more than any worker's.

A corpus runs on **oracle zygotes** (ADR-0013). An oracle zygote is an oracle
worker exec'd with `--zygote` and a **channel**, a fifth descriptor that an
exec job may carry across the exec. It imports CadQuery once, builds nothing,
and serves one program at a time. Each job is a deadline and the four
descriptors of a library job (status, result, stderr, the text's memfd). It
forks a child that runs the program as a fresh worker would, inheriting every
limit, and is that child's warden: a `SIGKILL` at the deadline, then a sweep
of the PID namespace it is PID 1 of (`kill(-1)` and reaping until nothing is
left). Only then does it write the warden's record. A program starts in about
18 ms. `OracleZygote` is one zygote's handle, and `run_many` keeps
`workers` of them, replacing any that dies or nears its 600 s lifetime.
Oracle zygotes matched the fresh workers' report bytes for the
300-program slice.

`fidelity.parse_outcome` turns that outcome into an **oracle report**
(`OracleReport`: an `OracleStatus` of `ok`, `syntax`, `runtime`, `no_result`,
`invalid`, `timeout` or `crash`, the message verbatim, measures, STEP hash,
versions, and for `ok` the STEP text). It never raises: a frame that is
unparseable, claims a status only the caller decides, contradicts its status,
carries another program's SHA-256 or a STEP text whose recomputed hash is not
its `step_sha256` is a `crash`. `tools/oracle_run.py` runs a list of programs
and writes `oracle.jsonl` in submission order.

C2's cross-architecture fidelity comparison (ADR-0030) runs
`tools/cq_corpus.py --corpus CORPUS --replay-oracle-rows FILE` with the
corpus's committed oracle reports. Both architectures use the same
versions (including oracle Python 3.12.3), STEP hashes and full-precision
measures. Replay needs no oracle environment. Each selected stem requires
one answered report with the matching program SHA-256, family, revision
and licence. Distinct stems may share a hash. With `--slice FILE`, either
corpus can replay a selection with its full pinned report and verdict files.
The tool applies verdicts to the selected stems.

For live comparison, `--oracle-rows FILE` probes the local oracle's versions,
reuses matching reports by program SHA-256 and runs the oracle for the
remaining programs. The two options are mutually exclusive.

The STEP text (`step_text` in the frame, `OracleReport.step`) is what the
re-scored table reads as a target (ADR-0011). The worker blanks
`FILE_NAME`'s timestamp and the translator's per-process counter.
`step_sha256` hashes the data section, from `DATA;` on. Each live run can
produce different data bytes as described below. `OracleReport.digest()`
and `oracle.jsonl` carry the hash in place of the text.

CAD-Recode reference capture runs each selected validation program once in
an oracle zygote child. The child exports the blanked STEP and then meshes
every solid of the same world-space shape, with one outcome per operation.
The mesh keeps face and triangle counts, per-solid face meshes, and
triangle winding for world-space normals. The caller validates STEP hashes
and mesh completeness independently. An export that differs from the C2
DATA hash goes into quarantine, and the capture retains its mesh outcome.
Both outcomes travel in one worker reply. If the worker dies or times out
before replying, both payloads are unavailable.
[Capture commands](../tools/oracle/README.md#cad-recode-reference-capture)

The original CAD-Recode decoder runs in its own locked CUDA environment.
It loads the pinned safetensors checkpoint and tokenizer, accepts the
verified cloud bytes and returns text. Execution of that text belongs to
isolated program workers (ADRs 0001–0004).

The CAD-Recode prediction mesh worker runs the extracted program bytes in
an oracle zygote child. It checks shapes that contain solids with Open
CASCADE's B-Rep checker and records the complete attributed tessellation
at the same settings as reference capture. A shape that fails the checker
can still yield mesh evidence. A failed tessellation keeps the completed
program outcome. The caller verifies the frame's program hash and solid,
face and triangle counts before freezing the mesh.
[Prediction mesh commands](../tests/fixtures/cadrecode-model/README.md#prediction-mesh-capture)

Cadrille uses the same worker for both checkpoints. Its mesh manifest
binds each outcome to a checkpoint, validation stem and the hash of the
verified prediction record. It keeps oracle execution and tessellation
outcomes for extracted programs and capture statuses for records without
programs. A command interruption allows the active bounded job to finish
before the oracle channel closes.
[Cadrille mesh command](../tests/fixtures/cadrille/README.md#prediction-mesh-capture)

Two measurements **agree** when volume, area, centroid and bounds are each
inside the **agreement tolerance** (`fidelity/_agreement.py`, ADR-0005), set
from the calibration set `tests/fixtures/fidelity/agree-*`; face counts are
carried in the deltas and never judged.

**Fidelity** classifies each disagreement as `cq` bug, arris refusal (kind),
arris bug, Open CASCADE wrong (closed form or second oracle, arris ADR-0015),
or semantic difference by design (documented). `fidelity.compare(result,
report, verdict=None)` gives a **fidelity row** (`FidelityRow`): `agree`,
`disagree` with its **disagreement class**, or `unclassified`. The rule
(ADR-0006) classes what the two statuses settle. An arris refusal, crash or
checker failure, or a `runtime` where the oracle builds the part, has a
class, as does an `unsupported_api` against an `ok` or an `invalid` oracle shape (`cq_bug`: the subset
declared it does not run the form). Two ordinary failures agree. Two `ok`
sides agree when the solid counts match and all judged measures are inside
the agreement tolerance (ADR-0016). A count or measure gap, the oracle
failing alone and a timeout on either side are `unclassified` until a
**verdict** (a class and its evidence: a closed form, which `compare` checks,
a second oracle's record, **signed
solids**, a doc anchor for `by_design`, or a regression fixture) classes
them. For the GProp discrepancies in ADR-0023, and BenchCAD parts of planar,
cylindrical, conical and toroidal faces, the `ClosedForm` evidence carries
independently integrated measures of the oracle's boundary (ADR-0006).
`SignedSolids`, for `occt_wrong` alone, carries each solid's signed volume of
an `invalid` oracle shape where arris built an `ok` one. A solid turned
inside out has negative volume. `compare` checks the finite sum against
both measured volumes and requires one arris solid per positive oracle
solid (ADR-0006 and ADR-0016). A vertex blend's corner patch is each
kernel's own (ADR-0025), so a difference confined to it is `by_design`. A verdict may also
replace the rule's class, except the `arris_bug` of an arris crash or checker
failure. An unclassified row makes a cycle red. The arris
rows leave as a consumer report (arris ADR-0020).
`fidelity.fidelity_table(entries)` gathers rows under their program names,
each entry with its program's source and licence and each row with the
versions both sides ran under, into a **fidelity table**: sorted by name, counts over all programs (each
status, class and outcome with its zeros, timeouts named) and a digest that
input order does not move. `fidelity.arris_rows(table)` cuts the **arris
report** from it (`to_json`, `to_markdown`): a histogram of refusals by
kind, then by the kernel's message, and the arris bugs with their program
SHA-256 and regression fixture, under the licences and the arris, numpy and
oracle versions of all the table's rows. Its Markdown writes each kernel's,
program's or caller's string as a code span of its JSON literal, so no
backtick or line ending in a message breaks the document, and the JSON keeps
the string as it is.

`fidelity.reach_report(table, programs, subset)` joins a table with the static
reach of its corpus (`programs` are source records or census rows; their stems
must be exactly the table's names) into a frozen `ReachReport`: `programs`,
`in_subset`, `agree` (over all programs), `timed_out`, the in-subset rows by
outcome and by class, and `in_subset_cq_bug` and `in_subset_by_design` named,
so the fidelity target is two comparisons beside the reach. An unparsable
program is a row outside the subset. The corpus tool writes the table, the
arris report and the reach report to `--out-dir`, defaulting to
`tests/fixtures/c2/<corpus>/`. The outputs carry result rows and their
provenance. The C1 slice reaches 300/300
and all 300 agree on arris 0.12.0. The chained cylinder fuses now build the
100 `lobed_knob` parts that needed `arris_bug` verdicts on arris 0.11.1
(`tests/fixtures/c1/README.md`).

**The C2 closing tables** (`tests/fixtures/c2/<corpus>/`, the subset on arris
0.12.0, each figure over all programs) sit beside the baseline ADR-0014
set the target from (the C1 subset without verdicts). Both corpora reuse
the pinned oracle reports from the 0.11.1 replay.

| | BenchCAD `code_gen` | baseline | CAD-Recode validation | baseline |
|---|---|---|---|---|
| programs | 17,900 | 17,900 | 968 | 968 |
| reach | 15,656 (87.5%) | 1,871 | 968 (100%) | 0 |
| agree (all programs) | 12,791 (71.5%) | 980 | 893 (92.3%) | 968, both sides failing |
| `cq_bug` / `arris_refusal` / `arris_bug` (all) | 2,243 / 899 / 372 | 16,383 / 174 / 0 | 0 / 56 / 0 | 0 / 0 / 0 |
| `occt_wrong` (all, in the subset) | 1,593 | 0 | 19 | 0 |
| unclassified (all) | 0 | 363 | 0 | 0 |
| timeouts | 0 | 31 | 0 | 0 |
| in-subset `cq_bug` | 0 | 717 | 0 | 0 |
| in-subset `by_design` | 2 | 0 | 0 | 0 |

The baseline's 717 in-subset `cq_bug` rows were all `unsupported_api` where the
oracle builds the part. Rerunning them under `cq` (`tools/cq_diagnose.py`, no
oracle execution) recorded their messages verbatim in
`tests/fixtures/c2/benchcad/cq-bugs.json`: 319 refused `cq.Workplane('YZ')`,
285 `cq.Workplane('XZ')`, and 113 `circle` on a non-empty stack (all
`torus_link`, after `moveTo`). All three causes are lifted: in the re-run
table the 604 named-plane rows and 70 of the 113 agree, and 43 end
`arris_refusal` ("no closed form for +f6 (plane surface) against +v0
(point)"), a box whose face touches the torus at its seam vertex, where the
oracle builds two solids meeting at a point (BACKLOG Findings,
`torus-box-point-contact`). BenchCAD's 117 in-subset refusals are those 43,
68 `lobed_knob` programs outside the C1 slice (the coplanar-union refusal its
100 verdicts class `arris_bug`) and 6 `bucket` programs.

`cylinder` and `union` on a chain holding no solid took BenchCAD from 1,871 to
3,304 reached. Of the 1,433 newly reached programs the in-subset
`cq_bug` rows were the 64 `t_pipe_fitting` programs (`union` first on an empty
chain, lifted); all ended up `occt_wrong` with the 136 `u_bolt` and 125
`j_hook` programs, each by a closed form from how the part is built, arris
within 1e-10 of it and Open CASCADE 1e-9 to 1.5e-4 off. The 159 `cotter_pin`
programs are `arris_refusal` (two cylinders tangent along a line,
`regression/cq-tangent-cylinders`); BenchCAD's 631 in-subset refusals are
those, `pull_handle` 176, `wall_anchor` 81, `torus_link` 80, 68 `lobed_knob`,
`hinge` 61 and `bucket` 6. CAD-Recode went from 37 to 104 reached, 103 agreeing;
its crossing-cylinder stem `550` is `occt_wrong` by closed form.

`threePointArc` took BenchCAD from 3,304 to 3,667 reached and CAD-Recode not at
all (it writes none). Of the 363 newly reached programs, 295 agree
(`spline_hub` 177, `ratchet_sector` 61, `dog_bone` 57) and 68 are
`arris_refusal`: `rivet` 32 and `dome_cap` 36 revolve an arc whose circle
crosses the axis (`OpDegenerateError`, a spindle torus;
`regression/cq-spindle-torus-arc-from-axis` and `-to-axis`). The oracle rows
were the committed bytes, the digest unchanged; none of the 17,900 programs
writes a point of three numbers. BenchCAD's 699 in-subset refusals are the
earlier 631 and these 68.

`sphere` took BenchCAD from 3,667 to 4,011 reached and CAD-Recode not at all
(it writes none). Of the 344 newly reached programs, the 191 `capsule`
programs (a cylinder with a sphere of its radius on each end, tangent along
the rims) agree, and 153 `ball_knob` programs are `arris_refusal`: the stem's
end disc touches the sphere at its pole, which arris's `fuse` does not build
where Open CASCADE builds two solids meeting at a point (ADR-0016;
`regression/cq-sphere-pole-on-disc` and its three variants, by operand order
and by whether floating point puts the pole on the disc). The oracle rows
were the committed bytes, the digest unchanged. BenchCAD's 852 in-subset
refusals are the earlier 699 and these 153.

`polygon` took BenchCAD from 4,011 to 4,103 reached and CAD-Recode not at all
(it writes none). Exactly 92 rows changed, all `grease_nipple`, from `cq_bug`
(`unsupported_api`) to agree; every in-subset class count is unchanged. The oracle
rows were the committed bytes, the digest unchanged.

`extrude(both=)` and `polyline` after a lone `moveTo` point took BenchCAD from
4,103 to 4,345 reached and CAD-Recode not at all (it writes no `both=`). Of
the 242 newly reached programs, 117 `hex_key_organizer` agree and 125 are the
`u_bolt` (66) and `j_hook` (59) programs, which draw their hexagonal or
pentagonal nut under the box with `extrude(e, both=True)`: all `occt_wrong` by
the hook closed form, which gained the nut's prism, so `occt_wrong` is 450
(`u_bolt` 202, `j_hook` 184, `t_pipe_fitting` 64). Before `polyline` after a
`moveTo` was lifted, 86 of the 125 were `cq_bug` rows
(`Workplane.polyline on a pending wire`). In-subset `cq_bug` stays 0, the
refusals 852, and the oracle rows were the committed bytes, the digest
unchanged.

The face selectors (`faces(sel)` for `>X <X >Y <Y >Z <Z`, `workplane()` on
the faces kept) and `hole(diameter)` took BenchCAD from 4,345 to 5,295 reached
and CAD-Recode not at all (it writes no selector). Each of the 950 newly
reached programs writes one `.faces(sel).workplane()`, followed by `hole`,
`circle` or `polygon`; every selection keeps planar faces normal to the axis
(`tests/fixtures/selectors/`). 877 agree, among them the 105 `impeller`
programs once a second `circle` makes a ring with the first. 37
`bearing_retainer_cap` programs end `checker_fail` and 30 are refusals (28
`OpInternalError`, 2 `OpUnsupportedError`), from a `union` whose
operand touches the other's face from inside, the hole playing no part
(`regression/cq-union-cylinder-tangent-inside`, `-end-cylinders-tangent`,
`-arc-tangent-inside-cylinder`); the 37 are `arris_bug` by the checker. 5
`shaft_collar` programs agree in volume but arris's box is 5e-4 to 1e-3 wide
(it boxes a NURBS edge by its control hull), `arris_bug` by
`regression/cq-cross-hole-bounds`, where Open CASCADE's volume is off the
closed form too; one more `shaft_collar` program is a refusal. `arris_bug` is
142 (100 `lobed_knob`, 37 `bearing_retainer_cap`, 5 `shaft_collar`).
In-subset `cq_bug` stays 0, and the oracle rows were the committed bytes, the
digest unchanged. BenchCAD's 883 in-subset refusals by family: `pull_handle`
176 (`OpInternalError`), `cotter_pin` 159, `ball_knob` 153, `wall_anchor` 81,
`torus_link` 80, `lobed_knob` 68, `hinge` 61, `dome_cap` 36, `rivet` 32,
`bearing_retainer_cap` 30, `bucket` 6, `shaft_collar` 1.

`pushPoints`, `hole(diameter, depth=)`, `cboreHole`, `cskHole`, a second
`faces(sel)` on the faces a first kept and `circle` on a stack of points took
BenchCAD from 5,295 to 6,154 reached and CAD-Recode not at all (it writes none
of them; ADR-0018). Each bore is cut at every point in one `Solid.cut`, the
counterbore's and the countersink's pieces separate tools, because arris
refuses the cut of their fusion where its end is flush with the face
(`regression/arris-cut-fused-bore-tool-flush`). The 859 newly reached programs
are 661 `cq_bug` rows that now agree, 159 `hinge` refusals (a knuckle
cylinder tangent to the plate, `regression/cq-tangent-cylinder-and-box`) and
32 rows the oracle gets wrong: `manifold_block` 17 and `connecting_rod` 15,
`occt_wrong` by a closed form of volume, area, centroid and bounds
(`tools/cq_closed_forms.py` `part_measures`, boundary fluxes) to which arris
is within 3e-11 and Open CASCADE's cylinder-cylinder section is 2e-9 to
2e-6 off. `occt_wrong` is 482, in-subset refusals 1,042.

`rarray`, `polarArray` and `cutBlind` took BenchCAD from 6,154 to 6,565 reached
and CAD-Recode not at all (it writes none of them; ADR-0019). The 411 newly
reached programs: 95 more in-subset refusals (44 from the two fixtures of the
arrays' and blind cuts' contexts, 51 `dome_cap` whose revolve crosses its axis, a
spindle torus), 102 `occt_wrong` by closed form (77 flanged `t_pipe_fitting`
tees with a `polarArray` of bolt holes and 25 `bellows`, Open CASCADE's volume
off by up to 9.5e-5 and 2.2e-6 relative, `tools/cq_closed_forms.py`
`flanged_tee_measures` and `bellows_measures`, arris within the ADR-0005
constants) and the rest agreeing. `occt_wrong` is 584, in-subset refusals 1,137,
the table digest `45dc90b5…f475`, the oracle rows the committed bytes.

`edges`, `fillet`, `chamfer`, the selectors `|X |Y |Z` and `'>Z or <Z'`, the
seams a blend passes over and a finer estimate in `faces` took BenchCAD from
6,565 to 9,998 reached (3,433 programs) and CAD-Recode not at all (it writes
none of them; ADR-0020). The newly reached: 2,718 agree, 312 more in-subset
refusals (a blend next to a boolean's edges, a radius at its limit, the arris
report lists them), 147 more `arris_bug` (126 `clevis_pin` and 19 `shaft_collar`
cross holes into a chamfered cylinder, arris's box 1e-3 to 5e-3 loose, each row
held to its fixture by `check_bounds_cause`, `regression/cq-cross-hole-bounds`;
one `shaft_collar` with two rim chamfers wider together than their face, arris's
own `OpInternalError` against an `invalid` oracle shape,
`regression/cq-chamfers-overlap-on-a-face`; one `spacer_ring`,
`regression/cq-chamfer-slot-bounds`), and 257 `occt_wrong` by closed form
(126 `double_simplex_sprocket` and 82 `sprocket`, where Open CASCADE's chamfer
of the tooth outline takes less than the mitre, 29 `pan_head_screw`, 16
chamfered `manifold_block`, 2 slotted `spacer_ring`, 1 `connecting_rod` and 1
`shaft_collar` whose three cuts are one cylinder,
`tools/cq_closed_forms.py`, arris within the ADR-0005 constants). In-subset
`cq_bug` goes 7 to 6 (`connecting_rod_000131_s20260507` runs since the finer estimate of step 7b), `occt_wrong` to 841, in-subset refusals to 1,449, unclassified
(all outside the subset) to 199, the table digest `6a6f857c…6414`; the oracle
rows are the committed bytes. The 31 oracle timeouts stay. On arris 0.11.1
(ADR-0021) both tables differ in `versions.arris` alone:
BenchCAD `5f33dade…0584`, CAD-Recode `e2bf586c…7308`.

Face keys from arris's surface properties and unified faces (ADR-0022)
clear BenchCAD's six remaining in-subset `cq_bug` rows. Each
`connecting_rod` now ranks the cylinder side as one face and places the
workplane on the box's planar face
(`regression/cq-workplane-on-a-cylinder-face-split-at-its-seam`). Two
agree and four are `occt_wrong` by `part_measures`
(`tools/cq_closed_forms.py`). The cross bore meets the ring's wall and the
oracle volumes differ from the closed forms by 2.1e-9 to 3.0e-6 relative.
Both corpora have zero in-subset `cq_bug` and zero unclassified rows in the
subset. Reach is unchanged. BenchCAD's table digest is `b6c94989…ac32`.
CAD-Recode reproduces its table byte for byte.

The 199 BenchCAD rows left unclassified were all outside the subset, and none
is now. 168 paired `unsupported_api` with an invalid oracle shape: ADR-0006's
amendment of 2026-11-21 classes them `cq_bug`, as an `unsupported_api` against
`ok` already is, since `unsupported_api` makes no claim about the program. 31
`double_simplex_sprocket` programs had timed out at the oracle's 30 s. A corpus
run's oracle deadline is now 240 s, the next multiple of 30 s above four times
the slowest program measured (57.3 s; ADR-0013's amendment of 2026-11-21), so
all 31 ran to an oracle `ok` and class `cq_bug` too. BenchCAD's table digest is
`45ee27a1…af7a` and its oracle rows differ from before in those 31 rows alone.
With the sketch forms admitted, the BenchCAD table and reach report
reproduce byte for byte at reach 9,998/17,900.

`cutThruAll`, `center`, `rect` and `slot2D` (ADR-0024) raise BenchCAD reach
to 14,150/17,900. Of the 4,152 newly reached programs, 3,315 agree and
837 disagree. The comparison rules class 258 of the latter. The 579
explicit verdicts are 404 `occt_wrong`, 71 `arris_refusal`, 102
`arris_bug` and two `by_design`, both vertex-blend corner patches
(ADR-0025). There are zero timeouts, in-subset `cq_bug` or unclassified
rows. The table digest is `cc8eb417…72fe`. The oracle rows and census
digest reproduce unchanged. The CAD-Recode table also reproduces byte
for byte at `fe2861b7…71cc`.

The arris 0.12.0 table has 961 more BenchCAD agreements at the same reach
and with byte-identical oracle rows. Its digest is `fccfdbea…1ce72`.
The chained cylinder fuses build on all
168 previously failing `lobed_knob` programs. The seam placement in
ADR-0020 admits 90 `rivet` builds that agree with their closed forms.
Counting outer shells under ADR-0016 resolves the count differences on
25 `torus_link` compounds. The baseline README lists every changed class.

`loft`, `extrude(taper=)` and `mirrorY` (ADR-0026 to ADR-0028) raise
BenchCAD reach to 15,326/17,900. The static deferral under ADR-0012 keeps
all 392 gear programs outside the subset. Each keeps its `cq_bug` row.
Of the 1,176 newly reached programs, 832 agree, 129 are `arris_refusal`,
51 are `arris_bug` and 164 are `occt_wrong`. The checked verdicts use
construction, boundary integrals and reduced regressions under ADR-0006.
The Bundle 5 BenchCAD table has 12,523 agreements and digest
`aa4fb6b6…94dd`.

`shell(thickness)` (ADR-0029) raises BenchCAD reach to 15,656/17,900.
Both kernels build the 330 newly reached programs. Agreement rises by
268 to 12,791. The other 62 programs have checked `occt_wrong` verdicts
from section or boundary integrals under ADR-0006. The full replay
reproduces the pinned oracle bytes and every fidelity row outside the
330 shell stems. The BenchCAD table digest is `bde03cc9…00ff`.
CAD-Recode has 893 agreements and reproduces its table and reports
at `7cc30ad7…6b92`. Both corpora meet ADR-0014's reach target and
have zero timeouts, unclassified rows and in-subset `cq_bug` rows.
The fixture READMEs record the full digests and class changes for
[BenchCAD](../tests/fixtures/c2/benchcad/README.md#the-table) and
[CAD-Recode](../tests/fixtures/c2/cadrecode/README.md#the-table).

CAD-Recode's 968 programs all end in `r = …`; at the baseline neither worker
read it as a result, so its agreement said nothing about fidelity. Both
workers now read `r` (ADR-0015): the oracle builds all 968, and with
`origin=`, `workplane(offset=…)` and `box` on a `moveTo` point lifted, the 37
programs the subset then reached all agreed, 5 of them unions of disjoint boxes
that both sides build as a compound (2 solids, 3 for `730`; ADR-0016,
`regression/cq-disjoint-union`). Open CASCADE's centroid of a compound can be
wrong (`BRepGProp` with `OnlyClosed = false`, one solid order of
`cq/ok-compound-occt-centroid`): such a row is `unclassified` until a
closed-form verdict classes it `occt_wrong`.

The sketch lift (ADR-0023) reaches all 968 CAD-Recode programs. Of these,
873 agree, 75 are arris refusals, one is an arris bug and 19 are
`occt_wrong`. There are zero `cq_bug`, `by_design`, unclassified or
timed-out rows. The checker failure is a post whose footprint touches a
cap edge (`regression/cq-sketch-post-tangent-to-cap`). A boundary integral
of the planar and cylindrical faces resolves 18 measurement gaps in the
oracle's default GProp integration (ADR-0006's amendment). The earlier
crossing-cylinder verdict uses its closed form. The table's oracle rows
match the committed bytes. CAD-Recode meets its fidelity target (ADR-0014). On
arris 0.12.0, 19 formerly refused builds and stem `239` (the checker failure)
agree with the same oracle reports. CAD-Recode keeps reach 968/968, 19
`occt_wrong` rows and zero unclassified rows, with table digest
`7cc30ad7…6b92`.

On arris 0.13.0, C1 has 300 agreements. C2 has 12,824 BenchCAD
agreements at reach 15,656/17,900 and 916 CAD-Recode agreements at reach
968/968. Both C2 corpora have zero unclassified rows, timeouts and
in-subset `cq_bug` rows. The new tables reproduce on both CI architectures
against the same oracle bytes. The two BenchCAD vertex-blend verdicts
remain `by_design` under ADR-0025.
[Pin report](reports/arris-0.13.0.md#fidelity-replay)

The local arris 0.14.0 replay retains all 300 C1 agreements. On x86-64
and aarch64, both C2 tables match the local digests against the committed
oracle reports. BenchCAD has 13,106 agreements at reach 15,656/17,900.
CAD-Recode has 918 agreements at reach 968/968. Both full corpora have zero unclassified rows,
timeouts and in-subset `cq_bug` rows.
[Pin report](reports/arris-0.14.0.md#fidelity-replay)

Arris 0.15.0 retains all 300 C1 agreements and the C2 reach on both
corpora. BenchCAD has 13,112 agreements and CAD-Recode has 918.
Both tables count all frozen programs with zero timeouts, unclassified
rows and in-subset `cq_bug` rows.
[Pin report](reports/arris-0.15.0.md#local-c1-and-c2-replays)

The oracle's 240 s corpus deadline covers the slowest measured oracle run.
The arris corpus run defaults to 30 s. The fidelity workflow gives the
BenchCAD replay 240 s and CAD-Recode 30 s with four workers (ADR-0030).
The BenchCAD probes measure sprocket timeouts at 30 s, with the slowest
four-worker observation taking 60.54 s (BACKLOG).
The oracle's bytes are not repeatable run to
run for some programs: on the BenchCAD re-run 214 rows of 8
families (`sheet_metal_tray`, `washer`, `spacer_ring`, `snap_clip`,
`ratchet_sector`, `hollow_tube`, `spline_hub`, `parallel_key`) differed from
the baseline's in the STEP's SHA-256 and the last digits of centroid, volume
and area (at most 4e-13 relative), with the same status, solids and faces,
because Open CASCADE's boolean, chamfer and shell order depends on memory
addresses; the same program on the same code returns the baseline's bytes on
some runs. No fidelity row moved, so the committed BenchCAD oracle rows are the
baseline's (BACKLOG Findings `oracle-nondeterministic-step`).

## The re-scored table

The CAD-Recode validation capture records one reference per selected
stem with independent STEP export, world-space mesh and model input
outcomes. The reference mesh retains every solid in its world placement.
The original model receives 256 area-weighted points with oriented
triangle normals. The manifest binds the versioned recipe to the original
demo and records a per-stem PCG64 seed, reversible bounds-based transform
and cloud hash. See
[ADR-0051](adr/0051-freeze-complete-cad-recode-references-and-seeded-clouds.md).

The CAD-Recode mesh grade places the complete reference and prediction
meshes in the shared frame defined by ADR-0053. It computes the scaled
squared Chamfer distance on seeded surface points and volumetric mesh
IoU with the pinned Manifold Boolean operations and exact signed-volume
reduction (ADR-0054). The two metrics have independent outcomes. Open or
inward-wound geometry can supply a Chamfer distance if it has finite
triangles and positive surface area.
The mesh grade reads the frozen reference mesh independently of the
Gym target's admission.

Gym executes the same CAD-Recode prediction through the `cq` sandbox even
when the reference target is rejected. A separate body transform job maps
successful predictions to world mm using `g / 50 / s + c` with the frozen
cloud scale and midpoint. A checked aligned body and an admitted STEP
target can reach `score`. The CAD-Recode Gym grade keeps execution, alignment and
scoring outcomes, with the IoU route and reward returned by the scorer.
Per-stage timings sit outside the canonical record.
[ADR-0053](adr/0053-grade-cad-recode-predictions-in-the-reference-frame.md)

The Cadrille graders use the same reference frame with 100 generated
units per cloud unit. They map `g` to `g / 100 / s + c` in world mm and
`g / 200 + 0.5` in mesh metric coordinates. The mesh grade records its
recipe and uses the same per-side metric draws as the original.
[ADR-0058](adr/0058-freeze-cadrille-clouds-and-grade-in-the-reference-frame.md)

Offline `tools/cadrecode_references.py replay --bundle DIR --c2 C2 --out DIR`
joins every capture and C2 identity before reading any selected payloads.
Repeat `--stem` to check a subset from the full capture. The replay verifies
both STEP hashes and regenerates each selected cloud's bytes and transform
from its frozen mesh and pinned seed. It reads a verified STEP in the Gym
sandbox and requires the C2 material-piece count for every admitted target.
Disputed targets also require agreement with the verdict's whole-body
measures under ADR-0005. The cloud and target admissions are independent.
`rows.jsonl` records every selected stem in stem order, with capture hashes,
target status, body digest, measures, material-piece count and any dispute
checks. `summary.json` counts all outcomes and records the row file's
SHA-256 and a digest over the counts and their evidence. Reordering the
capture records leaves both files byte-identical. Both canonical files
record the arris and NumPy versions (ADR-0011).
`diagnostics.json` also records Gym's version, native target messages and
per-stem timing, including the shared STEP and body worker deadline set by
`--target-timeout`.
The frozen validation replay uses one worker and a 10 s target deadline.
Each CI architecture checks the 16 slowest local stems against the pinned
rows before either starts the full replay. Both full jobs require byte
equality with the local rows and summary and zero timeouts.
[ADR-0052](adr/0052-calibrate-the-cad-recode-reference-replay-deadline.md)

`tools/cadrecode_model.py capture` verifies the entire set of frozen clouds
and C2 identities before selecting stems. It freezes the response and
the UTF-8 bytes between the original prompt and end marker, with hashes,
or records a capture failure. The attributed manifest binds each row to
its validation stem, corpus revision, cloud hash and world transform.
An atomic write reserves each attempt before inference. Resume checks the
input identity, inference pins and extraction, then finalizes any pending
reservation as interrupted. Completed and interrupted attempts retain their
one recorded attempt. See the [capture commands and proof](../tests/fixtures/cadrecode-model/README.md).

`tools/cadrecode_model.py replay --frozen DIR` verifies the complete prediction
and prediction mesh manifests against the reference bundle before grading.
Each selected stem produces one canonical row with capture evidence, the
oracle execution and mesh capture, and both grades. The summary records
stage outcomes and their overlaps. Operational invalidity uses the program
attempt count for each engine. Zero-filled IoU uses all selected stems and
the IoU gap uses common successes. The Chamfer distribution uses the
successful distances and gives separate missing and failed counts. Native
Gym process termination diagnostics and stage timings are in
`diagnostics.json`. The two canonical files include the pinned dependency
versions and omit the Gym version under ADR-0011.
`tools/cadrecode_model_report.py` verifies and summarizes the canonical
rows and summary to regenerate the committed comparison.
[ADR-0053](adr/0053-grade-cad-recode-predictions-in-the-reference-frame.md) ·
[ADR-0055](adr/0055-calibrate-the-cad-recode-model-replay-deadlines.md)

`tools/cadrille.py replay --frozen DIR --out DIR` regenerates the validation
clouds and checks the complete prediction and mesh evidence before selecting
stems. It joins prediction and mesh records by checkpoint and stem. It
grades the frozen meshes offline and runs the same extracted programs in
Gym, including on rejected targets. The canonical files keep one row per
checkpoint and selected stem, per-checkpoint outcomes under the CAD-Recode
accounting rules, and the stems that retain, gain or lose an IoU from both
graders across SFT and RL. The summary binds the row file and the four
input manifests by hash. Native Gym process termination messages and stage
timings stay in `diagnostics.json`.
The replay environment builds the pinned Manifold source with floating-point
contraction disabled. Native timing jobs check all profiled stems and the
six stems that exposed drift in the stock wheel before either full replay.
`tools/cadrille.py report --out FILE` verifies the canonical replay files
and regenerates the comparison.
[ADR-0058](adr/0058-freeze-cadrille-clouds-and-grade-in-the-reference-frame.md) ·
[ADR-0059](adr/0059-calibrate-the-cadrille-replay-deadlines.md) ·
[Cadrille replay command](../tests/fixtures/cadrille/README.md#offline-replay) ·
[Cadrille comparison](reports/cadrille-validation-rescoring.md)

`arris-gym rescore benchcad [--slice F] [--targets F] [--out DIR] [--workers N] [--program-timeout SECONDS] [--score-timeout SECONDS]`
(the `[corpus]` extra) runs the 300 slice programs under `cq`, scores each
against the oracle's STEP of the same program (the target), read into arris,
writes `rescore.json` and `rescore.md` and prints the counts and the digest.
`rescore.rescore(entries, *, sandbox, workers, program_timeout, score_timeout)` returns one
`RescoreTable`; `rescore/benchcad.py` builds the entries from the pinned
corpus, `slice.txt` and `tests/fixtures/c1/targets.jsonl.gz`, so the table
depends on the main environment alone, never on CadQuery (ADR-0011).
Both deadlines accept positive finite seconds. Program execution and body
validation share 5 s by default. Each score worker gets 30 s by default.
The target reader retains its independent deadline. On both architectures
the BenchCAD slice CI replay uses four workers, a [15 s program deadline](../tests/fixtures/c1/README.md)
and a 60 s score deadline (ADR-0031).

- **A row per program**, in name order: source, licence, program SHA-256,
  dialect, the program's status and refusal, the candidate's and the target's
  body digests, the target's `step_sha256`, the `Score` (which carries the
  reward's version) and the versions (arris, numpy, arris-gym).
- **`Stage`** says where a failure happened: `none`, `program`, `target` or
  `scoring`. A failed target gives a `Score` of status `runtime`, `timeout` or
  `crash` and reward −1.0; the target is read for every entry, so a `program`
  row keeps the target's digests. A score worker that reaches its deadline
  gives a `scoring` row with `timeout`, reward −1.0 and both body digests.
- **Aggregates** state their denominator: counts of every `Status`, `Stage` and
  `IouRoute`, zeros included; `invalidity_rate`; `mean_reward` over all
  programs by `math.fsum`; beside it `mean_reward_valid`, labelled as survivors,
  with its count; `timed_out`, naming each row and stage.
- **The digest** is the SHA-256 of each row's name, statuses, body digests,
  `step_sha256` and `Score.digest()`, then the counts and aggregates as hex
  floats. No timeout message, nothing wall-clock; input order does not move it.
- **Measured on the slice (arris 0.12.0, reward 1).** All 300 rows are
  `ok` in stage `none` and have exact IoU of 1.0. No row timed out.
  Invalidity is 0 and mean reward is 0.964561 over all 300 programs.
  The kernel builds all 100 formerly refused `lobed_knob` programs.
  All 100 `phone_stand` pairs move to the exact route with bit-equal
  numerical scores. Digest `7653aec2…3551` matches at 2 and 16 workers
  and in CI on x86-64 and aarch64. The CI run and per-family comparisons
  are in `tests/fixtures/c1/README.md`.
- **Measured on the slice (arris 0.13.0, reward 1).** All 300 scores
  match the 0.12.0 numerical scores and input hashes. The recorded kernel
  version moves the digest to `51725f92…177e`, which matches on both CI
  architectures. [Pin report](reports/arris-0.13.0.md)
- **Measured on the slice (arris 0.14.0, reward 1).** All 300 rows
  retain exact IoU 1 and score `ok`. On 54 venturis, tighter bounds
  change the surface term and reward with the same body digests.
  On x86-64 and aarch64 the table digest is `ff59d6cc…154`.
  [Pin report](reports/arris-0.14.0.md#c1-rescore)
- **Measured on the slice (arris 0.15.0, reward 1).** All 300 rows
  retain exact IoU 1 and score `ok`. Small changes to the measures
  term leave mean reward equal to the control.
  [Pin report](reports/arris-0.15.0.md#c1-self-rescore)
- `tools/rescore_diff.py A B` names the rows two tables differ at and the first
  stage each differs at.

The [compound preflight](reports/benchcad-compound-step-targets.md) checks
all 827 frozen BenchCAD exports independently of the C1 oracle targets.
The benchmark uses one replay worker and a shared 1,800 s deadline per
target (ADR-0049). The library default remains 5 s. On both architectures
[157 targets](reports/arris-0.15.0.md#benchcad-compound-step-targets) pass
with the expected piece count on arris 0.15.0. Of those, 145 also have a
successful render, complete piece attribution in all three mesh inputs
and upstream self-IoU 1. The preflight counts every ID and records no
model grades. Only eligible IDs can enter a later model comparison.

The [validation replays](reports/arris-0.15.0.md#cad-recode-reference-targets)
admit 771 of 968 CAD-Recode targets, including 21 of the 22 disputed
stems. The original model yields 28 paired IoUs, Cadrille SFT 545 and
Cadrille RL 744. Each table counts all 968 stems.

The Vision2Code replay reads the frozen bundle offline and reuses the
re-scored table for the captured predictions. The Vision2Code manifest
defines the official record IDs and their targets (ADR-0032). The tool
joins the Gym rows to frozen upstream grades in official ID order. The
comparison digest covers the canonical rows, aggregates and input pins.
The Gym table and the frozen upstream rows retain worker diagnostics.
[Replay instructions](../tools/benchcad/README.md#offline-replay)
· [Pilot report](reports/benchcad-vision2code-baseline.md)

The matched comparison uses the ten smallest SHA-256 digests of official
record IDs in each pilot family. Six configurations share that selection,
the pinned default prompt and canonical PNGs. The four API arms use the
stateless capture protocol in ADR-0033. Upstream and Gym score the same
extracted program and frozen STEP using the isolation in ADR-0032.
`vision2code.py compare-matched` joins all 180 rows offline from frozen
grades, Gym tables and capture telemetry. ADR-0034 defines the all-task
and paired denominators, useful pairs and the telemetry needed to estimate
cost. Fresh Gym replays check every arm's Gym and comparison digests
against the frozen inputs and grades.
[Matched replay instructions](../tools/benchcad/README.md#matched-model-comparison)
· [Comparison report](reports/benchcad-vision2code-model-comparison.md)

The expansion selects ranks 11 through 40 in the same SHA-256 order for
each family, giving Terra and Astra 90 shared held-out tasks. ADR-0035
records the selection and reservation rules. The `--cohort expansion`
option prepares, captures, grades and compares these inputs. The report
includes signed and absolute differences between the normalized voxel IoUs
on paired scores. Replays use the frozen upstream grades and verify the
Gym and comparison digests on x86-64 and aarch64.
[Expansion replay instructions](../tools/benchcad/README.md#expanded-model-comparison)
· [Expansion report](reports/benchcad-vision2code-expansion.md)

Vision2Code retries use a separate attempt history in `tools/benchcad/`,
keyed by cohort, original model, official ID and attempt. The frozen
matched and expansion predictions supply attempt 1. Only a failed Gym
execution of an extracted program qualifies a task for another attempt.
One owner sends paid calls serially with durable pre-send reservations.
Probe and uncertain delivery reservations share the same ceiling as the
official retries. Observed usage overage stops paid dispatch.

The pinned extractor and upstream grader run in isolated jobs. Grading
binds extracted programs to the original STEP, and offline replay verifies
model inputs and responses, extraction and grade hashes before
re-executing the programs in Gym. Budgets zero through three retain every original task
and carry the last outcome forward after a stop. A recorded delivery
without a usable program takes the empty program outcome. An interrupted
reservation stays in the dispatch journal.
[ADR-0057](adr/0057-bound-and-replay-benchcad-vision2code-retries.md) ·
[Retry report](reports/benchcad-vision2code-retries.md)

The Qwen prompt comparison captures fresh default and compact predictions
for the same 30 matched tasks (ADR-0036). `prepare-qwen` verifies the
canonical PNGs and frozen STEPs. `capture-qwen` binds generated token counts
and stop reasons to each prediction's manifest and configuration.
`grade-qwen` binds isolated compile outcomes and upstream grades to the
captured bytes. `compare-qwen` joins those records to the Gym table and
writes the probe decision. `capture-qwen` verifies that decision and its
evidence before dispatching any confirmation. The 60 frozen
probe rows reproduce on x86-64 and aarch64. Both arms yield zero scores
from both graders, and the confirmation is skipped.
[Commands and run evidence](../tools/benchcad/README.md#qwen-prompt-comparison-inputs)
· [Qwen prompt report](reports/benchcad-vision2code-qwen-prompt.md)

The translation replay uses the frozen programs, STEP targets and upstream
grades from all four cohorts. With `Workplane.translate(tuple)` and reward
version 1, the 720 arm records yield 196 paired scores and 180 useful pairs,
up from 126 and 112. All 11 arms' Gym and comparison digests agree on
x86-64 and aarch64 at four workers and a 60 s score deadline.
[Translation report](reports/benchcad-vision2code-translate.md)

The box-centering replay runs the same 720 frozen arm records with support
for per-axis `Workplane.box` flags (ADR-0038). With reward version 1, paired
scores rise from 196 to 221 and useful pairs from 180 to 205. All 11 arms
reproduce their Gym and comparison digests on x86-64 and aarch64 with four
workers and a 60 s score deadline. Gym records zero timeouts.
[Box-centering report](reports/benchcad-vision2code-box-centered.md)

The cylinder replay runs the 720 frozen records with `cq.Solid.makeCylinder`
and standalone cylinder cut tools (ADR-0039). With reward version 1,
paired scores rise from 221 to 242 and useful pairs from 205 to 225.
Both CI architectures reproduce all 11 arms' Gym and comparison digests
at four workers and a 60 s score deadline, with zero Gym timeouts.
[Cylinder replay report](reports/benchcad-vision2code-cq-solid.md)

The cleanup replay of the same 720 frozen records with `Workplane.clean`
(ADR-0040) yields 248 paired scores and 230 useful pairs under reward
version 1, up from 242 and 225. Six former cleanup blockers reach paired
scoring, five reach `Workplane.val` and the other 709 Gym rows compare
equal. Both CI architectures reproduce the Gym and comparison files
with four workers, a 60 s score deadline and zero Gym timeouts.
[Cleanup replay report](reports/benchcad-vision2code-workplane-clean.md)

The val replay of the same 720 frozen records with `Workplane.val` and
`Solid.BoundingBox` (ADR-0041) yields 250 paired scores and 232 useful
pairs under reward version 1. Two former `val` blockers reach paired
scoring, ten reach `Solid.scale`, four reach `Solid.translate`, and the
other 704 Gym rows compare equal. Both CI architectures reproduce the
Gym and comparison files with four workers, a 60 s score deadline and
zero Gym timeouts.
[Val replay report](reports/benchcad-vision2code-workplane-val.md)

The arris 0.13.0 replay keeps those 720 frozen inputs, 250 paired scores
and 232 useful pairs. One matched Terra row moves from sampled to exact
IoU on the same candidate and target bodies. The other 719 rows change
only in their recorded kernel version. Both CI architectures reproduce
the new Gym and comparison digests across all 11 arms.
[Pin report](reports/arris-0.13.0.md)

The scale and placement replay uses the same 720 frozen inputs and reward
version 1. `Solid.scale`, `Solid.translate` and `Workplane(obj=solid)`
bring all 14 affected records to useful paired scoring (ADR-0042).
Totals rise to 264 paired scores and 246 useful pairs. The other 706
Gym rows match the same-pin control. All 11 arms reproduce their Gym
and comparison digests on both CI architectures with zero Gym timeouts
at four workers and a 60 s score deadline.
[Scale replay report](reports/benchcad-vision2code-solid-scale.md)

The rotation replay uses the same 720 frozen inputs and reward version 1.
`Workplane.rotate(start, end, angle)` brings all ten affected records to
useful paired scoring (ADR-0043), for 274 paired scores and 256 useful
pairs. The other 710 Gym rows match the scale control. Both CI
architectures reproduce all 11 Gym and comparison digest pairs with zero
Gym timeouts at four workers and a 60 s score deadline.
[Rotation replay report](reports/benchcad-vision2code-workplane-rotate.md)

With `Workplane.translate(list)` (ADR-0037), two Matched Bonsai
programs reach useful paired scoring. The 720 frozen arm records
have 276 paired scores and 258 useful pairs under reward version 1.
Seven upstream-scored programs reach the translation stack refusal,
and the three upstream export errors reach either that refusal or an
unsupported rotation form. The other 708 Gym rows match the rotation
control. Both CI architectures reproduce all 11 Gym and comparison
digest pairs with zero Gym timeouts.
[List translation replay report](reports/benchcad-vision2code-workplane-translate-list.md)

With translation of pending rectangle wires (ADR-0037), seven more
Matched Bonsai programs reach useful paired scoring. An eighth reaches
`Workplane.round`. The other 712 Gym rows match the list translation
control field for field. Both CI architectures reproduce 283 paired
scores, 265 useful pairs and zero Gym timeouts under reward version 1.
Of the 310 upstream-scored records, 27 remain unpaired, with `cq.Plane`
the most frequent first blocker on six records.
[Pending rectangle replay report](reports/benchcad-vision2code-workplane-translate-pending-rectangles.md)

With explicit drawing planes (ADR-0044), six phone-stand predictions
reach useful paired scoring. Three upstream export errors reach an
unsupported positional plane constructor. The other 711 Gym rows
match the pending rectangle control field for field. Both architectures
reproduce all 11 Gym and comparison digest pairs with 289 paired
scores, 271 useful pairs and zero Gym timeouts under reward version 1.
Of the 310 upstream-scored records, 21 remain unpaired. `Solid.fuse`
and `Solid.makeCone` each block three.
[Explicit plane replay report](reports/benchcad-vision2code-cq-plane.md)

With placed cones and standalone Boolean forms (ADR-0045), three venturis
reach useful paired scoring. Two upstream-scored knobs advance to the
unsupported one-tool cut and a third reaches a kernel refusal at its second
fuse. The other 714 Gym rows match the explicit-plane control field for
field. Both architectures reproduce all 11 Gym and comparison digest pairs
with 292 paired scores, 274 useful pairs and zero Gym timeouts under reward
version 1. Of the 310 upstream-scored records, 18 remain unpaired.
[Solid cone and Boolean replay](reports/benchcad-vision2code-solid-fuse.md)

One-tool `Solid.cut` and standalone `Solid.clean()` bring two frozen
Matched Luna knobs to paired scoring. Both upstream voxel IoUs are zero.
Both CI architectures reproduce all eleven Gym and comparison digest
pairs with 294 paired scores, 274 useful pairs and zero Gym timeouts under
reward version 1. Of 310 upstream-scored records, 16 remain unpaired. Ten
stop at a kernel refusal and six stop at an unsupported form.
[Standalone cut and cleanup replay](reports/benchcad-vision2code-solid-cut.md)

Positional vectors in `Workplane.translate` (ADR-0037) bring one frozen
Matched Bonsai phone stand to useful paired scoring under reward version 1.
The other 719 Gym rows reproduce field for field. Both architectures
reproduce all eleven Gym and comparison digest pairs with 295 paired
scores, 275 useful pairs and zero Gym timeouts. Of 310 upstream-scored
records, 15 remain unpaired. Ten stop at a kernel refusal and five stop at
an unsupported form.
[Positional Vector replay](reports/benchcad-vision2code-workplane-translate-vector.md)

Standalone polygon extrusion and placed boxes (ADR-0047) allow Matched
Astra's phone stand to reach useful paired scoring. Matched Luna's phone
stand advances to `Solid.rotate`. The other 718 Gym rows match the
positional Vector control field for field. Both architectures reproduce
all eleven Gym and comparison digest pairs with 296 paired scores, 276
useful pairs and zero Gym timeouts under reward version 1. Of 310
upstream-scored records, 14 remain unpaired. Ten stop at a kernel refusal
and four stop at an unsupported form.
[Standalone wire and placed box replay](reports/benchcad-vision2code-cq-wire.md)

Standalone `Solid.rotate` (ADR-0043) brings the frozen Matched Luna
phone stand to paired scoring. Both graders give it zero normalized
voxel IoU. The other 719 Gym rows match the standalone wire control
field for field. Both architectures reproduce all eleven Gym and
comparison digest pairs with 297 paired scores, 276 useful pairs and zero
Gym timeouts under reward version 1. Of 310 upstream-scored records, 13
remain unpaired. Ten stop at a kernel refusal and three at an unsupported
form.
[Standalone rotation replay](reports/benchcad-vision2code-solid-rotate.md)

The arris 0.14.0 replay keeps the 720 frozen inputs. Both CI
architectures reproduce all eleven digest pairs, with 300 paired scores,
278 useful pairs and zero Gym timeouts.
Compared with standalone rotation on 0.13.0, 662 rows change only
the kernel version. Three refused fuses build and 55 venturi scores
change with identical body digests. Seven of the 310
upstream-scored records still stop at a refusal and three at an
unsupported form. Reward version 1 applies to the new results.
[Pin report](reports/arris-0.14.0.md#vision2code-replay)

The arris 0.15.0 replay accounts for the same 720 records, 300 paired
and 278 useful scores. All changed payloads retain the same statuses,
diagnostics and body digests. The 118 changed scores record numerical
deltas under reward version 1. The frozen retry feedback verifies
against the corresponding pin, with 317 attempts and 300 tasks at
each of the four retry budgets.
[Pin report](reports/arris-0.15.0.md#vision2code)

## Inspection

Everything is checkable without a GUI: a result dumps to text that diffs in a
test and to a PNG through arris's tessellation (`dump_png`: a mesh worker tessellates
the body, a `numpy` z-buffer draws four fixed views). Pictures are for the agent's
eyes; acceptance is numbers (`inspect` skill).
