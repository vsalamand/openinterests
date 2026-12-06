#!/bin/sh
# Once per clone, whatever the tool that drives git (Claude Code, Codex, Cursor, a human shell): copy the relay
# `.githooks/relay` to the clone's own hooks folder, common to its worktrees. Git finds that folder through its own
# directory, never through the caller's (a relative `core.hooksPath`, the first installation, was resolved from the
# folder the push was driven from: Opus review of #1637). Run it again after `.githooks/relay` changes.
set -eu
cd "$(git rev-parse --show-toplevel)"
hooks="$(git rev-parse --git-common-dir)/hooks"
if [ -e "$hooks/pre-push" ] && ! grep -q "openinterests-hook-relay" "$hooks/pre-push"; then
  echo "install_hooks: $hooks/pre-push exists and is not this repository's relay: left as it is, nothing installed" >&2
  exit 1
fi
if [ "$(git config --local --get core.hooksPath || true)" = ".githooks" ]; then
  git config --local --unset core.hooksPath
fi
if [ -n "$(git config --get core.hooksPath || true)" ]; then
  echo "install_hooks: core.hooksPath is set ($(git config --get core.hooksPath)): git would not read $hooks; unset it" >&2
  exit 1
fi
mkdir -p "$hooks"
cp .githooks/relay "$hooks/pre-push"
chmod +x "$hooks/pre-push"
echo "git hooks installed: $hooks/pre-push runs the pushing worktree's .githooks/pre-push (scripts/local_tests.py --pre-push)"
