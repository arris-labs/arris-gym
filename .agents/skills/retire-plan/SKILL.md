---
name: retire-plan
description: Close a completed plan: verify, review its commits against the plan, update the docs, delete the plan.
argument-hint: <plan slug>
---

# /retire-plan — move the durable parts, delete the rest

Run by the human, or by `/work`'s conductor after a plan's last step.
Deletion is the "done" signal; anything worth keeping moves first.

## Do

1. **Verify.** Every step of `docs/plans/<slug>.md` ticked (never tick one
   here). Before a large replay, identify its worktree and output locations
   and check free space with `df -h` on the checkout and output filesystems.
   Start the plan's *Acceptance* runs in the background, plus the oracle's
   own run when the plan touched `tools/oracle/` or the fidelity table.
   Reuse the final step's green gate when its tested tree and environment
   match. Otherwise start `tools/gate.sh` in the background. Steps 2–4 run
   while those checks finish. If review changes code, use the repair
   commit's gate under the same rule and repeat any acceptance checks
   whose inputs changed. Wait for green results before the retirement
   commit. If a check fails, stop and report it.
   A plan whose diff reaches no code (`src/`, `tests/`, `pyproject.toml`,
   `uv.lock`, `tools/`, `.githooks/`) runs no gate and says so.
2. **Review the commits against the plan**, in one subagent on tier 3 (started once; both axes are its)
   (`.agents/tiers.md`) so it reads with fresh eyes. Give it the plan
   file, `.agents/review.md` (its brief, standards and how to read) and
   the plan's commits: `git log --format='%h %s' --grep='plans/<slug>'`.
   A harness that does not load `.agents/rules/` by itself also gives it
   `gym.md`. Report its findings by axis. Fix a hard finding in its own
   commit (`fix(scope): … (plans/<slug> step N)`, the repaired step's suffix; `review` only when no single step owns it), with a test seen
   failing on the unfixed code; a fix given to a subagent runs on the tier
   of the step it repairs. A judgement finding the
   agent decides on the charter's terms (`SEED.md`), stating the decision
   and its reason in the reply; only a product question waits for the
   human. One left for later is a backlog line. The retirement itself
   stays in this session and is never handed to a tier-3 subagent: only a
   decision that needs tier 3 goes to one, and it returns the decision.
3. Once the review's fixes have landed (a fixer works on the same tree),
   execute *Docs to update* line by line, present tense, no "as of this
   plan". A closed `⚠ OPEN:` gets its ADR now, listed in
   `docs/adr/README.md`.
4. **Drift check** every design doc the plan touched against the code;
   list the fixes in the reply.
5. `docs/ROADMAP.md`: update the status line; if the plan completes a
   milestone, say so.
6. `AGENTS.md` "Current state": one milestone-level sentence, under ~15
   lines.
7. `CHANGELOG.md` `## Unreleased`: the plan's bullets if a consumer would
   notice (`.agents/rules/git.md` §The changelog); every public type or
   signature the commit bodies name goes under `### Breaking` with its fix.
8. Deferred work: one line each in `docs/BACKLOG.md`. A measured need of the
   kernel is filed with arris as an idea in `../arris/docs/ideas/` (SEED.md
   §10.6), a file in that repository left for the human to commit there; no
   arris code is edited from here.
9. `git rm docs/plans/<slug>.md`; commit all as `docs: retire plan <slug>`,
   the body listing the docs updated.
10. End with **one recommended next step** from the roadmap's open lines,
    the other plan and the backlog: the skill and its argument, and one
    sentence on why. Suggest `/retro <slug>` first if the plan's sessions
    had friction worth mining.

Durable facts move to the design docs and ADRs; the plan itself is
deleted, not summarised or kept for reference — git has it.

`$ARGUMENTS`
