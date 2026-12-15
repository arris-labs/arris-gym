#!/usr/bin/env bash
# Exercise the hook in a disposable repository without running the real gate.
set -euo pipefail
hook=$(git rev-parse --show-toplevel)/.githooks/pre-commit
unset GIT_DIR GIT_INDEX_FILE GIT_WORK_TREE GIT_COMMON_DIR UV_PROJECT_ENVIRONMENT
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git init -q "$tmp/main"
cd "$tmp/main"
mkdir tools
printf '#!/bin/sh\necho gate-ran\n' > tools/gate.sh
chmod +x tools/gate.sh
git add tools/gate.sh
[[ $("$hook") == gate-ran ]]
git -c user.name=test -c user.email=test@example.org commit -qm initial
git worktree add -q --detach "$tmp/linked"
cd "$tmp/linked"
touch README.md
git add README.md
[[ $("$hook") == *"prose only"* ]]
touch module.py
git add module.py
if output=$("$hook" 2>&1); then exit 1; fi
[[ $output == *"uv sync --locked"* ]]
mkdir -p .venv/bin
ln -s "$(command -v python3)" .venv/bin/python
[[ $("$hook") == gate-ran ]]
echo "pre-commit-test: green"
