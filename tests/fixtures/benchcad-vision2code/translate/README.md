# BenchCAD Vision2Code translation replay record

`replay.json` records the local before/after measurements. The keys are
cohort and arm, with the pilot and Qwen prompt probe arms named directly.
Each `inputs_sha256` hashes sorted-key UTF-8 JSON mapping every official
ID to its task, prediction metadata and upstream outcome from the
comparison rows. Task and prediction metadata include the frozen target
and program hashes. This compact record carries no additional predictions
or targets. The [pilot](../baseline/README.md),
[matched](../matched/README.md), [expansion](../expansion/README.md) and
[Qwen prompt probe](../qwen-prompt/README.md) fixtures carry the source,
licence and model attribution for all inputs.

Each arm records both Gym and comparison digests, paired and useful
counts, and timeout rows. `changed` maps each affected official ID to
its new statuses, first blocker and pair outcome. Every such record had
the before status `program/unsupported_api` naming `Workplane.translate`.

[Replay and verification commands](../../../../tools/benchcad/README.md#translation-replay) ·
[Before/after report](../../../../docs/reports/benchcad-vision2code-translate.md) ·
[Cross-architecture evidence](ci.md)
