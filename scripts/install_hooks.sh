#!/bin/sh
# Once per clone, whatever the tool that drives git (Claude Code, Codex, Cursor, a human shell): point git at the
# versioned hooks of `.githooks/`. The setting lives in the clone's config and covers all its worktrees.
set -eu
cd "$(git rev-parse --show-toplevel)"
git config core.hooksPath .githooks
echo "git hooks installed: core.hooksPath=.githooks (pre-push runs scripts/local_tests.py --pre-push)"
