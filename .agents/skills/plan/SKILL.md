---
name: plan
description: Write an executable plan under docs/plans/ from the template — commit-sized checkbox steps, acceptance fixtures, design deltas including public-API changes, docs-to-update list — for a feature, refactor, or milestone. Use when the human says "plan", "let's do", "implement", names a milestone ("plan M0"), or accepts an idea's recommendation. Reads the idea file if one exists and absorbs it. Never starts executing.
argument-hint: <slug | milestone | accepted idea slug>
---

# /plan — from decision to todo

A plan is a todo the agent can execute step by step with a commit per step,
and the human can read in two minutes: under ~150 lines and ~10 steps.

1. **Check the limit.** `ls docs/plans/` — two active plans (excluding
   `TEMPLATE.md`) means stop and ask which to retire first.
2. **Gather.** Read `docs/ROADMAP.md` for the milestone's in/out/accept
   lists, the design docs the work touches, the relevant ADRs,
   `.agents/rules/gym.md`, `GLOSSARY.md`, `docs/ARRIS_API.md` for what the
   pinned wheel offers, and `docs/ideas/<slug>.md` if the plan comes from an
   idea.
3. **Size it.** Work that will not fit ~10 steps is split into milestone
   plans, each with an acceptance of its own, riskiest first. Write only
   the first now, and list the others in its *Non-goals* as one line each.
4. **Absorb the idea.** Its decision becomes the plan's *Goal* and *Design
   deltas*, and the header cites `Idea: docs/ideas/<slug>.md (absorbed)`.
   The whole idea absorbed: delete the file in the same change (git keeps
   it). Only part of it: cut the file down to the rest and set `Status:
   Accepted (<option>); <part> absorbed by plans/<slug>`.
5. **Write `docs/plans/<slug>.md`** from `docs/plans/TEMPLATE.md`:
   - *Goal* is one paragraph of what is true when done; *Non-goals* fence the
     scope; overflow past the milestone's "out" list goes to
     `docs/BACKLOG.md`.
   - Carry forward measurements from the idea with the revision, environment,
     command, result and evidence path. Say whether acceptance requires a
     fresh measurement.
   - *Design deltas* name each design doc section, public type and
     signature, and module boundary that changes. A non-obvious decision
     becomes an ADR — list it as a step. A `⚠ OPEN:` in a design doc that
     this plan closes is listed here with the ADR that closes it. A new
     term is named with its glossary entry. A plan that admits a name (a
     method, a form) greps `tests/`, `src/` and `docs/` for that name used as
     an "unsupported" example and lists the hits: each is moved in the lift's
     commit, and *Acceptance* never says an existing fixture passes
     "unchanged" while one of them is on the list. A numeric constant the plan
     cannot derive in closed form (a timeout, a tolerance, a reward weight)
     is written "measured by step N", and that step is graded [2] or higher.
   - *Steps* are commit-sized: each has an observable result and its own
     test or fixture, could be reverted alone, and is a few lines long (its
     detail lives in *Design deltas* or its ADR). Order them so the riskiest
     unknown retires first — here that is almost always the case nobody has
     proven yet (an isolation guarantee, a CadQuery semantic, a digest across
     machines), not the API around it. A step that adds a status, a `cq` call
     or a metric brings its fixture with its expected values. Every step
     carries a complexity grade, which is also its tier, the model that
     executes it (`.agents/tiers.md`); a step that needs another tier names
     it, `**[1, tier 3]**`, never a model. State the scale once, above the
     list: **[1]** routine, the design says exactly what to write and the
     tests are mechanical; **[2]** careful, a numeric, geometric or semantic
     case to get right within a given design; **[3]** unproven, an algorithm,
     an isolation guarantee or a CadQuery semantic whose correctness has to
     be established here. A step that settles a rule the design leaves open
     (how an ambiguous selector maps, what a multi-solid result scores) is
     [3]. A step that establishes a concurrency guarantee for stopping paid
     dispatch is [3]. A step that adds or changes a paid dispatch stop uses
     a recording transport to check that an overage during the next
     reservation write or while a reserved request is queued prevents
     that request from reaching the transport. Through the wired command,
     inject a response reporting numeric usage above the reservation with
     an unrelated schema error. Assert that no further request reaches the
     transport, including after journal recovery. Put these tests before
     the live run. A step that adds a public operation or a path program
     text reaches brings its `hypothesis` property. A step whose only test is a CI run
     (another runner, a workflow) carries **[CI]** after its grade: it needs
     a push, so the plan's header says it runs on `plan/<slug>`. A step
     that needs a run past 110 s (a corpus-wide pass, a tool over every
     row) carries **[conductor-run]**: the conductor runs it in the
     background and a subagent's step records its outputs (`/work`), or the
     tool takes a `--stem` filter in an earlier step. When a command gains
     a diagnostic selection, put a test in the introducing step that uses
     the full command's inputs with the selection. For oracle replay, pass
     `--slice` with the pinned oracle reports and a verdict file that also
     names an unselected corpus stem.
   - When admission or credit depends on a new exactness claim, schedule
     an independent review of the proof and potential counterexamples before
     freezing expectations or starting native CI. Check each independent
     direction of subdivision and every conversion from a rounded value
     to an exact one.
   - When process isolation or cleanup depends on a wrapper, test the
     outermost command in the step that wires it in. Interrupt it with live
     descendants and verify they exit before expensive acceptance runs.
   - *Acceptance* is an executable fixture run, ideally the milestone's own:
     which fixtures, which numbers (statuses, measures, rewards, fidelity
     rows, digests), which property tests. If a known corpus row is close to
     the proposed deadline, time that slice on each target runner at the
     intended worker count before starting the full matrix.
   - *Docs to update* is written now, while the deltas are fresh — it is
     what `/retire-plan` executes; `GLOSSARY.md` is on it when a term is
     new. Docstrings on new public items are part of the steps.
   - *Open questions* carry `⚠ OPEN:` items, each with who decides and by
     which step. The agent decides by default — a timeout, a tolerance, a
     rescope inside the plan, adding to or trimming what the request named
     when the reach curve or an ADR decides it — and records its pick and the reason. The
     human decides only a change to a cycle's scope on the roadmap, to the
     project's positioning, or what publishes or costs money (a paid model's
     API run included).
6. Count the lines (`wc -l`); past ~150, move step detail into the deltas
   or split as in 3. Run `tools/glossary-avoid.py` on the plan and replace
   each hit that names one of arris-gym's concepts by its term: the plan's
   words become the ADR's, and an ADR is append-only.
7. Reply with the step list and the open questions, then **stop**. The
   human edits the plan before `/work` starts it. The plan links the idea's
   decision (and its ADR) as settled; code and branches wait for `/work`.

`$ARGUMENTS`
