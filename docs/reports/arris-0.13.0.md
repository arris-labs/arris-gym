# arris 0.13.0 replay

## Deadline probes

The selected BenchCAD programs and the frozen Vision2Code Terra record
completed on both architectures. The smallest measured wall margins were
193.29 s for BenchCAD execution at a 240 s deadline, 40.53 s for C1 scoring
at 60 s and 42.77 s for the four concurrent Terra scores at 60 s. The full
replays use those same deadlines. CAD-Recode keeps the 30 s deadline from
ADR-0030 and is checked in its full replay.
[ADR-0030](../adr/0030-c2-fidelity-replays-committed-oracle-reports.md) ·
[ADR-0031](../adr/0031-calibrate-the-benchcad-slice-score-deadline.md)

The completed probe run used `9a42a9a05819ee05039825d953975c760ac6491b`, arris 0.13.0,
NumPy 2.3.4 and reward version 1. Both jobs had four logical CPUs with
affinity `0–3` recorded by the score probe. The initial run stopped during
machine telemetry because `/sys/fs/cgroup/cpu.max` was absent. The completed
run records the missing file, so the CPU quota is unknown.
[Initial run](https://github.com/arris-labs/arris-gym/actions/runs/47063098740) ·
[Completed run](https://github.com/arris-labs/arris-gym/actions/runs/47064331029)

| Architecture | CI image label | CPU | Python | glibc |
|---|---|---|---|---|
| x86-64 | `ubuntu-latest` | AMD EPYC 9V45, 2 cores × 2 threads | 3.12.16 | 2.43 |
| aarch64 | `ubuntu-24.04-arm` | ARM Neoverse-N2, 4 cores × 1 thread | 3.12.3 | 2.39 |

The artifacts contain the machine settings, selected stems, JSON timings
and canonical replay tables. Wall margins are the configured deadline
minus elapsed time as measured by each tool. C2 records candidate execution
and body validation. The score and Terra timings include call overhead.
[x86-64 artifact](https://github.com/arris-labs/arris-gym/actions/runs/47064331029/artifacts/15698312730) ·
[aarch64 artifact](https://github.com/arris-labs/arris-gym/actions/runs/47064331029/artifacts/15698871951)

### C2 BenchCAD candidate execution

`cq_corpus.py` ran four stems at four workers with `--slice` against the
full pinned oracle and verdict inputs. The primary verdict file included
the unselected stem `double_simplex_sprocket_009154_s20260505`. All four
candidates and their oracle reports were `ok`, with zero timeouts. Both
architectures produced the same fidelity table digest
`b7ea0e99ee26bddad627b44c098fee918a2e0484c381260b6bdffaa7f5c4962d`.

| Stem | x86-64 elapsed / margin (s) | aarch64 elapsed / margin (s) | Fidelity |
|---|---:|---:|---|
| `double_simplex_sprocket_006913_s20260505` | 3.13 / 236.87 | 3.11 / 236.89 | `unclassified` |
| `double_simplex_sprocket_011623_s20260505` | 30.77 / 209.23 | 46.71 / 193.29 | `occt_wrong` |
| `double_simplex_sprocket_013358_s20260505` | 30.78 / 209.22 | 45.93 / 194.07 | `occt_wrong` |
| `lobed_knob_006797_s20260505` | 2.69 / 237.31 | 2.56 / 237.44 | `agree` |

The repaired chamfer on `double_simplex_sprocket_006913_s20260505` builds
successfully. Its relative volume and area deltas from the frozen oracle
are 0.001471596982076927 and 0.0028466621356548856. The full fidelity review
adjudicates this row against the independent measures.

### C1 lobed knob score

`rescore_timing_probe.py` built `lobed_knob_006797_s20260505` and read its
frozen C1 STEP. Its program, candidate, target and STEP digests match the
0.12.0 control. Each architecture made three rounds at one worker and
three at four workers with a 60 s score deadline. The program and target
were `ok`, as were all 15 scores per architecture. Every call matched the
same-pin one-worker score digest
`3ef64ae5a583dbc2144b777739fb8928ef7e4e644f918e3cf6a461cd3c1d481b`,
with exact IoU 1.0 and reward 0.9394295282786637.

| Architecture | One worker elapsed (s) | Minimum margin (s) | Four workers elapsed (s) | Minimum margin (s) |
|---|---:|---:|---:|---:|
| x86-64 | 11.38–11.67 | 48.33 | 18.18–19.47 | 40.53 |
| aarch64 | 17.18–17.25 | 42.75 | 17.52–17.66 | 42.34 |

### Vision2Code matched Terra score

The replay and timing CLI each selected the single `lobed_knob_006797_s20260505`
official record ID from the frozen matched Terra bundle. The program,
candidate, target and STEP digests and the full score agree between the
CLI replay and the serial timing call. The program and target succeeded
with the 5 s deadlines and 512 MiB worker memory limit. The serial score
and all four concurrent scores on each architecture were `ok` and shared
score digest
`d90150257b44c5de42824d681b394be5d202a94db96d62ed4674c631b91b5423`.
The one-row Gym table digest is
`c98b564786b743a49e4d868ec89bc222ef9099d661362ace8b13f82f43f71115`,
and the comparison digest is
`fc9e4a3c95368f18e171133fc9b5ebe97f831867708b57f7feebcf8170eb8811`
on both architectures.

| Architecture | Program elapsed / margin (s) | Target elapsed / margin (s) | Serial score elapsed / margin (s) | Four concurrent scores elapsed (s) | Minimum margin (s) |
|---|---:|---:|---:|---:|---:|
| x86-64 | 0.81 / 4.19 | 0.13 / 4.87 | 11.31 / 48.69 | 17.19–17.23 | 42.77 |
| aarch64 | 1.04 / 3.96 | 0.11 / 4.89 | 15.43 / 44.57 | 15.89–16.26 | 43.74 |

### Timing export verification

The timing ref reran both probes at
`3b2f1ba1922e8a33037bbc484d04e4989809aafc` after adding source, licence,
revision and dialect to corpus timing rows and frozen task attribution
to Vision2Code timing rows. Both architectures reproduced the fidelity,
C1 score and Terra score digests above. The smallest measured margins
were 186.98 s for BenchCAD execution, 27.57 s for C1 scoring and 31.18 s
for Terra scoring. The deadlines remain 240 s for BenchCAD, 30 s for
CAD-Recode and 60 s for scoring.
[Timing rerun](https://github.com/arris-labs/arris-gym/actions/runs/47082503916) ·
[Gate rerun](https://github.com/arris-labs/arris-gym/actions/runs/47082503497) ·
[x86-64 artifact](https://github.com/arris-labs/arris-gym/actions/runs/47082503916/artifacts/15706048843) ·
[aarch64 artifact](https://github.com/arris-labs/arris-gym/actions/runs/47082503916/artifacts/15707885754)

## Fidelity replay

### C1 slice

All 300 programs agree with the committed oracle reports. The full row
diff found 300 version-only changes and zero semantic changes. The fidelity
digest is `1d4c45df5c6fe1d78ed31d589a53cbfb79140f00bca0e963310715de4cd27295`.
[C1 fixture](../../tests/fixtures/c1/README.md#the-slice-under-cq)

### BenchCAD

Reach is 15,656/17,900 on both pins, with unchanged stems, program hashes
and oracle bytes. The 0.13.0 digest is
`c305ae84738b819ca4c69c17d9cc18de50fdd8216253fede8027c83f40928782`.
Agreement rose from 12,791 to 12,824. The 5,076 disagreements are 352
`arris_bug`, 881 `arris_refusal`, 2 `by_design`, 2,243 `cq_bug` and
1,598 `occt_wrong`. There are zero timeouts, unclassified rows or
in-subset `cq_bug` rows.
[BenchCAD fixture](../../tests/fixtures/c2/benchcad/README.md#the-table)

The local baseline replays all 36 chunks. After resolving eight
unclassified rows, two fresh 500-stem replays changed only the intended
verdicts. The final corpus command reads those two chunks and the unchanged
chunks and checks the pinned oracle rows.

The full row diff found 17,068 version-only rows and 832 semantic changes.
Of the 832, 790 changed only their recorded measure deltas, led by double
sprockets (184), threaded adapters (112), single sprockets (102) and hex
nuts (76). The other 42 are formerly failing programs that now build.
There are 33 new agreements, five new `occt_wrong` verdicts and four new
`arris_bug` verdicts.
[Kernel release series](https://github.com/arris-labs/arris/blob/v0.13.0/CHANGELOG.md)

The 24 previously checker-failing `bearing_retainer_cap` programs now
agree. The retired verdicts all referenced the same near-tangent arc
union fixture. The checker repair preserves the circular trim at the
cusp. All 24 references are still checked against the pinned oracle.
[Retainer fixture](../../tests/fixtures/regression/cq-retainer-plate-arc-loop-intersection/README.md) ·
[Kernel replay](https://github.com/arris-labs/arris/blob/v0.13.0/tests/fixtures/boolean/retainer-plate-arc-union/README.md#retainer-plate-arc-union-replay)

Six formerly refused buckets now agree after 0.12.2's exterior trim
touch repair. The `cable_routing_panel_010569` and
`dovetail_slide_019418` programs now agree after the 0.13.0 repair that
reuses a bounded section already present on both faces.
[Bucket replay](https://github.com/arris-labs/arris/blob/v0.13.0/tests/fixtures/regression/benchcad-buckets.md#final-39-row-replay) ·
[Dovetail and routing panel replay](https://github.com/arris-labs/arris/blob/v0.13.0/tests/fixtures/boolean/benchcad-dovetail-duplicate-curve/README.md#pinned-41-row-replay)

The repaired chamfer on `double_simplex_sprocket_006913_s20260505`
produces one solid. The independent section integration gives volume
48864.34385134689 and area 15467.47575808866. The candidate measures
48864.34385134507 and 15467.475758087028, respectively. The pinned
oracle misses both limits, so the row
moves from `arris_refusal` to `occt_wrong`. The closed form in the
verdict checks both sources under ADR-0005.
[Sprocket reduction and independent integration](https://github.com/arris-labs/arris/blob/v0.13.0/tests/fixtures/blend/benchcad-sprocket-point-contact/README.md#independent-integration-of-the-full-program)

The inspection runs the full BenchCAD `code_gen` program at revision
`5919f578ab09ec283603a082fab07c7639ab56eb`. Its source SHA-256 is
`6bbf8daa9497bf7315cd776eecd76a8bb21c68d9101d97918acebda24dfe5d9f`.
The following command reproduces the candidate dump with the pinned wheel.

```sh
uv run --locked --extra corpus python - <<'PY'
import arris_gym as ag
from arris_gym.census import benchcad

program = next(p for p in benchcad.read() if p.stem == "double_simplex_sprocket_006913_s20260505")
result = ag.run(program.text, dialect="cq", timeout=240)
assert result.program_sha256 == "6bbf8daa9497bf7315cd776eecd76a8bb21c68d9101d97918acebda24dfe5d9f"
print(ag.dump_text(result))
PY
```

The 0.12.2 I-beam cut repairs bring `i_beam_008928` into agreement
and build a solid on `i_beam_010860`. The latter's frozen Open CASCADE default volume 4206101.181531956 differs from
the source-geometry integral 4206101.175169931 by more than the existing
1e-9 relative limit. The arris volume agrees with the integral, as do
all other judged measures, and the verdict is `occt_wrong`.
[Beam reduction and independent integration](https://github.com/arris-labs/arris/blob/v0.13.0/tests/fixtures/regression/benchcad-i-beams.md#independent-integration-of-the-source-geometry)

Seven previously refused shaft collars now build after the transverse
cut repairs. For `001810`, `013346`, `016133` and `017799`, the isolated
body worker's diagnostic `Model.tight_bounds` agrees with the source
integrals. The committed comparison uses the raw conservative bounds.
Their outward gaps exceed the bounds limit, so their verdicts cite the
cross-hole bounds fixture as `arris_bug`. The other three
(`003754`, `017017` and `018706`) meet every independent limit with
raw measures and their frozen oracle measures miss at least one, so
they are `occt_wrong`.
[Collar reductions and independent integration](https://github.com/arris-labs/arris/blob/v0.13.0/tests/fixtures/regression/benchcad-shaft-collars.md#independent-integration-of-the-source-geometry) ·
[Cross-hole bounds fixture](../../tests/fixtures/regression/cq-cross-hole-bounds/README.md)

### CAD-Recode

Reach is 968/968 on both pins, with unchanged stems, program hashes and
oracle bytes. The 0.13.0 digest is
`deb1789fa4e1bfddbc108c3bb58bfb247ee3673221caa9f4637a62e8aa66153d`.
The table has 916 agreements, 30 `arris_refusal` and 22 `occt_wrong`,
with zero timeouts, unclassified rows or in-subset `cq_bug` rows.
[CAD-Recode fixture](../../tests/fixtures/c2/cadrecode/README.md#the-table)

The full row diff found 938 version-only changes and 30 semantic changes.
Of 26 previously refused programs that now build, 23 agree and three
have `occt_wrong` verdicts supported by boundary integrals. Four
agreements changed diagnostic deltas only. Stems `351`, `606` and
`829` changed by roundoff at most 2.5e-16, and the face delta for
`461` moved from one to zero.

Stem `380` builds after the release series corrected sketch validation
to check the actual arcs. The deciding union of `453` builds in the
0.12.1 series, and `614` builds with the tangent rim arrangement
repair. The boundary integral computes planar and cylindrical face area
and flux along their trims, independently of the default GProp integration.
Stem `614` has an internal cap imprint. The probe now excludes such
edges from the integral, with a centered box as its closed-form control.
[Arc validation evidence](https://github.com/arris-labs/arris/blob/v0.13.0/tests/fixtures/sweep/assemble-notched-arc/README.md#notched-arc-release-wheel-replay) ·
[Tangent rim reductions](https://github.com/arris-labs/arris/blob/v0.13.0/tests/fixtures/boolean/cad-recode-dangling-section-unions/README.md) ·
[Box control](../../tests/fixtures/regression/oracle-sketch-internal-trim-edge/README.md)

| Stem | arris relative volume / area error | Frozen oracle relative volume / area error |
| --- | --- | --- |
| `380` | 2.43e-11 / 2.23e-10 | 2.23e-7 / 1.29e-7 |
| `453` | 1.25e-11 / 1.04e-10 | 1.34e-8 / 1.00e-8 |
| `614` | 1.70e-11 / 3.19e-11 | 2.58e-8 / 1.33e-8 |

The relative errors compare each side with the independent measures.
The three verdicts apply the existing ADR-0005 limits.

The comparisons use these frozen CAD-Recode val reports at revision
`17d554bbc50a23de6cf6a742a3e0ed867f000153`. Their oracle versions are
CadQuery 2.3.0, OCP 7.9.3.0 and Python 3.12.3.
[Frozen oracle rows](../../tests/fixtures/c2/cadrecode/oracle.jsonl.gz) ·
[Committed verdicts](../../tests/fixtures/c2/cadrecode/verdicts.json)

| Stem | Program SHA-256 | STEP data SHA-256 |
| --- | --- | --- |
| `380` | `ab67e1a7621aa0ed7dd60e4a40d27629d67f90989dd614f6e1a84242a6c407d1` | `d9b3c902a28ce347ffdbf13c09472d089ef2c701c353477cdcdb1eb92bd2b025` |
| `453` | `02d70fcba28ec638632c51ae7632f443bc9747986a09bbe64c7979d51a83891a` | `35af9a2cb551b2cc8bccfd99ddbb2a6805753576a24ab74920c68cd38f1c087f` |
| `614` | `23c223d318138d53956c85759b7d17597b7ec879e1659778155df14eec7064e8` | `ad86870b2d1f927702e91fd417f69e9618d81749760f3eaab31604e8dedcd26a` |

With the locked oracle environment set up via
`uv sync --locked --project tools/oracle`, the following command
regenerates the three boundary verdicts and checks them against the frozen rows.

```sh
root=tests/fixtures/c2/cadrecode
out=$(mktemp -d)
uv run --locked --extra corpus tools/cq_closed_forms.py --corpus cadrecode \
  --oracle-rows "$root/oracle.jsonl.gz" --boundary 380 --boundary 453 --boundary 614 \
  --out "$out/verdicts.json"
```

## C1 rescore

At four workers and a 60 s score deadline, all 300 programs were `ok`
with exact IoU of 1.0 and zero timeouts. Mean reward over all 300 was
0.9645609971926299. Relative to the 0.12.0 control at `bdb8a5c4`,
`tools/rescore_diff.py` found 300 version-only rows and a changed table
digest. The full row comparison preserves the program and STEP hashes,
candidate and target body digests, statuses, IoU routes, and every score
at reward version 1. The 0.13.0 table digest is
`51725f9290e773ea691a977f590ee48dae4fe0dbf6dec046ce1489bca02f177e`.
[C1 fixture](../../tests/fixtures/c1/README.md#the-re-scored-table)

## Vision2Code replay

The 11-arm replay ran the same 720 frozen records with four workers
and a 60 s score deadline. All 310 upstream scores, program hashes, STEP
hashes, source and licence fields match the val control at `bdb8a5c4`.
Gym reported zero timeouts. Pair membership is unchanged at 250 paired
scores and 232 useful pairs, with zero gains or losses for either metric.
[Val control](benchcad-vision2code-workplane-val.md) ·
[Per-arm inputs, digests and changed rows](../../tests/fixtures/benchcad-vision2code/arris-0.13.0/replay.json)

Of the 720 Gym rows joined by arm, official record ID and program hash,
719 changed only in the recorded arris version. Matched Terra's
`lobed_knob_008148_s20260505` moved from sampled IoU
0.023255813953488372 to exact IoU 0.024047244121140936. The reward
increased from 0.19457196058128184 to 0.19499933287181426. Both body
digests, both statuses, the other score terms and field metrics match
the control. The row is a useful pair on both pins.

The isolated interference probe used these body hashes from the
committed before and after rows.

| Body | SHA-256 |
|---|---|
| Candidate | `f8f091d6eabed1b6d6448a7e601b3e8ec7b9a10833e99ccb99d36c0dd60c4bd4` |
| Target | `535810d773fdfe26ed975102b92f42b3f8f0e8e05484dc7e504de3510b432be6` |

With a 10,000,000-step budget, `Model.interference` raised `OpInternalError`
on 0.12.0 and 0.12.1 with the message `kernel bug: the face arrangement
is not a subdivision: a section edge of f45 ends at a node nothing else reaches`.
The query returned `overlapping` on 0.12.2 and 0.13.0 with intersection
volume 7210.446451707587 and both containment flags false. The first
tested wheel to return an overlap for this pair was 0.12.2. The
full replay on 0.13.0 used that query result for exact IoU.
[arris 0.12.2 changes](https://github.com/arris-labs/arris/blob/v0.12.2/CHANGELOG.md#0122--2026-12-01) ·
[IoU route decision](../adr/0008-the-iou-is-exact-where-the-kernel-answers-and-sampled-on-a-jittered-grid-elsewhere.md)

The 14 upstream-scored records in the scale plan all remain unpaired at
the program stage with `unsupported_api`. The first blocker is
`Solid.scale` on ten records and `Solid.translate` on four. The per-arm
record keeps each official ID, program hash and first blocker for the
same-pin scale comparison.

### Reproduce the Terra interference probe

The local x86-64 probe ran at
`6c4383f372584c6333484ec316f480b3ca88baf5` with CPython 3.12.13 and
NumPy 2.3.4. From the repository root at that revision, use Bash to
rebuild the pair from the frozen Terra prediction and STEP in program
and step workers on arris 0.13.0. The loop gives each wheel the same
serialized bodies and reads them into a fresh model inside an isolated
worker with a 60 s deadline and 512 MiB memory limit.

```bash
set -eu
probe_dir="$(mktemp -d)"
trap 'rm -rf "$probe_dir"' EXIT
UV_PROJECT_ENVIRONMENT="$probe_dir/venv" uv sync --locked --no-dev --python 3.12
probe_python="$probe_dir/venv/bin/python"

"$probe_python" - "$probe_dir" <<'PY'
import json
import sys
import tarfile
from pathlib import Path

import arris_gym as ag

record = "lobed_knob_008148_s20260505"
fixtures = Path("tests/fixtures/benchcad-vision2code")
predictions = fixtures / "matched/gpt-6.1-terra/predictions.jsonl"
rows = map(json.loads, predictions.read_text().splitlines())
program = next(row["program"] for row in rows if row["record_id"] == record)
with tarfile.open(fixtures / "baseline/bundle.tar.gz") as bundle:
    step = bundle.extractfile(f"targets/{record}.step").read().decode()
root = Path(sys.argv[1])
candidate = ag.run(program, dialect="cq")
target = ag.read_target(step)
for label, result in (("candidate", candidate), ("target", target)):
    assert result.status.value == "ok" and result.body is not None, result.message
    print(label, result.body.sha256)
    (root / f"{label}.body").write_bytes(result.body.data)
PY

for wheel in 0.12.0 0.12.1 0.12.2 0.13.0; do
  uv pip install --python "$probe_python" --no-deps --only-binary :all: "arris==$wheel"
  OPENBLAS_NUM_THREADS=1 "$probe_python" - "$probe_dir" "$wheel" <<'PY'
import sys
from importlib.metadata import version
from pathlib import Path

import arris
from arris_gym.sandbox._isolate import EndKind, Limits, run

root = Path(sys.argv[1])
candidate = (root / "candidate.body").read_bytes()
target = (root / "target.body").read_bytes()
assert version("arris") == sys.argv[2]
print("arris", version("arris"), flush=True)


def probe():
    model = arris.Model()
    a = model.read_body(candidate).body
    b = model.read_body(target).body
    try:
        found = model.interference(a, b, budget=10_000_000)
    except arris.ArrisError as error:
        print(type(error).__name__, str(error), file=sys.stderr, flush=True)
    else:
        print(found, file=sys.stderr, flush=True)

limits = Limits(memory=512 << 20, readable=())
ending = run(probe, timeout=60, limits=limits, stderr_fd=2)
assert (ending.kind, ending.value, ending.armed) == (EndKind.EXITED, 0, True), ending
PY
done
```

## Cross-architecture verification

The three matrices passed on the same verification revision,
`1837c5abc0418b424bdfc3bdbe3f235899987b53`, with arris 0.13.0,
NumPy 2.3.4 and reward version 1. The gate ran successfully on both architectures
(1,090 s on x86-64 and 698 s on aarch64, from the gate step timestamps).
[x86-64 gate log](https://github.com/arris-labs/arris-gym/actions/runs/47072950764/job/144136756714) ·
[aarch64 gate log](https://github.com/arris-labs/arris-gym/actions/runs/47072950764/job/144136757205)

Every replay used four logical CPUs and four workers. The x86-64
`ubuntu-latest` jobs used Python 3.12.16 and glibc 2.43. The aarch64
`ubuntu-24.04-arm` jobs used Python 3.12.3, glibc 2.39 and ARM Neoverse-N2.
Program deadlines were 30 s for C1 fidelity and CAD-Recode and 240 s for
BenchCAD fidelity. C1 rescore and Vision2Code used a 60 s score deadline.

| Replay | x86-64 CPU | x86-64 wall (s) | aarch64 wall (s) | Artifacts |
|---|---|---:|---:|---|
| C1 fidelity | AMD EPYC 9V74 | 61.11 | 37.59 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47072950764/artifacts/15702476715) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47072950764/artifacts/15703256070) |
| C1 rescore | AMD EPYC 9V74 | 474.49 | 324.69 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47072950764/artifacts/15704010297) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47072950764/artifacts/15702502440) |
| C2 BenchCAD | AMD EPYC 9V45 | 2382.24 | 2280.28 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47072950609/artifacts/15705087581) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47072950609/artifacts/15705147267) |
| C2 CAD-Recode | AMD EPYC 7763 | 155.79 | 69.36 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47072950609/artifacts/15703370488) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47072950609/artifacts/15702860714) |
| Vision2Code | Intel Xeon 6973P-C | 258.80 | 220.72 | [x86-64](https://github.com/arris-labs/arris-gym/actions/runs/47072950513/artifacts/15702766742) · [aarch64](https://github.com/arris-labs/arris-gym/actions/runs/47072950513/artifacts/15702432288) |

The timings come from the artifact telemetry. Vision2Code reports the sum
of its eleven replay commands, with times and digest pairs for each arm in
`machine.txt`. The two jobs matched every committed Gym and comparison
digest across 720 records, including 310 upstream scores, 250 paired
scores, 232 useful pairs and zero Gym timeouts.
[Vision2Code run](https://github.com/arris-labs/arris-gym/actions/runs/47072950513) ·
[All eleven matching digest pairs](../../tests/fixtures/benchcad-vision2code/arris-0.13.0/replay.json)

C1 fidelity reproduced all 300 agreements. C1 rescore reproduced all
300 `ok` rows and exact IoUs. Both C1 replays reproduced the committed
reports byte for byte on each architecture. C2 reproduced the reference
tables, reach and arris reports, and uncompressed oracle bytes. BenchCAD
and CAD-Recode kept their reach at 15,656 and 968, respectively, with zero
timeouts, unclassified rows or in-subset `cq_bug` rows.
[C1 run](https://github.com/arris-labs/arris-gym/actions/runs/47072950764) ·
[C2 run](https://github.com/arris-labs/arris-gym/actions/runs/47072950609)

| Replay | Matching canonical table digest |
|---|---|
| C1 fidelity | `1d4c45df5c6fe1d78ed31d589a53cbfb79140f00bca0e963310715de4cd27295` |
| C1 rescore | `51725f9290e773ea691a977f590ee48dae4fe0dbf6dec046ce1489bca02f177e` |
| C2 BenchCAD | `c305ae84738b819ca4c69c17d9cc18de50fdd8216253fede8027c83f40928782` |
| C2 CAD-Recode | `deb1789fa4e1bfddbc108c3bb58bfb247ee3673221caa9f4637a62e8aa66153d` |

The C2 BenchCAD uncompressed oracle SHA-256 is
`db298f073af368bc5a73f6856134cd0c8bcafa4bb3a9f6a7911de668fd49136b`.
The C2 CAD-Recode uncompressed oracle SHA-256 is
`8d28ce1199f0b98f0878bdd63789fcfed2ee2e2648178b9a7289b17f2c1f195f`.

GitHub recorded these SHA-256 values for the artifact archives linked above.

| Replay | x86-64 | aarch64 |
|---|---|---|
| C1 fidelity | `d876912e5cce79add9221259f662e0388c982cc29621aa1533cbd13d0a8127fe` | `0e1cc99d921907cd9b5678eac3c9626f2305a26484fa10529d66ab5f7e6d5102` |
| C1 rescore | `fdd2f9c83ae79bb004eb21180eb00ed5cbc5e059c71495afcb217a4c8927c098` | `e79c505182e95704f043fef252b5611c605eddd69b93af1140864ddc578c85a5` |
| C2 BenchCAD | `cbe16356c22e2954c7f818c07973cfca11f78148eafbacbedefab04b3a9c3e6f` | `83c9ddfa945be64c2147900aed43d1e9b71ef74adf2eb8bf714b97eb3c41ccde` |
| C2 CAD-Recode | `405e14c3296fcfd0d00a2f9aaa9529c58888e4cbf39262314b18c35cf4ae5e47` | `54d52d5b8ad90ec89e5f4b80f4a784b04e9cf7f4fbe1a445c83c55328e2a6409` |
| Vision2Code | `37b49d3082be853bb1aa6b52a11a97cc8ce6675481da290c8749483f4888fc7d` | `c6d38a2f1aa68a549f204466a3c18ed562f4af258ddcb1c457d82c6d9dac6f08` |
