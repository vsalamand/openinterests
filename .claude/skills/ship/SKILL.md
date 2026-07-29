---
name: ship
description: Ship the current OpenInterests change - tests, commit, PR, self-merge, rebase, optional VPS validation run. Use whenever a code change for this repo is ready to go to production.
---

# Ship loop (standing, user-authorized)

One commit per task. Never push to main directly; never reuse a merged PR.

1. **Tests**: `uv run --with pytest python -m pytest tests -q` — all green or stop.
2. **CLAUDE.md**: if this change alters a product decision, a convention, or
   the live state (cards, lexicon, cadence), update CLAUDE.md in the same
   commit — project memory is maintained as part of shipping, not on request.
3. **Commit** on `claude/conversation-continuation-2b575u` with a descriptive
   message ending in the Claude trailers (Co-Authored-By + Claude-Session).
3. **Push**: `git push --force-with-lease -u origin <branch>`.
4. **PR to main** (mcp github create_pull_request), body = what/why/tests.
5. **Self-merge** (merge_pull_request, method merge) — the user authorized
   this loop; do not wait for review.
6. **Rebase**: `git fetch origin main && git checkout -B <branch> origin/main
   && git push --force-with-lease -u origin <branch>`.
7. **Validate on the VPS when the change affects the daily run** — write the
   UTC timestamp into a marker file, commit, push:
   - `deploy/.trigger` → full run. Add `[fresh]` to the commit message ONLY
     when a new generation is required (~$0.45); otherwise the cached read
     resends for $0.
   - `deploy/.report` → read-only data dump (metrics, cards, resolver check,
     cohort report, today's brief) into the workflow job logs.
   Wait with a background sleep (~100s), then read the run-now/report job
   logs. actions_list output overflows context: let the harness save it,
   then `python3 scripts/dev/gh_run_status.py <saved-file>`.
8. **Report to Vincent in French**: outcome first (what shipped, what the
   live run showed), then detail. Quote the exact Telegram text when a
   message format changed.

Never print secrets (VPS_*, tokens, .env values). Market APIs are
geo-blocked from the dev container — all real-data validation goes through
the VPS workflows.
