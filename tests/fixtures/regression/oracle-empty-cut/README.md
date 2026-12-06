# Report an empty cut

Subtracting a box from itself leaves no material. The locked CadQuery
subtraction returns an empty compound with zero solids. The worker attempts
to measure it and exits when Open CASCADE raises `Bnd_Box is void`.
`tests/test_oracle_worker.py` separately verifies that the result has no
solids and strictly expects `no_result` from the worker on this program.
The evidence in `oracle.json` normalizes the checkout path in the traceback.

```sh
uv run --locked --offline pytest -m oracle tests/test_oracle_worker.py \
  -k 'empty_boolean or complete_subtraction'
```
