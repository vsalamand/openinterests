#!/usr/bin/env python3
"""THE REVIEWS' REPOSITORY IS PUSHED ON ITS main BY THE AGENT, AND NOTHING ELSE IS (Vincent, 2026-12-13: « Je ne veux pas
que tu me demandes de faire des gestes à la main. Je veux que tu fasses tout de bout en bout »). CLAUDE.md, « Se
situer »: `openinterests-reviews` is pushed on `main`, without a pull request. The deny rule `Bash(git push origin
main*)` of `.claude/settings.json` holds the product repository's `main` and reads only the command's text, so it
refused that push too (2026-12-13). This script is the one path, allowed by one exact rule of `.claude/settings.json`
naming the trusted clone's copy, with no argument:

    python3 /Users/vsalamand/Claude/openinterests/scripts/push_reviews.py

It pushes only the clone `~/.cache/openinterests/reviews-repo`: its top folder is that very folder (symbolic links
resolved), every fetch and push URL of its `origin`, after git's own rewriting, names `vsalamand/openinterests-reviews`
on GitHub, its branch is `main`. It fetches `origin main` first, refuses anything but a fast-forward of the commit it
checked (never `--force`, never a `+` refspec), then prints what it pushed. Git runs without the caller's `GIT_*`
variables, so that none redirects it to another repository. Exit 0 pushed or nothing to push, 1 refused, 2 misused.
Python 3.9: the Mac's own `python3` runs it."""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

#: THE ONLY CLONE IT PUSHES
REPO = Path.home() / ".cache" / "openinterests" / "reviews-repo"
#: THE ONLY REMOTE IT PUSHES TO: openinterests-reviews on GitHub, never openinterests (the product's main)
ORIGIN = re.compile(r"(https://github\.com/|git@github\.com:|ssh://git@github\.com/)vsalamand/openinterests-reviews"
                    r"(\.git)?/?")


class Refused(Exception):
    pass


def _env() -> dict:
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def _git(repo: Path, *args: str, check: bool = True) -> str:
    got = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=_env(), timeout=120)
    if check and got.returncode != 0:
        raise Refused(f"git {' '.join(args)} failed: {(got.stderr or got.stdout).strip()[:300]}")
    return got.stdout.strip()


def push(repo: Path = REPO, origin: "re.Pattern" = ORIGIN, say=print) -> str:
    """Pushes `repo`'s main to its origin's main by fast-forward only; returns what it said. Raises `Refused`."""
    want = Path(repo).resolve()
    if not want.is_dir():
        raise Refused(f"{repo} is not a folder")
    top = _git(want, "rev-parse", "--show-toplevel", check=False)
    if not top or Path(top).resolve() != want:
        raise Refused(f"{repo} is not the top of its own git repository ({top or 'none'})")
    urls = (_git(want, "remote", "get-url", "--all", "origin", check=False).splitlines()
            + _git(want, "remote", "get-url", "--push", "--all", "origin", check=False).splitlines())
    if not urls or any(not origin.fullmatch(u.strip()) for u in urls):
        raise Refused(f"origin is not the reviews' repository: {sorted(set(urls)) or 'none'}")
    branch = _git(want, "symbolic-ref", "--quiet", "--short", "HEAD", check=False)
    if branch != "main":
        raise Refused(f"the branch checked out is {branch or 'a detached HEAD'}, not main")
    head = _git(want, "rev-parse", "--verify", "HEAD^{commit}")
    _git(want, "fetch", "--quiet", "origin", "+refs/heads/main:refs/remotes/origin/main")
    remote = _git(want, "rev-parse", "--verify", "refs/remotes/origin/main^{commit}")
    if remote == head:
        said = f"nothing to push: origin/main is already {head[:8]}"
        say(said)
        return said
    ff = subprocess.run(["git", "-C", str(want), "merge-base", "--is-ancestor", remote, head], env=_env(),
                        capture_output=True, timeout=60)
    if ff.returncode != 0:
        raise Refused(f"not a fast-forward: origin/main {remote[:8]} is not an ancestor of main {head[:8]}; "
                      "integrate origin/main first, nothing is ever forced")
    commits = _git(want, "log", "--oneline", "--no-decorate", f"{remote}..{head}")
    #: THE COMMIT CHECKED, NEVER WHATEVER HEAD BECOMES; no `+`: git itself refuses if origin moved since the fetch
    _git(want, "push", "--porcelain", "origin", f"{head}:refs/heads/main")
    lines = commits.splitlines()
    said = (f"pushed {remote[:8]}..{head[:8]} to {_git(want, 'remote', 'get-url', '--push', 'origin')} main, "
            f"{len(lines)} commit(s):\n" + "\n".join(lines))
    say(said)
    return said


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        push()
    except Refused as e:
        print(f"push_reviews: refused: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
