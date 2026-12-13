# ADR-0050. Checker failures preserve the diagnostic body

- Status: accepted
- Date: 2026-12-13
- Clarifies the failure contract in [ADR-0048](0048-admit-verified-compound-step-targets.md).

## Context

ADR-0048 says that no failure delivers a target body. The existing
[TargetResult contract](../../src/arris_gym/sandbox/outcome.py) also
promises the complete serialized body when the independent checker
rejects it. Callers need to distinguish evidence for diagnosis from
a target they can score.

## Decision

Only an `ok` target has measures and can reach scoring. On `checker_fail`,
keep the complete serialized body, message and violations for diagnosis.
Every other failure returns no body. A reader never returns a subset of
the pieces. These rules apply to both single-solid and compound inputs.
[Checker failure test](../../tests/test_target.py#L543)

## Consequences

The [re-scored table](../../src/arris_gym/rescore/_rescore.py) retains
the diagnostic body hash. For a successful candidate, a failed target
check ends the pair at the target stage with reward −1. A program
failure still takes precedence.

## Alternatives considered

Discarding the diagnostic bytes would break the existing result contract.
Using the presence of a body alone to decide eligibility would admit a
body the checker rejected.
