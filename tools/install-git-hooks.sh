#!/usr/bin/env bash
set -euo pipefail

root=$(git rev-parse --show-toplevel 2>/dev/null) || {
  echo "install-git-hooks: run this inside a Git worktree" >&2
  exit 1
}

for hook in pre-commit commit-msg; do
  if [[ ! -x "$root/.githooks/$hook" ]]; then
    echo "install-git-hooks: missing executable hook $root/.githooks/$hook" >&2
    exit 1
  fi
done

local_path=$(git -C "$root" config --local --get core.hooksPath || true)
worktree_path=$(git -C "$root" config --worktree --get core.hooksPath 2>/dev/null || true)
effective=$(git -C "$root" config --get core.hooksPath || true)
for setting in "local:$local_path" "worktree:$worktree_path" "effective:$effective"; do
  value=${setting#*:}
  if [[ -n "$value" && "$value" != ".githooks" ]]; then
    echo "install-git-hooks: preserving existing core.hooksPath (${setting%%:*}): $value" >&2
    exit 1
  fi
done

if [[ -n "$worktree_path" ]]; then
  echo "Using worktree hooks at $root/$worktree_path"
  exit 0
fi

git -C "$root" config --local core.hooksPath .githooks
echo "Installed repository hooks at $root/.githooks"
