# arris-gym

A Python library that runs model-written CAD programs on the `arris` B-Rep
kernel in a sandbox, returns a typed outcome for every program, and scores the
result against a target: exact, deterministic, every failure counted. It speaks
`arris.build` and a CadQuery-compatible subset. Benchmark harnesses and RL
training loops are built on top of it. It belongs to the `arris-labs` family and
depends on the `arris` wheel only.

Read in this order: `SEED.md` (charter, competition, stack, the decisions
taken at kickoff), `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, `docs/adr/`, then
the rules in `.agents/rules/*.md` (git, docs lifecycle, gym) — Claude Code
loads them automatically via `.claude/rules`; any other agent reads them here.
`docs/ARRIS_API.md` is what the pinned wheel offers. `GLOSSARY.md` holds the
project's words, one meaning each: use them as written. Skills live in
`.agents/skills/` (same symlink arrangement): the idea → plan → work →
retire → close-cycle pipeline, `inspect` for seeing a part, and for the
human `/next`, `/handoff` and `/retro`.

## Setup (once per clone)

```sh
git config core.hooksPath .githooks   # the gate (tools/gate.sh) before every commit that touches code
uv sync                               # the locked environment, Python 3.12
```

On Linux x86-64 with system CPython 3.12 at `/usr/bin/python3.12`, run
`uv sync --locked --project tools/oracle --python /usr/bin/python3.12` to enable
the gate's offline oracle worker tests locally. Both CI
architectures run the gate on Ubuntu 24.04. The x86-64 job also syncs the
oracle environment because the locked `nlopt==2.7.1` provides only an x86-64
Linux wheel.

## Current state

**C1 closed** (2026-11-10). The sandbox, `cq` subset, oracle, fidelity and
scoring run end to end, and the 300-program rescore reproduces on x86-64
and aarch64 (ADR-0001 to ADR-0011). **0.1.0 published** (2026-11-10).
**C2 closed** (2026-11-28). On arris 0.12.0, reach is 15,656/17,900 on
BenchCAD and 968/968 on CAD-Recode, with zero in-subset `cq_bug` rows,
unclassified rows and timeouts, and matching fidelity digests on both
architectures (ADR-0030). **0.4.1 published** (2026-12-13).
**C3 closed** (2026-12-18). The BenchCAD, CAD-Recode and Cadrille
[replays](docs/ROADMAP.md#c3--re-scored-benchmarks) reproduce on both
architectures and count every frozen input, with zero unclassified fidelity
rows on arris 0.14.0 (ADR-0031 to ADR-0059).
**0.5.0 published** (2026-12-18). **0.5.1 tagged** (2026-12-24).
**C4 open.** On arris 0.15.0 all frozen replays reproduce on x86-64 and
aarch64, and the cylinder and plate probes confirm per-face world trim
images, but grading version 2 still credits 0/5 pending proof across regions.
[Grader acceptance and editability remain open](docs/ROADMAP.md#c4--editability-and-b-rep-reconstruction).

## Rules that are not derivable from the code

- `run` never raises on a program; every program gets a status, every
  aggregate counts every failure, and the kernel's words stay verbatim.
  Same program, same bits on every machine. Details: `.agents/rules/gym.md`.
- A program is hostile input: it runs only in a program worker, on a fresh
  model (ADR-0001). The process is the boundary.
- `sandbox`, `reward` and `cq` never import `train`, `rescore` or `tools/`;
  `cq` imports only `arris`. CadQuery and OCP live only in `tools/oracle/`, run
  and never imported; `cq` never moves into the `arris` repository.
- Every failure becomes a fixture; acceptance is numbers (statuses, measures,
  rewards, fidelity rows, digests), never a picture. The agent looks at a part
  itself with the `inspect` skill; the human has no better view of it.
- Decisions go in `docs/adr/`; `⚠ OPEN:` in a doc marks a deferred one.
  Kickoff decisions are in `SEED.md` §9 and are not re-litigated.
- Update this file's "Current state" when a milestone lands; keep it under
  ~15 lines — the roadmap holds the detail.
- Backlog line → `/idea` (brainstorm, `docs/ideas/`) → `/plan` (todo,
  `docs/plans/`) → `/work` (one step, one commit) → `/retire-plan` (the
  diff reviewed against the plan, docs updated, plan deleted);
  `/close-cycle` at a roadmap boundary. Not every idea becomes a plan.
  Details: `.agents/rules/docs-lifecycle.md`.
- `/work <slug>` with no step **conducts** the plan and retires it.
  Follow the work skill's *Conduct* section for subagent batching and tiers.
  Wait for gates and CI through background completion notifications.
- Trunk-based git, `main` always green, commit per plan step, never push
  or publish unasked: `.agents/rules/git.md`. `main` carries the next
  version with `.dev0`. A change a consumer would notice writes its
  `CHANGELOG.md` bullet under `Unreleased` in the same commit.
- arris asks go to `../arris/docs/ideas/` (relative to this repo's root,
  not to the shell's cwd); no arris code is edited from here.
  Do not read `../arrix` for anything in this project.
