# Idea: Split the offline commit gate

- Status: Accepted (A)
- Raised: 2026-12-15
- Prompt (verbatim from the human): "$idea split-gate"

## Problem

Every code commit waits for the offline gate. At `4124ca99`, one green
local x86-64 run with warm caches and the oracle installed took **16m 31s**
by the stage timers. Reproduce with
`PYTEST_ADDOPTS=--durations=15 tools/gate.sh`.

| Stage | Seconds | Outcome |
| --- | ---: | --- |
| First 14 stages through decoder mypy | 3 | All green |
| Non-oracle pytest | 910 | 5,613 passed, 133 skipped, 72 xfailed |
| Offline oracle pytest | 78 | 66 passed, 2 xfailed |

Five calls in [the compound regressions](../../tests/test_benchcad_compound_replay.py)
took 280.16 s together. The worm screw alone took 149.70 s, followed by
the torus link (52.28), torsion spring (44.30), knob (25.45) and flat
link (8.43). Even perfect scheduling leaves a single call longer than
a minute at this speed. Separating just these five still leaves about
630 s of serial non-oracle work. These are local observations. Neither
CI speed nor parallel speedup has been measured here.

## Constraints it runs into

- [Git rules](../../.agents/rules/git.md) require an ADR once the gate
  exceeds a minute. The [hook](../../.githooks/pre-commit) and both
  [CI architectures](../../.github/workflows/ci.yml) run the same
  [gate](../../tools/gate.sh). Keep every stage and report every failure.
- Keep `not oracle` and `oracle and not external` from the current gate.
  The latter runs with the synced interpreter on x86-64 CI and collects
  only where absent, including aarch64 CI. Keep strict xfails and offline
  fixtures ([testing rules](../../.agents/rules/gym.md), ADR-0005).
- Preserve worker isolation (ADRs 0001, 0002, 0004 and 0013), the
  [layer rule](../ARCHITECTURE.md) and ADR-0049's
  single-worker compound replay and deadlines. Independent pytest
  processes can still compete for memory and CPU. Keep full corpus
  comparisons separate (ADR-0030).
- This is tooling during [C3](../ROADMAP.md#c3--re-scored-benchmarks).
  No change to [SEED](../../SEED.md) scope, public API, reward version
  or digests. In the [glossary](../../GLOSSARY.md), a *job* is one
  worker's run. A pytest group can exercise many jobs. No new term needed.

## Options

### A — Run fixed groups of test modules concurrently

Keep the first 14 stages and the oracle stage serial. Within non-oracle
pytest, give the compound module its own group and balance the others
using measured module times. Keep module fixtures together. Assign new
modules to a default group automatically. Use separate processes and
temporary and cache directories, with a measured concurrency cap per
machine. Group membership stays fixed across runs. Print failures as
groups finish and summarize in stable order. Cost **4–6 plan steps**.
The compound module sets a floor of at least 280 s on this sample.
Groups can drift out of balance as tests grow.

### B — Schedule individual tests dynamically

A process pool can spread the five slow calls across CPUs. It can also
repeat expensive module setup, change ordering and increase peak memory.
The reward digest fixture alone took 20.52 s to set up. Dynamic scheduling
makes contention failures harder to reproduce. Cost **6–8 plan steps**.

### C — Split the output and keep execution serial

Report a quick group first and the expensive regressions separately.
This improves feedback on failures without introducing contention.
Successful commits still pay the full cost. Cost **2–3 plan steps**.

### D — Do nothing

Zero steps. Keep the observed wait and leave the git rule unmet.

## Recommendation

Choose **A**. Propose an ADR that keeps one required gate and splits
non-oracle pytest inside it. Use the minute as the trigger for splitting.
Report time to first failure separately from time to green.

Require the groups' collected test IDs to cover the serial selection
exactly once. A missing result, duplicate, collection error or failed
process makes the gate red. Compare per-test outcomes, including skips
and strict xfails, and existing digest assertions against serial runs on
each architecture with the same environment. Require repeated faster
green runs on both architectures without new timeouts or relaxed limits.
If contention defeats that comparison, prefer C. Reconsider B if a
single module dominates after the split.

## Decision for the human

### Round 1

❓ **Q1 — Scheduling** — Adopt A, or prefer B, C or D?

➡️ **A** keeps shared fixtures together and targets the 910-second stage.

❓ **Q2 — Timing criterion** — Use A, repeated improvement over serial
on both architectures, or B, a fixed wall-time target you specify?

➡️ **A** accounts for machine speed and the 150-second worm screw.

An ADR is required for the split. *Later* — none.

## Decision

Round 1, 2026-12-15 — the human answered “yes” to both questions.

- **Q1 — A.** Run fixed groups of non-oracle pytest modules concurrently.
  Keep every check required and preserve shared module fixtures.
- **Q2 — A.** Require repeated improvement over serial execution on both
  x86-64 and aarch64 with identical test outcomes and unchanged digests.
