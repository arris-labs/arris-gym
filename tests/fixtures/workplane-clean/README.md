# Workplane clean controls

The through cut and compound have closed-form volume and area. The split
cylinder cap exercises direct edge selection, the unchanged caller branch
and a boundary that requires joining edge fragments. `split-unclean.py`
and `split-unclean-clean.py` run only in the oracle and expose its change
from five faces before cleanup to four after it.
[Decision and measured controls](../../../docs/adr/0040-cq-workplane-clean-unifies-selection-on-the-current-solid.md)

Run the constructed programs from the repository root.

```sh
mkdir -p .scratch
uv sync --locked --project tools/oracle
uv run --locked python tools/oracle_run.py tests/fixtures/workplane-clean/*.py \
  --workers 4 --out .scratch/workplane-clean-oracle.jsonl
```

`oracle.jsonl` stores the program basenames and oracle reports with
elapsed seconds omitted. The `split-fragment.py` oracle row describes the
edge selection, which has zero solids.

`vision2code-prefixes.jsonl` links the reviewed cylinder controls to the
original predictions by arm, official record ID and prediction SHA-256.
Each `before` and `after` field holds the oracle report with elapsed
seconds omitted. `gym_before` records the sandboxed cut's status, pinned
arris version, body hash, face count and fidelity outcome. The `next`
field names the next call that needs the cleanup result when there is
one.
[Reviewed cylinder controls](../benchcad-vision2code/cq-solid/ci.md#full-matrices)

To reconstruct a prefix, read the matching row in
`../benchcad-vision2code/<arm>/predictions.jsonl`. Parse its `program` with
`ast.parse` and find the unique `clean()` call in the module statement that
contains it. Keep the original lines before that statement. Append
`result = ` plus `ast.get_source_segment` of the `cut(...)` receiver for
`before`, or the whole `cut(...).clean()` call for `after`. Append a single
newline. Run both files with the locked oracle as above and check their
program SHA-256, measures and STEP data-section hashes against the row.
