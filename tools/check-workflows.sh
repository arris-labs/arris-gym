#!/usr/bin/env bash
# Check the whole workflow set in both a shallow CI checkout and a local hook.
# Ignore optional linters that depend on the machine's PATH.
set -euo pipefail
lint=(actionlint -shellcheck='' -pyflakes='')
"${lint[@]}"

# Job-level env is evaluated before the runner context exists.
if output=$("${lint[@]}" - 2>&1 <<'YAML'
on: push
jobs:
  probe:
    runs-on: ubuntu-latest
    env:
      UV_PROJECT_ENVIRONMENT: ${{ runner.temp }}/probe
    steps:
      - run: uv sync --locked
YAML
); then
  echo 'actionlint accepted runner.temp in job env' >&2
  exit 1
fi
if ! grep -Fq 'context "runner" is not allowed here' <<<"$output"; then
  printf '%s\n' "$output" >&2
  exit 1
fi
