# OpenInterests: delivery rules for every agent and every shell

These rules hold whatever drives the work: Claude Code, Codex, Cursor, Orca, a human shell. `CLAUDE.md` imports this
file and adds what is specific to Claude Code. Answer Vincent in French; code, commits and documents in English.

## Set up, once per clone

    sh scripts/install_hooks.sh

It points git at `.githooks/`: the `pre-push` hook then refuses a push whose tree has not passed its tests on this
machine (`scripts/prepush.py`, the same rule as Claude Code's hook `scripts/push_guard.py`).

## The loop

- Before coding: the expected behaviour, the test that proves it, the path to the push. A change of a screen starts
  from a mock-up Vincent has validated, before any screen code.
- At each correction: reproduce the defect with the shortest test that can fail, fix, run that test again. After a
  failure, reproduce the exact case before running a larger selection again.
- Before pushing, the tests the change concerns, one process, low priority:

      python3 scripts/local_tests.py [--base <base sha>] [--journeys] [--references] [--repin]

  Green, it stamps the tree under `~/.cache/openinterests/local-green/`; the push hooks let only a stamped tree go.
  The whole suite (`pytest tests`) is not run on this machine, and a test output is not cut through `tail` or `head`.
- No GitHub Actions job tests a push or a pull request: the test workflows run on dispatch only (`backup.yml` runs
  daily, `envsync.yml` on a push of `deploy/.envsync`). A job is not rerun by hand (`gh run rerun`): a flaky test is
  made deterministic, a failure is reproduced locally first.
- A real Testnet trial is for effects observable at the exchange: combine the gestures on one position and check the
  clean-up once, at the end (`.claude/skills/deployer-testnet/SKILL.md`).

## Review and merge

- One independent review on the ready head and its base, by a fresh Claude Opus session that did not write the change
  (Sonnet for routine documents and tests: `.claude/agents/`). After a correction, only the delta is read again.
  Codex does not do this review: where a skill names it, it is an optional second opinion that replaces nothing. The
  adversarial pass by Fable stays where the repository already requires it (`.claude/skills/qualite/SKILL.md`, §3).
- The only path of a merge, from the trusted clone on the merge machine:

      /Users/vsalamand/Claude/openinterests/scripts/merge_when_green.sh <PR> --proof <file> [--ratified "<his words>" --ratified-head <sha>]

  The proof file names the head, the base, the local test receipt and the review receipt. Its form, what the pull
  request must say, and the re-approval by `git patch-id` when the base moves: `docs/ci-pilote.md`. `gh pr merge` by
  hand, `--admin` and a push to `main` are not used; GitHub reserves merges into `main` to the dedicated App.

## What belongs to Vincent

The list is in `CLAUDE.md`, « Ce qui revient à Vincent »: the capital contract, validated screens, keys and secrets,
spending, deletion of data, opening or closing trading, the guardrails. A pull request that touches it is held by the
merge script until his words. Everything else is done without asking, then said.

A destructive gesture on Mainnet (data deleted, a service stopped or restarted, the GO file, the trading switch or a
key written, a secret read, a commit outside `main` installed) waits for Vincent's explicit agreement in the
conversation. Claude Code enforces it (`scripts/mainnet_guard.py`); no other harness does: there it rests on this line.

## Budget and limits

- 3,000 billed GitHub Actions minutes per month; `python3 scripts/actions_minutes.py budget` before any dispatch.
- `scripts/local_tests.py` runs on Vincent's Mac only (its `uv` path is fixed), and the stamps live on that machine.
- The `pre-push` hook gives an earlier answer, no more: it needs `install_hooks.sh`, and `--no-verify` skips it. The
  merge is the barrier common to every harness, and today it checks the proof's declared verdicts, not the stamp.
