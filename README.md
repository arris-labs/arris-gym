# arris-gym

Run and score model-written CAD programs with deterministic rewards and
typed outcomes.

`arris-gym` is a Python library. It runs model-written CAD programs on the
[`arris`](https://pypi.org/project/arris/) B-Rep kernel in a sandbox, returns a
typed outcome for every program, and scores the result against a target. It
speaks `arris.build` and a CadQuery-compatible subset for programs from public
CAD-code benchmarks and models. MIT OR Apache-2.0.

## Quick start

**Pre-alpha.** The public API can change between minor releases. Requires
Python 3.12+ on Linux (x86-64 or AArch64) with user namespaces, Landlock,
`mount_setattr` and seccomp.

```sh
python -m pip install arris-gym
```

Run the same box twice and score the second result against the first.
The program's `cadquery` import uses the built-in subset.

```python
import arris_gym as ag

program = """\
import cadquery as cq
result = cq.Workplane("XY").box(10, 8, 6)
"""
target = ag.run(program, dialect="cq")
assert target.body is not None, target.message
result = ag.run(program, dialect="cq", timeout=5.0)

s = ag.score(result, target.body)
print(result.status, result.message)
print(s.reward, s.iou, s.iou_route, s.field)
```

## What you can run

- `run`, `run_many` and `Sandbox` execute a program in the `arris` dialect or
  the `cq` subset in an isolated worker and return a frozen `ExecResult` with
  one of eight statuses. The sandbox caches results and `digest` hashes
  them in order.
- `score` gives every result a reward. A successful score includes IoU,
  surface, measures and topology terms alongside BenchCAD's voxel IoU and
  Chamfer metrics. The reward's IoU uses B-Rep interference where the kernel
  answers and seeded mesh sampling otherwise.
- `read_target` can combine separated pieces from one STEP part into a
  single target after checking their placement and geometry. Touching or
  overlapping pieces return `runtime`.
- `arris-gym census --corpus benchcad` and `--corpus cadrecode` count the API
  forms and compute static reach without running the programs. From a
  repository checkout, `arris-gym rescore benchcad` scores a 300-program
  slice against committed STEP targets from CadQuery. Use
  `arris-gym rescore benchcad --score-timeout SECONDS` to set the deadline
  per score worker, which defaults to 30 seconds. `--program-timeout SECONDS`
  covers execution and body validation together (default 5 seconds). To use the
  CI settings, run `arris-gym rescore benchcad --workers 4 --program-timeout 15 --score-timeout 60`.
  These commands need the `arris-gym[corpus]` extra.

The CadQuery subset covers workplane and sketch operations, booleans,
axis selectors, drilling, blends and supported loft, draft and shell forms.
It also supports explicit drawing planes and selected standalone solid and
polygon-wire operations.
`arris_gym.cq.subset()` lists the declared forms and selectors. Calls outside
the subset, including CadQuery STEP export, return `unsupported_api`.
The library provides execution and scoring for external training loops.
[Supported forms][forms] · [Changelog][changelog]

## Benchmark results

### How often does Gym agree with CadQuery?

**Reach** counts programs whose API forms, selectors and result conventions
the census identifies as supported. **Agreement**
compares execution outcomes against frozen CadQuery reports. When both
runs succeed, solid counts must match and volume, area, centroid and
bounds must fall within the [agreement tolerances][tolerances].
Two ordinary failures can also agree. All percentages use every program
in the corpus.

| Corpus | Programs | Reach | Agreement on arris 0.13.0 | Agreement on arris 0.14.0 |
|---|---:|---:|---:|---:|
| [BenchCAD][benchcad] | 17,900 | 15,656 (87.5%) | 12,824 (71.6%) | 13,106 (73.2%) |
| [CAD-Recode validation][cadrecode] | 968 | 968 (100%) | 916 (94.6%) | 918 (94.8%) |

The [replay][replay] reproduced the same results on x86-64 and AArch64
with zero timeouts and zero unclassified rows. As a separate check of the
scorer, all 300 BenchCAD self-comparisons returned exact IoU 1.

### How many model predictions can both graders score?

Across 720 frozen BenchCAD Vision2Code records, BenchCAD scored 310.
Gym also scored **300 of those 310 (96.8%)**. Both graders reported
positive normalized voxel IoU for 278 predictions. Gym had zero timeouts.
[Full replay][vision]

For the [matched experiment][matched], each model got one attempt on the
same 30 tasks. These results use the [arris 0.14.0 replay][data]. Even a
small overlap counts as positive IoU. [Mean Gym reward][reward] measures
shape similarity and includes penalties for failures across all 30 attempts.
The small sample and different token budgets limit model comparisons.

| Model | Attempts | BenchCAD scored | Both scored | Both IoUs positive | Mean Gym reward |
|---|---:|---:|---:|---:|---:|
| GPT-6 Luna | 30 | 29 | 23 | 11 | -0.0322 |
| GPT-6.1 Terra | 30 | 30 | 30 | 29 | 0.2168 |
| GPT-6.2 Astra | 30 | 30 | 30 | 29 | 0.2074 |
| GPT-6.2 Sol | 30 | 30 | 30 | 29 | 0.2028 |
| Ternary-Bonsai-2.5-27B | 30 | 10 | 10 | 10 | -0.6058 |
| Qwen3-VL-4B-Instruct | 30 | 0 | 0 | 0 | -1.0000 |

### Which multi-piece STEP targets can Gym read?

In the [compound STEP replay][compound], Gym verified 86 of 827 targets.
Of those, 83 also passed BenchCAD's preflight checks. The replay used a
1,800-second deadline per target and counted all 51 worker crashes.

### How often do both graders score point-cloud reconstructions?

On the 968-input CAD-Recode validation split, both graders returned IoU
for 25 original CAD-Recode predictions, 486 Cadrille SFT predictions and
673 Cadrille RL predictions. The Cadrille checkpoints share the same
input clouds. The original model uses its own cloud recipe. Both CI
architectures reproduced every row with zero timeouts.
[CAD-Recode replay][cadrecode-model] · [Cadrille replay][cadrille]

## Contributing

See [CONTRIBUTING.md][contributing].

## Licence

Dual-licensed under [MIT][mit] or [Apache-2.0][apache], at your option.

[forms]: https://github.com/arris-labs/arris-gym/blob/main/docs/ARCHITECTURE.md#dialects
[changelog]: https://github.com/arris-labs/arris-gym/blob/main/CHANGELOG.md
[benchcad]: https://github.com/arris-labs/arris-gym/blob/main/tests/fixtures/c2/benchcad/README.md#the-table
[cadrecode]: https://github.com/arris-labs/arris-gym/blob/main/tests/fixtures/c2/cadrecode/README.md#the-table
[contributing]: https://github.com/arris-labs/arris-gym/blob/main/CONTRIBUTING.md
[mit]: https://github.com/arris-labs/arris-gym/blob/main/LICENSE-MIT
[apache]: https://github.com/arris-labs/arris-gym/blob/main/LICENSE-APACHE
[replay]: https://github.com/arris-labs/arris-gym/blob/main/docs/reports/arris-0.14.0.md
[vision]: https://github.com/arris-labs/arris-gym/blob/main/docs/reports/arris-0.14.0.md#vision2code-replay
[matched]: https://github.com/arris-labs/arris-gym/blob/main/docs/reports/benchcad-vision2code-model-comparison.md
[compound]: https://github.com/arris-labs/arris-gym/blob/main/docs/reports/benchcad-compound-step-targets.md
[cadrecode-model]: https://github.com/arris-labs/arris-gym/blob/main/docs/reports/cadrecode-validation-model-rescoring.md
[cadrille]: https://github.com/arris-labs/arris-gym/blob/main/docs/reports/cadrille-validation-rescoring.md
[tolerances]: https://github.com/arris-labs/arris-gym/blob/main/docs/adr/0005-the-agreement-tolerance-is-set-from-a-calibration-set.md
[reward]: https://github.com/arris-labs/arris-gym/blob/main/docs/ARCHITECTURE.md#the-reward
[data]: https://github.com/arris-labs/arris-gym/blob/main/tests/fixtures/benchcad-vision2code/arris-0.14.0/replay.json
