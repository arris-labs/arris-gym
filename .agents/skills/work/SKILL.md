---
name: work
description: Execute an active plan, a commit per step — given steps in this session, or with none the whole plan via subagents, then its retirement.
disable-model-invocation: true
argument-hint: <plan slug> [step number or range]
---

# /work — one step, one commit

`/work <slug> step N` (or `N-M`) works those steps in this session, by
*Do*. `/work` with no step, slug or not (no slug: the one active plan, or
ask which if two), **conducts** the whole rest of the plan by *Conduct*,
then retires it. Follow *Conduct* for batch boundaries and subagent tiers.
The conductor's turn continues after each checked hand-back. It stops early only for
what *Conduct* names (an external action awaiting the human, a human-only
question, a second miss). Reporting after one step and waiting for another
`/work` is a bug.

## Do

1. Open `docs/plans/<slug>.md`; target the first unchecked step or the
   given range. Re-read its *Design deltas* and any `⚠ OPEN:` naming it.
   Before requesting CI authorization, list every unchecked **[CI]** step
   in the plan with its refs (including diagnostic refs), pushes, workflows
   and anticipated reruns. Check them against existing authorization and
   ask once for all outstanding actions. Respect any narrower approval.
   State which actions the human will take and which the agent may take. Continue
   authorized local preparation while approval is pending. If a needed
   action falls outside the approved scope, ask about that action.
   When the normal checkout is clean and idle, use it to prepare the
   authorized CI ref. Return to `main` after preparing the ref.
   Before the first paid call, verify that the step adding or changing
   the paid dispatch stop has committed with a green gate, including
   offline tests for an overage during reservation and while a reserved
   request is queued. Verify that the command also stops all further sends
   when a response reports numeric usage above the reservation but fails
   schema validation elsewhere, both immediately and after journal recovery.
2. Implement the step with its test or fixture (each guarantee a docstring
   or ADR states, such as a round-trip, an order or "independent of X", gets
   a test that tries to break it, a `hypothesis` property for a round-trip), the docs it changes and a
   docstring on every new public item. An `arris` name comes from
   `docs/ARRIS_API.md`, never from memory. A new status brings a program that
   reaches it; a new `cq` call brings its fidelity row; a new metric brings
   its closed-form test; a new path program text reaches brings its
   `hypothesis` property. A lift that admits a new context (what a stack
   holds, a pending wire, a result kind) runs the subset's other operations
   in that context on both sides; each that disagrees is refused, with its
   fixture, in the same commit. Before committing a corpus replay, list each
   unexpected failure class and disagreement alongside its regression fixture.
   Reduce and commit any missing cases in that step following
   `.agents/rules/gym.md`. Include the fixture links in the hand-back.
   An ADR or design doc the step writes is run through
   `tools/glossary-avoid.py` (an ADR keeps its words for good). A new public
   item is in the plan's *Design deltas* (add it if missing) and its new word
   gets its `GLOSSARY.md` entry, in the same commit.
3. Run the step's own tests (`uv run pytest tests/<file>`) and `uv run ruff
   format`. Start a run expected past a minute as a background job and
   continue independent work (`.agents/rules/git.md`). A subagent without
   background completion keeps foreground probes within 110 s and splits
   longer probes. Start a `git commit` that runs the gate in the background
   without a shell timeout and collect its exit status. A subagent that
   cannot receive completion hands the staged commit to the conductor.
   A whole-corpus re-run belongs to the conductor and runs in the background.
   Before committing corpus pins, review failure counts by stage, status
   and exact diagnostic, including singletons. For CAD-Recode and Cadrille
   run `python3 tools/replay_failures.py DIR/rows.jsonl`. Inspect examples
   of new failures and commit any required regression fixtures with the pins.
   Before replacing BenchCAD compound, CAD-Recode or Cadrille replay pins,
   run `python3 tools/replay_diff.py OLD NEW --details FILE` on each pair of
   `replay.json` or `rows.jsonl` files. Use a fresh details file in `.scratch/`.
   Record the version-only and payload counts in the pin report and trace
   changed body hashes, diagnostics, measures and score terms before committing.
   For a change to what a program builds or scores, look at the result
   (`inspect` skill) before trusting a green test.
4. Read your own `git diff --cached` against `.agents/review.md` and
   `.agents/rules/gym.md` before committing: a status decided from a
   message's wording, an aggregate over survivors, a tolerance literal, a
   `set` reaching a result, a public item nothing calls or tests, a test
   whose input or assertion got weaker while its name and docstring keep the
   old claim. A weakened test is a plan open question, never a quiet edit.
   Also: a sentence in a doc or docstring ("faces match the oracle") is
   checked against the fixture that proves it, and a fixture a README says
   has a recorded oracle report has its `oracle.json`; a doc that says a
   file is tool-written is checked by regenerating the file byte-identical,
   and a hand edit becomes a tool option. Every boundary value, refusal
   message or "see fixture X" the diff states names the fixture that
   exercises it (`tools/check-fixtures.sh` catches a missing slug cited under
   `src/`), and new message text is grepped against `GLOSSARY.md`'s _Avoid_
   words.
5. Commit `type(scope): summary (plans/<slug> step N)` with the box ticked
   in the same commit. For steps that require an ADR, verify the decision
   and its index entry before ticking the step. The commit body says why,
   cites docs/ADRs and names any public type or signature changed. A commit
   that repairs an earlier step names that step, never the step in hand.
6. A step that shows the plan is wrong edits the plan in that commit and
   says so; a rescope inside the plan is the agent's to decide, written as
   *Settled* with its reason, and the work goes on. A *Settled* note never
   narrows what the acceptance proves and never reshapes a fixture to avoid
   an outcome: a result that varies between runs breaks the determinism
   rule, becomes an xfail `regression/` fixture, and is an open question. A failure that resists
   a first fix gets the `inspect` skill's diagnosis loop (a red loop, then
   ranked hypotheses) before any theory. A failure outside the step's
   scope becomes an xfail `regression/` fixture in the same step; its fix
   is a backlog line.
7. Reply: what landed, the commit, anything surprising. Then list every
   remaining unchecked step, one line each — number, `[weight]`, short
   title, what it depends on — mark the next, and end with `/work <slug>
   step N` (or `N-M`). Stop unless a range was requested.

## Keep to

- One step per commit, its box ticked only when its test ran.
- Start one background wait per gate, test run or CI run and use its
  completion notification. If the harness has no notification, use a
  blocking wait on the existing job. In Codex, use
  `tools.write_stdin({session_id, chars: "", yield_time_ms: 300000})`
  inside `functions.exec`. If the cell yields, resume it with
  `functions.wait({cell_id, yield_time_ms: 300000})`. For a hand-back,
  call `wait_agent` with `timeout_ms: 600000`. A message wakes it early.
  Shorten a wait only when another scheduled action is due.
- For a long replay matrix, name the job likely to finish last, estimate
  completion from prior timings when available and give the next update time.
  Schedule progress updates every 10–15 minutes while waiting. Reuse the
  existing watcher and revise the estimate as results arrive.
- A failing hook is fixed, or the step stops and says why; `--no-verify`
  is never the way past it.
- A case that will not pass with the design as written is an open question
  in the plan, never a widened tolerance, a raised timeout, a `case _:` over
  `Status`, a dropped row or a fallback path.
- An open question, a fork between designs or a rescope is the agent's,
  whoever the plan names: take the recommended option, write it as
  *Settled* with its reason, and go on. Only a push, publish, branch, a
  change to the plan's acceptance, spending money or a product question
  (what arris-gym offers its callers) waits for the human.

## Conduct

1. Read the plan; for each unchecked step note its tier: its grade, or the
   tier it names (`**[1, tier 3]**`). Confirm the **[CI]** authorization as
   in *Do*. The conductor handles approved external actions and watches the
   resulting runs. Apply the paid dispatch checks in *Do* before starting
   live calls. For pending live runs, recover the approved budget, prior
   reservations, required proxy and credential source from the handoff.
   If connection details are missing, check `.agents/local.md` when present
   for the proxy and credential source path. This ignored file grants no
   spending or push authorization. Keep credential values out of the file,
   prompts and hand-backs. Pause at an action that
   still needs the human. When pausing for external approval, record the
   prepared commit, worktree, completed checks and remaining authorization
   in the active plan. On resumption, inspect that commit before preparing
   another. Tell the human which step resumes and that the run continues
   through retirement unless another stop applies.
2. Group the steps in order into **batches**: up to 3 consecutive steps
   whose tier is 1 or 2 share one subagent (one context), on the highest
   tier among them. A tier-3 step is always a batch of its own and ends the
   batch before it; a **[CI]** step is never batched. At each transition,
   report completed steps, the next batch and tier, and any remaining
   external stop. Flag substantial runtime overruns as soon as they become
   apparent. Start one fresh
   subagent per batch on its tier (`.agents/tiers.md` says how in this
   harness), and wait for its hand-back: the harness delivers it, never a
   poll. Its prompt: "Work step N (or steps N-M, in order) of
   `docs/plans/<slug>.md` in this checkout by *Do* in
   `.agents/skills/work/SKILL.md`, only those steps, one commit per step
   (each step's box ticked in its own commit). Stage with `git add <paths>`.
   Follow *Do* for the background commit and its exit status. If you cannot
   receive completion, hand back the staged paths, the exact commit message
   and any batch steps still pending. Otherwise return the commit id,
   gate exit status and anything surprising, or the question that stopped
   you." A step that
   needs a run over 110 s (a corpus re-run) is split in the plan. The
   conductor runs it in the background and a subagent records its outputs
   in the next step. The conductor writes no code and alone talks to the human.
3. On a staged hand-back, verify the index and start the commit in the
   background. Wait for the hook's exit status before resuming any remaining
   batch steps. On each hand-back, check what landed: one commit per step of the
   batch, each naming `(plans/<slug> step N)`, every step ticked, `git
   status` is clean. Read `git diff <batch base> -- docs/plans/<slug>.md`
   too: each new *Settled* note is judged against the list below whether or
   not the hand-back mentions it. Then read its surprises: a hand-back that widens a
   tolerance, weakens an assertion, drops a row from an aggregate, or lands
   an acceptance item other than as the plan words it (a unit test for its
   fixture) has **not landed**, however it is phrased ("may deserve a
   note", "say if you want more"): a case that fails at the default is an
   xfail regression fixture (`gym.md`), never a looser expectation.
   - A question only the human may answer: stop and relay it.
   - Not landed for any other reason: one fresh subagent one tier up (3
     stays 3) gets the steps that did not land (as its own batch under the
     same rule) and the first one's report; a second miss stops the
     conductor with both reports.
4. After the last box, retire the plan in this session by
   `.agents/skills/retire-plan/SKILL.md`; its review subagent runs on tier
   3. A hard finding goes to a fresh subagent on the tier of the step it
   repairs. The conductor commits the retirement and any staged steps
   handed back for the gate.
   If the plan explicitly permits deferral and its required evidence and
   follow-ups have landed, retire the completed plan and keep any unmet
   milestone acceptance criteria open in `docs/ROADMAP.md`.
5. Reply as *Do*'s step 7 does, one line per step conducted (its commit,
   its tier, its batch, anything surprising), then the retirement's reply.

`$ARGUMENTS`
