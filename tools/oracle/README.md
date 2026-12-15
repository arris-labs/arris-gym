# tools/oracle

CadQuery on Open CASCADE, run out of process on the same programs as `cq` on
arris (`docs/ARCHITECTURE.md` §The oracle). It has a separate `uv` environment
and library code runs it out of process (`tools/check_layers.py`). Programs are
untrusted here too: each runs in an **oracle worker**, a program worker under
the sandbox's warden that execs this environment's interpreter on
`worker.py` with the sandbox's limits (ADR-0004). It lands with M2
(`docs/ROADMAP.md`). The contract it is built to:

- pins `cadquery==2.3.0` and `cadquery-ocp==7.9.3.0`, BenchCAD's own, with their
  `numpy<2`;
- takes a program, reports JSON: status, volume, area, centroid, face and solid
  counts, and the versions;
- a crash or hang in Open CASCADE is a report, never a lost row.

## The environment

Run `uv sync --locked --project tools/oracle --python /usr/bin/python3.12`
with system CPython 3.12. Its `/usr` base prefix covers OCP's system
libraries, including `libstdc++.so.6`, within the worker's existing read
paths (ADR-0004). Both pins resolve directly and CadQuery 2.3.0 imports on
OCP 7.9.3.0. The CadQuery wheel declares no runtime dependencies, so
`pyproject.toml` lists the ones its source imports (`typing_extensions`,
`multimethod`, `typish`, `nptyping`, `ezdxf`, `casadi`, `nlopt`), unpinned
beyond `numpy<2`. `uv.lock` fixes them. It also pins `trimesh==4.12.2` and
`scipy==1.17.1`, BenchCAD's locked versions, for `benchcad_score.py`.

cadquery 2.3.0 calls `TopoDS_Shape.HashCode()`, which OCP 7.9 removed, so
every selector (`faces`, `edges`) raised `AttributeError`. `worker.py`
patches `cq.Shape.hashCode` to `hash(wrapped)` (equal for `IsSame` shapes)
and nothing else.

`worker.py` also creates Open CASCADE's thread pool with one thread before any
program runs: cadquery runs every boolean in parallel on it, and a pool of
one thread per processor hangs under the worker's `RLIMIT_NPROC` (ADR-0004).

## The worker

As the oracle worker, `worker.py PAYLOAD_FD RESULT_FD` reads the program from
the payload descriptor and writes one JSON report to the result descriptor;
`tools/oracle_run.py` builds its exec spec and sends the job. As the oracle
zygote (ADR-0013), `worker.py --zygote PAYLOAD_FD RESULT_FD CHANNEL_FD`
imports cadquery once and serves programs from its channel, one child each,
killing every process the child left before it reports how the child ended;
`OracleZygote` in `tools/oracle_run.py` is its handle, and `run_many` runs
on them. By hand, for a
trusted program only, `worker.py PROGRAM.py` prints the report. The bounds are the tight box (`BRepBndLib.AddOptimal`): the plain
`Add` boxes a torus by its control net (ADR-0005). STEP is
written to memory (an oracle worker writes no file), and `step_sha256` hashes
its data section with the per-process translator counter blanked.

## CAD-Recode reference capture

The capture validates the complete pinned validation split against C2's
program index, oracle reports, fidelity rows and verdicts before selecting
any stems. A selected program runs once in an isolated oracle zygote child.
The worker exports the STEP to memory before meshing the shape. Each
operation reports its own outcome when either raises a recoverable
exception. If the worker exits without writing a frame or reaches its
deadline, both payloads are unavailable. Mesh faces keep world coordinates,
oriented triangles and their original triangle counts, grouped by solid.

```sh
uv sync --locked --project tools/oracle --python /usr/bin/python3.12
uv run --locked --extra corpus python tools/cadrecode_references.py capture \
  --c2 tests/fixtures/c2/cadrecode --out .scratch/cadrecode-reference-probe \
  --stem 0 --stem 152 --stem 166
```

`--program-dir DIR` reads a local copy of the complete pinned validation
directory. The capture checks every program's hash, including unselected
stems. The manifest records the source revision, licence and attribution
for the captured STEP and mesh files. The file names carry the full SHA-256
of each payload before gzip. A STEP with a different DATA hash goes into
`quarantine/`, and the command exits nonzero after recording every selected
outcome.

The capture probe on x86-64 with CadQuery 2.3.0 and Open CASCADE 7.9.3.0
produced three STEP exports and three meshes. The DATA hashes matched C2
for all three stems, including two with verdicts.

| Stem | Solids | STEP DATA SHA-256 |
|---|---:|---|
| 0 | 2 | `57dddddf93424ed6ca68e289950b86b003a590e725e3b10f3eb993bce7c9eb50` |
| 152 | 1 | `a43fc6ccf8cb9dbd25bd1daa176ade298f11637b92714215a6e236bc759226a6` |
| 166 | 2 | `69eb577b6a061cf7beaa90172c124f4e401ed0206ff3410a2501c173eb2f62d4` |

## CAD-Recode prediction mesh capture

`tools/cadrecode_model.py mesh` verifies the frozen prediction manifest
against the reference inputs and sends each extracted program to an
isolated oracle zygote child. The worker checks the result and meshes
every solid in the prediction frame. The manifest retains failures at
their original stage and records each complete mesh by its uncompressed
SHA-256. The comparative replay reads these meshes offline.
[Capture and replay commands](../../tests/fixtures/cadrecode-model/README.md#prediction-mesh-capture)

## Checks

With the oracle environment synced, `tools/gate.sh` runs every test selected
by `-m 'oracle and not external'`, including the CAD-Recode reference and
prediction mesh worker controls. Mark oracle tests that require a corpus
or an upstream checkout with `@pytest.mark.external` as well as
`@pytest.mark.oracle`. Without the interpreter the gate checks collection only.
The x86-64 CI test job syncs the oracle environment with Ubuntu 24.04's
system CPython 3.12 before the gate. The
locked `nlopt==2.7.1` provides only an x86-64 Linux wheel and has no source
distribution. Both architectures run the gate and replay the frozen
artefacts offline. The gate prints a skip notice for the oracle worker
tests when the oracle interpreter is absent.

### Additional checks

- `uv run --locked --project tools/oracle tools/oracle/selftest.py` runs
  trusted programs without isolation and checks their closed forms.
- `uv run --locked pytest -m oracle` checks that M0's hostile programs
  each have one outcome under ADR-0004's limits and leave nothing for the
  next program on an oracle zygote (ADR-0013). With `--extra corpus`,
  it also checks that the slice's oracle zygote rows reproduce
  `tests/fixtures/c1/oracle.jsonl` byte for byte (`tests/test_oracle_worker.py`).

## The slice

`uv run --extra corpus tools/oracle_run.py --slice tests/fixtures/c1/slice.txt
--workers 16 --out tests/fixtures/c1/oracle.jsonl` runs the 300 slice programs
(network; not in the gate) and prints the status counts and the file's
digest. Two runs give the same bytes (`tests/fixtures/c1/README.md`).

## BenchCAD's scorer

`uv run --project tools/oracle tools/oracle/benchcad_score.py` (network; not in
the gate) runs BenchCAD's own scorer (`BenchCAD-main@77fd16a8`, two files
fetched and checked by SHA-256) on the ten pairs of
`tests/fixtures/reward/benchcad-scorer/` and writes `scorer.json` there: their
voxel IoU and 100 draws of their unseeded Chamfer. The pairs are our own
programs, run on CadQuery unisolated; ADR-0010 sets the tolerance the field is
held to.
