#!/usr/bin/env python3
"""NOTHING IS PUSHED THAT DID NOT PASS ITS TESTS ON THIS MAC FIRST (Vincent, 2026-11-29: « Moi je veux de l'assurance et
un système automatique. Je n'ai aucune confiance en toi et ta mémoire » — five CI rounds of 47 minutes on #1568, the
CI used to discover what a local run would have shown). Claude Code's PreToolUse hook on `Bash` (event JSON on stdin):

    python3 scripts/push_guard.py hook

A `git push` is refused (exit 2, the reason on stderr, which Claude reads) unless `scripts/local_tests.py` passed on
the exact tree pushed: it leaves a receipt named after that tree under `STAMPS` when it exits 0, read here by its own
reader (`local_tests.receipt_of`: an empty or foreign file proves nothing). A push is a convenience; the barrier is the
merge (`scripts/merge_guard.py`), which reads the same receipt for the head's tree and the reviewed base. A push that only deletes
a ref, or a push from a repository without `scripts/local_tests.py` (the reviews' repository), goes. A CI job rerun
by hand (`gh run rerun`) is refused: a flaky test is made deterministic, never rerun (skill `livraison`, §5). The hook never
blocks on its own failure: unreadable input, a tree it cannot resolve, it lets the command go (exit 0). Python 3.9:
the Mac's own `python3` runs it."""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import local_tests  # noqa: E402 — one reader of the receipt: `local_tests.receipt_of`
import local_tests_guard as shell  # noqa: E402 — one reader of a shell command: its stages and their programs

#: WHERE `scripts/local_tests.py` LEAVES ITS RECEIPTS: one per tree that passed, saying what it proves
STAMPS = local_tests.STAMPS


def said(tree: str, where: str) -> str:
    return (f"Push refused: the tests this change concerns have not passed on this Mac for the tree pushed ({tree[:8]}). "
            f"Run `python3 scripts/local_tests.py` in {where} — the tests the change concerns, and every test of the "
            "test files it changes, journeys included — then push once it is green (Vincent, 2026-11-29: « de "
            "l'assurance et un système automatique »).")


def _git(where: str, *args: str) -> "str | None":
    r = subprocess.run([*local_tests.GIT, "-C", where, *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def pushes(command: str, cwd: str) -> list:
    """`[(repository directory, source revision)]` for each `git push` in this shell command; `cd` followed."""
    out, here = [], cwd
    for part in re.split(r"&&|\|\||;|\n|\|", command):
        try:
            tokens = shlex.split(part, comments=True)
        except ValueError:
            tokens = part.split()
        while tokens and re.fullmatch(r"\w+=\S*", tokens[0]):
            tokens = tokens[1:]
        if not tokens:
            continue
        if tokens[0] == "cd" and len(tokens) > 1:
            here = os.path.join(here, os.path.expanduser(tokens[1]))
            continue
        if tokens[0].rsplit("/", 1)[-1] != "git":
            continue
        i, where = 1, here
        while i < len(tokens) and tokens[i].startswith("-"):        # git's own options: -C <dir>, -c k=v
            if tokens[i] in ("-C", "-c") and i + 1 < len(tokens):
                if tokens[i] == "-C":
                    where = os.path.join(where, os.path.expanduser(tokens[i + 1]))
                i += 2
            else:
                i += 1
        if i >= len(tokens) or tokens[i] != "push":
            continue
        args = tokens[i + 1:]
        if any(a in ("-d", "--delete") for a in args):
            continue
        positional = [a for a in args if not a.startswith("-")]
        specs = positional[1:] or ["HEAD"]
        for spec in specs:
            src = spec.lstrip("+").split(":", 1)[0]
            if src:                                                 # `:branch` deletes it
                out.append((where, src))
    return out


RERUN = ("A CI job is never rerun by hand (skill `livraison`, §5: « Un test instable n'est pas relancé : il est rendu "
         "déterministe dans le lot suivant »): make the flaky test deterministic, or fix the defect, then push.")


#: WHAT RUNS ITS ARGUMENTS AS A COMMAND, past the launchers the command guard knows (`echo 1 | xargs gh run rerun`)
RUNNERS = {"xargs", "watch", "sudo", "doas"}
#: WHAT RUNS A STRING AS COMMANDS (`sh -c '…'`, `eval '…'`): the string is read again
STRINGS = {"bash", "sh", "zsh", "dash", "ksh", "eval"}


def _gh_words(stage: list) -> "list | None":
    """The words `gh` reads, its own options (`-R o/r`, `--repo=o/r`) left out, when this stage's program is `gh`."""
    at = shell._program(stage)
    while at is not None and stage[at].rsplit("/", 1)[-1] in RUNNERS:
        at += 1
        while at < len(stage) and stage[at].startswith("-"):
            at += 1
        rest = shell._program(stage[at:])
        at = None if rest is None else at + rest
    if at is None or stage[at].rsplit("/", 1)[-1] != "gh":
        return None
    words, skip = [], False
    for t in stage[at + 1:]:
        if skip or t.startswith("-"):
            skip = not skip and t in ("-R", "--repo")
            continue
        words.append(t)
    return words


def reruns(command: str) -> bool:
    """`gh run rerun …` as a command this shell runs: after variables, launchers or `gh`'s own options, and the API's
    form (`gh api …/actions/runs/<id>/rerun`, `…/rerun-failed-jobs`, `…/jobs/<id>/rerun`) — adversarial review of
    #1640, F7. In doubt, refused; never words a program only reads (a commit message's heredoc, `echo`, `gh workflow run
    "$WF"`: Opus review of #1640 on 96b45ce7, t1)."""
    #: A BACKTICK RUNS ITS TEXT: cut there, and kept as a word where it stands for a subcommand (`gh run \`…\``)
    for stages in shell._pipelines(command.replace("`", " `; ")):
        for stage in stages:
            at = shell._program(stage)
            program = stage[at].rsplit("/", 1)[-1] if at is not None else ""
            if program in STRINGS and (program == "eval" or "-c" in stage[at:]):
                text = stage[at + 1:] if program == "eval" else stage[stage.index("-c", at) + 1:][:1]
                if reruns(" ".join(text)):
                    return True
            if _rerun_words(_gh_words(stage)):
                return True
            #: AFTER A LAUNCHER, ANY LATER `gh` (Opus final review of #1640, m3): an option's value (`xargs -n 1`,
            #: `sudo -u me`, `find . -exec`, `parallel`) hid it — in doubt, each `gh` read as the program
            if program in LAUNCHING and any(t.rsplit("/", 1)[-1] == "gh" and _rerun_words(_gh_words(stage[k:]))
                                            for k, t in enumerate(stage) if k > at):
                return True
    return False


#: WHAT RUNS ANOTHER COMMAND given among its own words, read in doubt (m3)
LAUNCHING = RUNNERS | {"find", "parallel"} | set(shell.LAUNCHERS)


def _rerun_words(words: "list | None") -> bool:
    """These words, read by `gh`, rerun a run — in doubt, yes."""
    if not words:
        return False
    if words[0].startswith(("$", "`")):
        return True                                         # gh's command given by a variable: in doubt, refused
    if words[0] == "run" and len(words) > 1 and (words[1] == "rerun" or words[1].startswith(("$", "`"))):
        return True                                         # `gh run $SUB`, `gh run $(echo rerun)`: in doubt, refused
    return words[0] in ("api", "alias") and any("rerun" in t for t in words)   # any id (security review)


def refused(command: str, cwd: str, stamps: Path = STAMPS) -> "str | None":
    """Why this shell command may not run, or None."""
    if reruns(command):
        return RERUN
    for where, src in pushes(command, cwd):
        top = _git(where, "rev-parse", "--show-toplevel")
        if not top or not (Path(top) / "scripts" / "local_tests.py").exists():
            continue
        tree = _git(where, "rev-parse", f"{src}^{{tree}}")
        #: THE RECEIPT IS READ, NEVER ONLY ITS EXISTENCE (review of #1635, finding 6): an old empty stamp, or any file
        #: under the tree's name, proves nothing — read as `local_tests.py` reads it before reusing it
        if tree and local_tests.receipt_of(tree, stamps)[0] is None:
            return said(tree, top) + f" ({local_tests.receipt_of(tree, stamps)[1]})"
    return None


def hook(stdin) -> int:
    try:
        ev = json.loads(stdin.read())
        command = (ev.get("tool_input") or {}).get("command") or ""
        why = refused(command, ev.get("cwd") or os.getcwd())
    except Exception:                                       # noqa: BLE001 — the hook never blocks on its own failure
        return 0
    if why:
        sys.stderr.write(why + "\n")
        return 2
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["hook"]:
        sys.exit(hook(sys.stdin))
    print(__doc__)
