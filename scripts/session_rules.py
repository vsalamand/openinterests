#!/usr/bin/env python3
"""THE RULES IN FORCE, AT EACH SESSION (Vincent, 2026-11-13: « la session doit retrouver les règles en vigueur et vérifier
qu'elle ne travaille pas avec des instructions périmées d'un ancien worktree »). Run by the project's SessionStart hook
(`.claude/settings.json`); its output is the session's first context.

    python3 scripts/session_rules.py [<worktree>]

It names the rules in force — CLAUDE.md as on main, the path-scoped rules (.claude/rules/) and the phase skills — and
compares this worktree's instructions (CLAUDE.md, .claude/rules, .claude/skills) with origin/main's, after a short fetch.
A worktree whose base is older than main and whose instructions differ is told STALE, with how to read main's. Then the
served product's last walk and the day's digest of what merged without asking (reviews/73, item 6), the tests in
quarantine with it (the lighter circuit, 2026-12-15, dropped the month's Actions minutes and the ratified PRs' lookup:
the digest says the minutes billed, a ratification is said in the conversation). CLAUDE.md itself is loaded by Claude Code: nothing of it is printed again
here (Anthropic, code.claude.com/docs/en/memory: every line loaded costs context and adherence). It never blocks a session:
whatever fails is said, and it exits 0."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

WATCHED = ("CLAUDE.md", ".claude/rules", ".claude/skills")
AUTHORITY = "CLAUDE.md"
#: THE SERVED PRODUCT'S LAST WALK (`scripts/journey_check.py`, run by `scripts/deploy_testnet.sh` at each deployment)
WALKS = Path.home() / ".cache/openinterests/journeys"


def _git(root, *args, timeout=20) -> "str | None":
    try:
        got = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=timeout)
    except (subprocess.SubprocessError, OSError):
        return None
    return got.stdout.strip() if got.returncode == 0 else None


def report(root) -> str:
    root = Path(root)
    top = _git(root, "rev-parse", "--show-toplevel")
    if top is None:
        return "Rules in force not read: not a git worktree. The authority is CLAUDE.md on main (vsalamand/openinterests)."
    #: 8 S, NOT 20 (fresh-context review): the fetch and the digest must fit the hook's 30 s together
    fetched = _git(top, "fetch", "-q", "origin", "main", timeout=8) is not None
    main = _git(top, "rev-parse", "--short", "origin/main")
    if main is None:
        return ("Rules in force not read: origin/main unknown here. The authority is CLAUDE.md on main "
                ": read it before working.")
    differ = [p for p in WATCHED if _git(top, "rev-parse", f"HEAD:{p}") != _git(top, "rev-parse", f"origin/main:{p}")]
    based = subprocess.run(["git", "-C", top, "merge-base", "--is-ancestor", "origin/main", "HEAD"],
                           capture_output=True).returncode == 0
    branch = _git(top, "rev-parse", "--abbrev-ref", "HEAD") or "?"
    fresh = "" if fetched else " (main not refreshed: the fetch failed — offline?)"
    if differ and not based:
        return (f"STALE RULES: this worktree (branch {branch}) is based before main {main}{fresh} and its "
                f"{', '.join(differ)} differ from main's. Do not rely on them: read `git show origin/main:CLAUDE.md` "
                f"and main's rules and skills, or merge main into this branch first.")
    said = (f"Rules in force: CLAUDE.md as on main {main}{fresh}, with the rules of .claude/rules/ (loaded with the files "
            f"they govern); the steps of each phase are the project skills `cadrage`, `livraison` and `qualite` "
            f"(.claude/skills/), each ending with its trace.")
    if differ:
        said += f" On main's base, this branch changes {', '.join(differ)}: its own version applies to its work."
    return said


#: THE DELIVERY RULE IN FORCE (the lighter circuit, Vincent 2026-12-15: « Tu peux tout mettre en place maintenant. »),
#: said at each session; the merge guard, deploy/mainnet-env.sh and scripts/deliver.py apply it
DELIVERY = ("Delivery in force (lighter circuit, 2026-12-15): a PR says Result, Risk, Proof; `scripts/deliver.py <pr> "
            "--review \"<receipt>\"` composes the proof, merges by `merge_when_green.sh`, then takes one of two lanes "
            "by the files: no capital path changed since the commit Mainnet serves (deploy/capital-paths.txt), the "
            "local record is installed at once, no proof per delivery: the daily full proof of main's head (03:00 UTC, "
            "2026-12-17) covers every fast release served since the last proven one, read by `deliver.py --resume`, a "
            "red product test putting the last proven release back; a listed capital path, a file added under src/, or "
            "the delivery after a rollback, the full proof green first; one delivery at a time while it installs (a "
            "pending one: `deliver.py --resume`). Validated screens need his words on their "
            "framing (`--framing`), so do the guardrails of the agent's own work (`BY_FRAMING`), the other guardrails and the "
            "capital his words on a head of the PR, holding until it is delivered (`--ratified-head`). A flaky "
            "test goes to tests/quarantine.txt; a control in, a control out (CLAUDE.md).")


def walked(walks: Path = WALKS) -> str:
    """THE SERVED PRODUCT AS ITS LAST DEPLOYMENT'S WALK SAW IT (Vincent, 2026-11-21: « déclencher les règles
    automatiquement à travers les sessions et les chantiers »): its commit, its age, its pages with findings — what a
    session takes up before building on it. None walked: said."""
    import json
    import time
    f = walks / "last" / "journeys.json"
    if not f.exists():
        return ("The served product's walk: none kept here — the next `scripts/deploy_testnet.sh` walks it; "
                "until then nothing says what a visitor sees.")
    pages = json.loads(f.read_text()).get("pages") or {}
    bad = sorted(k for k, x in pages.items() if x.get("errors") or x.get("failed") or x.get("flashes")
                 or any(a.get("most", 0) > 1 for a in (x.get("asks") or {}).values()))
    hours = (time.time() - f.stat().st_mtime) / 3600
    return (f"The served product's last walk: {(walks / 'last').resolve().name}, {hours:.0f} h ago, {len(pages)} pages — "
            + (f"findings on {', '.join(bad[:8])}{' …' if len(bad) > 8 else ''} ({f})" if bad else "nothing found")
            + ". A deployment walks it again (`scripts/deploy_testnet.sh`, exit 3 on anything new).")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    #: EACH LINE OUT AS IT IS SAID (fresh-context review): a hook killed at its timeout keeps what was printed
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except (AttributeError, ValueError):
        pass
    try:
        print(report(argv[0] if argv else "."))
    except Exception as exc:                            # noqa: BLE001 — a session is never blocked by this check
        print(f"Rules in force not read ({exc}). The authority is CLAUDE.md on main.")
    print(DELIVERY)
    try:
        print(walked())
    except Exception as exc:                            # noqa: BLE001
        print(f"The served product's last walk not read ({exc}).")
    #: THE AUTO MODE RULES THIS CHECKOUT VERSIONS, SAID WHEN THE USER'S SETTINGS DIFFER — never installed from here: a
    #: repository does not grant itself approvals (code.claude.com/docs/en/auto-mode-config)
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import auto_mode
        versioned = (Path(argv[0] if argv else ".") / ".claude" / "auto-mode.json").exists()
        said = auto_mode.check() if versioned else ""
        if said:
            print(said)
    except Exception as exc:                            # noqa: BLE001
        print(f"Auto mode rules not checked ({exc}); `python3 scripts/auto_mode.py check` checks them.")
    #: WHAT MERGED WITHOUT ASKING, AND WHY (Vincent's « Ok » of 2026-11-27, reviews/73 item 6: the digest after, in place
    #: of the ratification before) — yesterday and today, from GitHub; the tests in quarantine with it
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import daily_digest
        print(daily_digest.said())
    except Exception as exc:                            # noqa: BLE001
        print(f"The day's digest not read ({exc}); `python3 scripts/daily_digest.py` reads it.")
        #: A DELIVERY LEFT PENDING IS SAID EVEN WHEN GITHUB IS NOT READ (review 1 of the circuit, 2026-12-15)
        try:
            waiting = daily_digest.pending()
        except Exception:                               # noqa: BLE001
            waiting = "A delivery may be pending (~/.cache/openinterests/deliveries/PENDING.json unread)."
        if waiting:
            print(waiting)
        #: MAINNET LEFT CLOSED AFTER A SWAP (incident of 2026-12-17), read from the delivery logs alone
        try:
            closed = daily_digest.left_closed()
        except Exception:                               # noqa: BLE001
            closed = "Mainnet may have been left closed (~/.cache/openinterests/deliveries/LEFT_CLOSED.json unread)."
        if closed:
            print(closed)
        #: AND THE FAST RELEASES SERVED AWAITING THE DAILY FULL PROOF (2026-12-17), read from the delivery logs alone
        try:
            due = daily_digest.unproven()
        except Exception:                               # noqa: BLE001
            due = ""
        if due:
            print(due)
    return 0


if __name__ == "__main__":
    sys.exit(main())
