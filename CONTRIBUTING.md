# Contributing

## Reports are the most useful contribution

A program that crashes arris-gym, gets the wrong status or scores wrongly is
worth more than any patch. Open an issue with the shortest program that shows
it, the full output, and what you expected. A report that reproduces becomes a
fixture in the test corpus and stays there once fixed.

## Code

arris-gym is developed under written rules that every change follows. Read
them before a pull request:

- [AGENTS.md](AGENTS.md): the project in one page, its setup, and where the
  rest lives;
- [.agents/rules/](.agents/rules/): the gym rules (`run` never raises, failures
  counted, determinism, the sandbox), git, and the docs lifecycle;
- [PROVENANCE.md](PROVENANCE.md): CadQuery is read for behaviour, never copied.

Set up the hook once per clone (`git config core.hooksPath .githooks`). For
anything larger than a fix, open a discussion first: the design may already
be settled in `docs/adr/`.

## Offline gate

Run `tools/gate.sh` after [setup](AGENTS.md#setup-once-per-clone). On
x86-64, the offline oracle tests also need `/usr/bin/bwrap` (Ubuntu
package `bubblewrap`). The hook and CI use the same gate.

[ADR-0056](docs/adr/0056-split-the-offline-gate-into-fixed-pytest-groups.md)
keeps modules together in three groups. Compound replay runs alone,
[eight long modules](tools/gate-groups.json) run together and every other
module, including a new one, runs in the default group. The scheduler
checks each test ID against independent collection and runs up to three
groups within CPU affinity. Set `ARRIS_GATE_CAP=1` to run one group at a time.
The native x86-64 CI gate uses that cap to keep concurrent test groups
from competing with deadline-bound geometry workers.

A failed group prints its log when it finishes. Check the fixed-order
summary and the evidence path printed by the gate for logs and reports.
The oracle stage still runs. Successful grouped runs remove their temporary
evidence. To keep it, set `ARRIS_GATE_EVIDENCE` to a fresh, short absolute
path under `/tmp` so test socket paths fit.

Use `ARRIS_GATE_MODE=serial tools/gate.sh` for the original single pytest
invocation. To compare both orders from a clean checkout, run
`uv run --locked python tools/compare_gate.py --out /tmp/gate-pairs`
with a fresh directory. Add `--profile` for a single serial run with
module timings. The **Compare offline gates** workflow runs both orders
on both architectures by manual dispatch. See the [timing report](docs/reports/split-gate.md).

To check a local comparison or an extracted CI artifact without rerunning
the gates, use `uv run --locked python tools/compare_gate.py --verify DIR --sha SHA`.
Use the directory containing `summary.json` for one architecture and the
full commit SHA from the run. The verifier checks the assignment digest,
stage logs, pytest reports, outcome files and both timing pairs. If the
assignments have changed, pass `--assignments` with the file from that commit.

## Licence

Unless you say otherwise, any contribution you submit for inclusion in
arris-gym is dual-licensed as MIT or Apache-2.0, as the project is, without
any additional terms or conditions.
