#!/usr/bin/env bash
# The gate (.agents/rules/git.md): every stage runs, and the last lines name
# each red one. Run by .githooks/pre-commit and by CI's `test` matrix. Offline
# once the environments are synced: no stage fetches a corpus.
set -uo pipefail
cd "$(git rev-parse --show-toplevel)"
red=()
stage() {
  local name=$1; shift
  local start=$SECONDS
  echo "gate: $name"
  "$@" || red+=("$name")
  echo "gate: $name elapsed=$((SECONDS - start))s"
}
stage adr-index python3 tools/check-adr-index.py
stage lock uv lock --check --quiet
stage workflows uv run --locked tools/check-workflows.sh
stage layers uv run --locked tools/check_layers.py
stage fixtures tools/check-fixtures.sh
stage bash-guard tools/bash-guard-test.sh
stage pre-commit tools/pre-commit-test.sh
stage release-check tools/release-check-test.sh
stage arris-api uv run --locked tools/gen_arris_api.py --check
stage ruff-format uv run --locked ruff format --check --quiet
stage ruff-lint uv run --locked ruff check --quiet
stage mypy uv run --locked mypy
# Check the CUDA worker with its pinned API stubs in the root environment.
stage mypy-cadrecode-inference env MYPYPATH=typings/cadrecode_inference \
  uv run --locked mypy tools/cadrecode_inference/worker.py typings/cadrecode_inference
stage pytest uv run --locked pytest
if [ -x tools/oracle/.venv/bin/python ]; then
  stage pytest-cadrecode-oracle uv run --locked pytest -m oracle \
    tests/test_cadrecode_references.py tests/test_cadrecode_model_mesh.py
else
  echo "gate: pytest-cadrecode-oracle skipped (see tools/oracle/README.md for setup)"
fi
if [ ${#red[@]} -gt 0 ]; then
  echo "gate: RED: ${red[*]}" >&2
  exit 1
fi
echo "gate: green"
