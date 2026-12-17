# OpenInterests: delivery rules for every agent and every shell

These rules hold whatever drives the work: Claude Code, Codex, Cursor, Orca, a human shell. `CLAUDE.md` imports this
file and adds what is specific to Claude Code. Answer Vincent in French; code, commits and documents in English.

## The loop

- Before coding: the expected behaviour, the test that proves it, the path to the merge. A change of a screen starts
  from a mock-up Vincent has validated, before any screen code.
- At each correction: reproduce the defect with the shortest test that can fail, fix, run that test again. After a
  failure, reproduce the exact case before running a larger selection again.
- Before the pull request, one command: `python3 scripts/local_tests.py` (the browser tests of the files concerned run
  by its plan, each said with why). It runs the tests concerned on four processes at most, at low priority, and,
  green, stamps the tree under `~/.cache/openinterests/local-green/`: the merge guard merges only a stamped head. It
  first fetches `origin/main` and refuses, in seconds, a branch that does not contain it: `git merge origin/main`
  first, since the merge guard would refuse that branch's receipt and review.
- A flaky test (red, then green when its file runs again) goes to `tests/quarantine.txt`, dated: out of every run
  for 14 days, the delivery goes on, and the day's digest names it. Never a test that directly imports or names a listed
  capital module or a guardrail script, nor the harness rules: every run stops instead.
- No GitHub Actions job tests a push or a pull request (`backup.yml` runs daily, `envsync.yml` on a push of
  `deploy/.envsync`, the full proof `browser-nightly.yml` daily at 03:00 UTC on `main`'s head, unless that head is
  already answered, and on each merge commit `scripts/deliver.py` delivers on the capital lane; the rest waits for a
  dispatch). A red test is made deterministic and
  fixed, not run again.
- A real Testnet trial is for effects observable at the exchange: combine the gestures on one position and check the
  clean-up once, at the end (`.claude/skills/deployer-testnet/SKILL.md`).

## Review and merge

- The independent review before a merge is done by Claude Opus. Sonnet is allowed for routine intermediate rereads
  during the iteration. Codex does not review. The reviewer is a fresh session that did not write the change: it reads
  the ready head and its base, then only the delta after a correction. The adversarial pass by Fable stays where the
  repository already requires it (`.claude/skills/qualite/SKILL.md`, §3).
- A pull request says **Result.**, **Risk.** and **Proof.**, in any words. The only path of a merge, from the trusted
  clone on the merge machine, is `scripts/merge_when_green.sh`; `scripts/deliver.py` composes its proof file and runs it,
  then delivers:

      python3 scripts/deliver.py <PR> --review "<reviewer, head <sha>, base <sha>, outcome>" [--ratified "<his words>" --framing <NN-folder> | --ratified "<his words>" --ratified-head <sha>]

  Two lanes, chosen by the files: no path of `deploy/capital-paths.txt` changed since the commit Mainnet serves, the
  merge commit is installed on its local record and no proof is dispatched for it; the daily full proof of `main`'s
  head (03:00 UTC) covers every fast release served since the last proven one (Vincent, 2026-12-17: « oui si c'est la
  reco »): green, they are proven; red on a product test, `scripts/deliver.py --resume` puts the last proven release
  back and nothing is delivered before (the accepted limit: a fast-lane defect may stay served until the day's proof is read by `deliver.py --resume` or the next delivery; a run lost or cancelled before its tests answers nothing, the next day's replays the head).
  A listed capital path, a file added under `src/`, or the delivery after a rollback, the full proof is
  green before the installation. Only the listed paths: a file that merely imports the capital takes the fast lane, the
  risk Vincent accepted on 2026-12-15 (« Non, je préfère que ça couvre plus de choses, l'avoir rapide. J'accepte le risque. »). One delivery at a time:
  `~/.cache/openinterests/deliveries/PENDING.json` holds it while it installs (or rolls back), and
  `scripts/deliver.py --resume` continues it; a failed rollback is said at each session start. Target: 20 minutes from the request
  to the product served on the fast lane, read weekly (`~/.cache/openinterests/deliveries/*.json`, skill `dora`).

  A pull request touching references Vincent validated needs his words on the framing and mock-ups of its work,
  written in that folder of `openinterests-reviews` and cited by the PR's **Framing.** line: they hold for every PR of
  that work, with no head named (framing 89-livraison-continue, 2026-12-08). The guardrails that shape the agent's own work
  (`BY_FRAMING` of `scripts/pr_says.py`: the session message, the day's digest, the review and minutes budgets, the
  browser-test guard) are released the same way (Vincent, 2026-12-17). The other guardrails and the capital
  (`scripts/pr_says.py --strict`) keep his words on a head of the PR (`--ratified-head`): they hold for the request until it is delivered, main merged in and reviewed fixes included (Vincent, 2026-12-17).

  The proof file (head, base, test and review receipts), what the pull request says and the re-approval
  by `git patch-id` when the base moves: `docs/ci-pilote.md`. No `gh pr merge` by hand, no `--admin`, no push to `main`.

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
- The merge is the barrier common to every harness: it requires the receipt of the head's exact tree
  (`docs/ci-pilote.md`). No hook controls a push.
- A control enters only when another leaves, by Vincent's words; a control that stopped no product defect in 30 days
  is removed at the weekly review (`CLAUDE.md`, « Livrer »).
- The receipts under `~/.cache/openinterests/local-green/` are written by `scripts/local_tests.py` alone. A Claude Code
  session opened on this repository refuses its own writes there (a deny rule, and `scripts/local_tests_guard.py` for
  the shell); no other harness does, nor a session opened elsewhere: there a receipt written by hand would fool the
  merge guard, and it rests on this line.
