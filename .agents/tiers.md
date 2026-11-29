# Tiers: which model executes a plan step

A plan step's complexity grade (`docs/plans/TEMPLATE.md`) is its **tier**:
the class of model that executes it.

| Tier | Grade | The step |
| --- | --- | --- |
| 1 | **[1]** routine | the design says exactly what to write; the tests are mechanical |
| 2 | **[2]** careful | a numeric, geometric or semantic case to get right within a given design |
| 3 | **[3]** unproven | an algorithm, an isolation guarantee or a CadQuery semantic whose correctness is established here; any step whose test is a hostile program or that changes what a worker sends back |

A step runs on its grade's tier. A step that needs another tier than its
grade names it after the grade, `**[1, tier 3]**`: a small step that needs
the strongest reasoning. Plans, skills and ADRs name tiers, never a model;
which model a tier is belongs to the tables below, one per harness, and a
model update is an edit of one row.

## Claude Code

| Tier | Model | Effort |
| --- | --- | --- |
| 1 | `haiku 5.5` | `medium` |
| 2 | `sonnet 5.5` | `medium` |
| 3 | `opus 5.5` | `medium` |

The conductor (`/work` with no range) starts a step with the Agent tool.
Use the model and effort listed for the step's tier.

The conductor needs no tier of its own: it starts steps, checks what
landed and runs `/retire-plan`, whose review and hard fixes are
subagents. Tier 2 is enough. The same holds for a `/close-cycle` session,
whose review is a subagent.

## Codex (OpenAI models)

| Tier | Model | Reasoning effort |
| --- | --- | --- |
| 1 | `gpt-6.2-sol` | `low` |
| 2 | `gpt-6.2-sol` | `medium` |
| 3 | `gpt-6.2-sol` | `high` |

The conductor uses `spawn_agent` with `fork_turns: "none"` and the
`model` and `reasoning_effort` for the batch or review tier. Give the
fresh agent the step or review scope, the plan and skill paths, and the
hand-back requirements. The agent that starts the gate waits for its exit
status and reports it at hand-back. If the agent hands back a staged
commit, the conductor starts its gate and collects the exit status.

## Other harnesses

A harness gets its table here when it first runs a plan. One whose
subagents cannot be given a model runs a plan's steps one at a time, each
in a fresh session started on the tier's model.
