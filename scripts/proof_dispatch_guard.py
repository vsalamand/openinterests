#!/usr/bin/env python3
"""NO FULL PROOF DISPATCHED BY HAND (framing 89-livraison-continue, Vincent 2026-12-08: « je ne veux pas qu'on fasse des
preuves complètes à chaque fois » ; « je ne veux pas que ces regles soient seulement dans ta mémoire. Elles doivent etre
appliquées automatiquement. Par un hook si nécessaire »). Claude Code's PreToolUse hook on `Bash` (event JSON on stdin):

    python3 scripts/proof_dispatch_guard.py hook

A command that dispatches `browser-nightly.yml` (`gh workflow run browser-nightly…`, or `gh api …/dispatches` naming
it) is refused (exit 2, the reason on stderr, which Claude reads), with the two paths that run it: `scripts/deliver.py`
dispatches it alone (before the installation when the diff from the commit Mainnet serves changes a capital path,
deploy/capital-paths.txt), and the daily proof runs alone on main's head every day at 03:00 UTC (the fast lane's, Vincent
2026-12-17). `deliver.py` calls `gh` as its own child process, which no
Bash hook sees: it is never refused here. A text that cites the command (a heredoc's data, a commit message, a quoted
argument) runs nothing and goes. Read as a shell would (the reviews of 0951b4c4): continuations (`\\` at a line's end)
joined, a shell's `-c` argument and `eval` read again, a heredoc fed to a shell read as commands; a line the analysis
cannot read, or a substitution (`$(…)`, backquotes), is judged on its raw text: `browser-nightly` with `workflow run`
or `dispatches` is refused. An event that is not one goes (exit 0). Python 3.9: the Mac's own `python3` runs it."""
from __future__ import annotations

import json
import re
import shlex
import sys

SAID = ("Refused: the full proof (browser-nightly.yml) is never dispatched by hand (framing 89-livraison-continue, "
        "Vincent 2026-12-08). `python3 scripts/deliver.py <pr> --review \"<receipt>\"` (or `--sha <sha>`) dispatches it "
        "alone, before the installation when the diff from the commit Mainnet serves changes a capital path "
        "(deploy/capital-paths.txt); the daily proof runs alone on main's head every day at 03:00 UTC and covers "
        "every fast delivery (`deliver.py --resume` reads it).")

#: WHAT RUNS ANOTHER COMMAND BEFORE THE PROGRAM, and their options that take a value
LAUNCHERS = {"nice": {"-n"}, "env": {"-u", "-C"}, "time": set(), "nohup": set(), "exec": set(), "command": set(),
             "caffeinate": {"-t", "-w"}, "timeout": {"-s", "-k"}}
#: A HEREDOC'S OPENING: its lines are data for the program that reads them, never commands here
HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*(['\"]?)(\w+)\1")
#: THE SHELL'S SEPARATORS between two commands
SEPARATORS = {";", "&&", "||", "|", "&", "(", ")", "{", "}", "!", "then", "do", "else", "elif", "if", "while", "until"}
#: THE WORKFLOW, BY ITS FILE OR ITS NAME
FLOW = re.compile(r"browser-nightly")


#: WHAT RUNS TEXT AS COMMANDS: a heredoc fed to one is commands, its `-c` argument too (the reviews of 0951b4c4)
SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "fish"}
#: THE RAW TEXT OF A DISPATCH, read when the analysis fails: never a doubt in its favour
RAW = re.compile(r"browser-nightly.*?(workflow\s+run|dispatches)|(workflow\s+run|dispatches).*?browser-nightly", re.S)


def lines_run(command: str) -> list:
    """The command's lines, continuations (`\\` at a line's end) joined, a heredoc's body left out unless a shell
    reads it."""
    out, end, end_kept = [], None, False
    for line in command.replace("\\\n", " ").split("\n"):
        if end is not None:
            if line.strip() == end:
                end = None
            elif end_kept:
                out.append(line)
            continue
        out.append(line)
        m = HEREDOC.search(line)
        if m:
            end = m.group(2)
            end_kept = bool(SHELLS & {w.rsplit("/", 1)[-1] for w in re.findall(r"[\w./-]+", line)})
    return out


class Unread(Exception):
    pass


def segments(line: str) -> list:
    """The simple commands of one line, as a shell splits them; unreadable: `Unread`."""
    lexer = shlex.shlex(line, posix=True, punctuation_chars=";&|()")
    lexer.whitespace_split = True
    try:
        tokens = list(lexer)
    except ValueError as exc:
        raise Unread(line) from exc
    out, cur = [], []
    for t in tokens:
        if t in SEPARATORS:
            if cur:
                out.append(cur)
            cur = []
        else:
            cur.append(t)
    if cur:
        out.append(cur)
    return out


def program(tokens: list) -> list:
    """The program run and its arguments: `VAR=value` and launchers with their options skipped."""
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if re.fullmatch(r"\w+=\S*", t):
            i += 1
            continue
        valued = LAUNCHERS.get(t.rsplit("/", 1)[-1])
        if valued is None:
            return tokens[i:]
        launcher, i = t.rsplit("/", 1)[-1], i + 1
        while i < len(tokens) and (tokens[i].startswith("-") or re.fullmatch(r"\w+=\S*", tokens[i])):
            i += 2 if tokens[i] in valued else 1
        if launcher == "timeout" and i < len(tokens):
            i += 1
    return []


def dispatches(command: str, depth: int = 0) -> bool:
    """The command dispatches browser-nightly.yml by `gh`, directly, through a shell's `-c` or `eval`; a line the
    analysis cannot read is judged on its raw text."""
    for line in lines_run(command):
        try:
            parts = segments(line)
        except Unread:
            if RAW.search(line):
                return True
            continue
        #: A SUBSTITUTION (`$(…)`, backquotes) IS NOT READ BY THIS ANALYSIS: its raw text judges it
        if ("$(" in line or "`" in line) and RAW.search(line):
            return True
        for seg in parts:
            run = program(seg)
            if not run:
                continue
            name, args = run[0].rsplit("/", 1)[-1], run[1:]
            if name in SHELLS | {"eval"}:
                #: THE COMMAND STRING follows any option grouping `c` (`-c`, `-lc`, `-ic`, `-xc`; the second adverse
                #: review of a4446d29), never a long option
                at = next((i for i, a in enumerate(args)
                           if a.startswith("-") and not a.startswith("--") and "c" in a[1:]), None)
                #: FAIL CLOSED (the security review of the third pass: `bash -c -x "…"`, `bash -lc -- "…"` put an option
                #: where the command string was read): the whole argument list joined is also judged raw
                if at is not None and RAW.search(" ".join(args)):
                    return True
                if at is not None:
                    rest = [a for a in args[at + 1:] if not a.startswith("-")]
                    inner = rest[:1]
                else:
                    inner = [" ".join(args)] if name == "eval" else []
                if inner and (depth > 3 and RAW.search(inner[0]) or depth <= 3 and dispatches(inner[0], depth + 1)):
                    return True
                continue
            if name != "gh":
                continue
            if args[:2] == ["workflow", "run"] and any(FLOW.search(a) for a in args[2:]):
                return True
            if args[:1] == ["api"] and any("dispatches" in a for a in args) and any(FLOW.search(a) for a in args):
                return True
    return False


def hook(stream=sys.stdin) -> int:
    try:
        command = json.load(stream)["tool_input"]["command"]
    except (ValueError, KeyError, TypeError):
        return 0
    if isinstance(command, str) and dispatches(command):
        print(SAID, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["hook"]:
        sys.exit(hook())
    print(__doc__)
    sys.exit(2)
