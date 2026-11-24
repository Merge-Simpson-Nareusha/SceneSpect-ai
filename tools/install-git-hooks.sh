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

current=$(git -C "$root" config --get core.hooksPath || true)
if [[ -n "$current" && "$current" != ".githooks" ]]; then
  echo "install-git-hooks: preserving existing core.hooksPath: $current" >&2
  exit 1
fi

git -C "$root" config --local core.hooksPath .githooks
echo "Installed repository hooks at $root/.githooks"
