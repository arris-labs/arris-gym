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
decoder=tools/cadrecode_inference/worker.py
stage mypy-coverage uv run --locked python tools/check_gate_coverage.py "$decoder"
stage mypy uv run --locked mypy
# Check the CUDA worker with its pinned API stubs in the root environment.
stage mypy-cadrecode-inference env MYPYPATH=typings/cadrecode_inference \
  uv run --locked mypy "$decoder" typings/cadrecode_inference
recorded_pytest() {
  local name=$1; shift
  local evidence=${ARRIS_GATE_EVIDENCE:-}
  if [ -z "$evidence" ]; then
    uv run --locked pytest "$@"
    return
  fi
  local directory="$evidence/$name"
  mkdir -p "$directory/tmp" || return
  TMPDIR="$directory/tmp" HYPOTHESIS_STORAGE_DIRECTORY="$directory/hypothesis" \
    uv run --locked pytest -p gate_pytest --gate-report "$directory/report.json" \
      --basetemp "$directory/pytest-tmp" -o "cache_dir=$directory/pytest-cache" "$@"
}
grouped_pytest() {
  local evidence=${ARRIS_GATE_EVIDENCE:-}
  local temporary=false
  if [ -z "$evidence" ]; then
    evidence=$(mktemp -d) || return
    temporary=true
  fi
  local options=()
  if [ -n "${ARRIS_GATE_ASSIGNMENTS:-}" ]; then
    options+=(--assignments "$ARRIS_GATE_ASSIGNMENTS")
  fi
  if [ -n "${ARRIS_GATE_CAP:-}" ]; then
    options+=(--cap "$ARRIS_GATE_CAP")
  fi
  local status=0
  uv run --locked python tools/gate_groups.py --out "$evidence/pytest" \
    "${options[@]}" || status=$?
  if [ "$temporary" = true ]; then
    if [ "$status" -eq 0 ]; then
      rm -rf -- "$evidence" || return
    else
      # Keep the reports and logs, and remove temporary test data.
      rm -rf -- "$evidence"/pytest/*/{tmp,pytest-tmp,pytest-cache,hypothesis}
      echo "gate: pytest evidence at $evidence"
    fi
  fi
  return "$status"
}
case ${ARRIS_GATE_MODE:-grouped} in
  serial) stage pytest recorded_pytest pytest -m 'not oracle' ;;
  grouped) stage pytest grouped_pytest ;;
  *) stage pytest false
     echo "gate: ARRIS_GATE_MODE must be serial or grouped" >&2 ;;
esac
oracle_tests=(recorded_pytest oracle -m 'oracle and not external')
if [ -x tools/oracle/.venv/bin/python ]; then
  stage pytest-oracle "${oracle_tests[@]}"
else
  stage collect-oracle "${oracle_tests[@]}" --collect-only -q
  echo "gate: pytest-oracle skipped (see tools/oracle/README.md for setup)"
fi
if [ ${#red[@]} -gt 0 ]; then
  echo "gate: RED: ${red[*]}" >&2
  exit 1
fi
echo "gate: green"
