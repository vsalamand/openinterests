#!/usr/bin/env python3
"""THE DELIVERY RULES JUDGED AT A COMMAND, REFUSED BEFORE IT RUNS (Vincent, 2026-11-26: « Je veux que ce contrôle soit
fait pour toutes les règles établies pour le cadrage, la livraison et la qualité »). Claude Code's PreToolUse hook on
`Bash` (event JSON on stdin), beside `scripts/local_tests_guard.py`:

    python3 scripts/command_rules.py hook

**The merge gate — coarse, on the raw text, fail closed.** It does not parse shell: two security reviews and Codex's
found a dozen ways a parser reads a command differently from the shell. A command whose raw text — here-documents
included, quotes and backslashes removed — names a merge (`gh` and `merge` on one line, `pulls/…/merge`, the merge
script given an argument, or the merge script with `xargs`, `source` or `.`) goes ONLY when the whole command is,
exactly:

    [cd <path> &&] [nohup] [caffeinate -i] [bash] [<path>/]scripts/merge_when_green.sh <digits> [--alone "<reason>"]
        [> <log>] [2>&1] [| tail -<n>]

Anything else naming a merge is refused, with that form (docs/LIVRAISON.md, « Merger »; rule #1482: one lot, one
integration PR — one number per command). The canonical command goes, and the hook leaves the session's transcript
path for the script (`~/.cache/openinterests/merge-session.json`): `scripts/merge_when_green.sh` itself checks the
exclusions and Vincent's ratification, where the PR number is resolved (`scripts/merge_ratified.py`).

The other rules, which fail open:
- a PR body passed inline with backquotes or `$(printf …)` (memory « Accents graves dans un corps de PR »: the shell runs
  them) — `--body-file`; a quoted here-document (`"$(cat <<'EOF' …)"`) runs nothing and goes;
- a test run piped into `tail`/`head`/`grep` and then `git commit` without `pipefail` (memory « Un pipe vers tail masque
  l'échec avant un commit »).

**A guard for this assistant, not a security boundary**: a renamed copy of the script, a program calling GitHub itself,
an encoded command, a terminal or GitHub's web page are not seen. The robust layer is GitHub's ruleset « Merga »,
which requires only the `tests` check today; a required review on the protected paths would hold everywhere. It weakens
no permission: it only adds refusals. Python 3.9: the Mac's own `python3` runs it."""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

MERGE_SCRIPT = "scripts/merge_when_green.sh"
#: WHERE THE HOOK LEAVES THE SESSION'S TRANSCRIPT for the merge script's ratification check
HANDOFF = Path(os.environ.get("OI_MERGE_SESSION") or Path.home() / ".cache/openinterests/merge-session.json")
PATH = r"[\w./~-]+"
#: THE ONLY COMMAND THAT MERGES — anchored on the whole raw text
CANONICAL = re.compile(rf"^\s*(?:cd\s+{PATH}\s*&&\s*)?(?:nohup\s+)?(?:caffeinate\s+-i\s+)?(?:bash\s+)?"
                       rf"(?:{PATH}/)?scripts/merge_when_green\.sh\s+(\d+)"
                       rf"(?:\s+--alone\s+\"[^\"$`\\\n]*\")?(?:\s*>\s*{PATH})?(?:\s+2>&1)?(?:\s*\|\s*tail\s+-\d+)?\s*$")
#: A MERGE NAMED, in the text with its quotes and backslashes removed and its continuations joined
NAMES_MERGE = (
    re.compile(r"^(?=.*\bgh\b)(?=.*(?<!git )(?<![\w./-])merge(?![\w./-])).*$", re.M),   # gh … merge (not merge-1.log)
    re.compile(r"pulls/\S*merge", re.I),                                       # the merge API, by any client
    re.compile(r"merge_when_green\.sh[ \t]+[\w$({`\"'-]"),                     # the script given an argument
    re.compile(r"(?:\bxargs\b|\bparallel\b|\bsource\b|(?:^|[;&|(]\s*)\.\s)[^\n]*merge_when_green|"
               r"merge_when_green[^\n]*\|\s*(?:xargs|parallel)\b", re.M),
    re.compile(r"^(?=.*\bgh\b)(?=.*(?:\$'|\\x|\bpr\s+\$|\beval\b)).*$", re.M),  # gh with an encoded or variable verb
)
ALLOWED = (f"[cd <chemin> &&] [nohup] [caffeinate -i] [bash] {MERGE_SCRIPT} <numéro> [--alone \"<raison>\"] "
           "[> <journal>] [2>&1] [| tail -<n>]")


def names_merge(raw: str) -> bool:
    flat = re.sub(r"['\"\\]", "", re.sub(r"\\\n", "", raw))
    return any(rx.search(flat) for rx in NAMES_MERGE) or any(rx.search(raw) for rx in NAMES_MERGE[2:4])


def merge_gate(raw: str) -> "tuple[str | None, str | None]":
    """`(why refused, the PR number of the canonical merge)`."""
    m = CANONICAL.match(raw)
    if m:
        return None, m.group(1)
    if names_merge(raw):
        return ("Commande de fusion refusée : une fusion ne passe que par la commande canonique, seule sur sa ligne — "
                f"{ALLOWED} — un seul numéro par commande (docs/LIVRAISON.md, « Merger » ; règle #1482 : plusieurs PR "
                "prêtes font une PR d'intégration). Le script vérifie lui-même les exclusions et la ratification de "
                "Vincent. Ce contrôle lit le texte brut : relire ou modifier le script reste libre "
                f"(`cat {MERGE_SCRIPT}`), le lancer autrement est refusé."), None
    return None, None


def handoff(number: str, transcript: "str | None", session: "str | None", path: "Path | None" = None) -> None:
    """The session's transcript, left for `merge_ratified.py`; never this hook's failure."""
    path = path or HANDOFF
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"pr": number, "transcript": transcript, "session": session, "epoch": time.time()}),
                        encoding="utf-8")
    except OSError:
        pass                                            # the script then finds no transcript and refuses an exclusion


HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_]\w*)\1")


def without_heredocs(command: str) -> str:
    """The command without its here-document bodies (for the rules that fail open: a body is text there)."""
    out, pending = [], []
    for line in command.split("\n"):
        if pending:
            if line.strip() == pending[0]:
                pending.pop(0)
            continue
        out.append(line)
        pending += [m.group(2) for m in HEREDOC.finditer(line)]
    return "\n".join(out)


def other_rules(command: str) -> "str | None":
    command = without_heredocs(command)
    pr = re.search(r"\bgh\s+pr\s+(?:create|edit)\b", command)
    if pr:
        after = command[pr.end():]
        body = re.search(r"(?<!\S)(?:--body|-b)[ =]\"", after)
        if body and not re.match(r"\$\(cat\s+<<-?\s*['\"]", after[body.end():]) and (   # a quoted heredoc runs nothing
                re.match(r"(?:[^\"\\]|\\.)*`", after[body.end():]) or re.match(r"\$\((?:printf|echo)\b", after[body.end():])):
            return ("Corps de PR en ligne refusé (mémoire « Accents graves dans un corps de PR ») : le shell exécute les "
                    "accents graves d'une chaîne entre guillemets doubles. Écris le corps dans un fichier et passe "
                    "`--body-file`.")
    piped = re.search(r"(?:\bpytest\b|\blocal_tests\.py\b)(?:[^|;&\n]|2>&1)*\|\s*(?:tail|head|grep)\b", command)
    if piped and re.search(r"(?:&&|;|\n)\s*(?:[^\n]*?(?:&&|;)\s*)*git\s+commit\b", command[piped.end():]) \
            and "pipefail" not in command and "PIPESTATUS" not in command:
        return ("Tests filtrés puis commit refusés (mémoire « Un pipe vers tail masque l'échec avant un commit ») : "
                "`… | tail && git commit` commite malgré des tests rouges, le code de sortie étant celui de `tail`. "
                "Lance les tests, lis leur résultat, puis commite à part (ou `set -o pipefail`).")
    return None


def refused(command: str) -> "str | None":
    """Why this shell command is refused, or None."""
    why, _ = merge_gate(command)
    return why or other_rules(command)


def hook(stdin) -> int:
    raw = ""
    try:
        ev = json.loads(stdin.read())
        raw = (ev.get("tool_input") or {}).get("command") or ""
        why, number = merge_gate(raw)
    except Exception as exc:                            # noqa: BLE001 — the merge gate fails closed
        if "merge" in raw:
            sys.stderr.write(f"Contrôle de fusion en échec ({type(exc).__name__}) : commande refusée (échec fermé).\n")
            return 2
        return 0
    if why:
        sys.stderr.write(why + "\n")
        return 2
    if number:
        handoff(number, ev.get("transcript_path"), ev.get("session_id"))
        return 0
    try:
        why = other_rules(raw)
    except Exception:                                   # noqa: BLE001 — the other rules fail open
        return 0
    if why:
        sys.stderr.write(why + "\n")
        return 2
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["hook"]:
        sys.exit(hook(sys.stdin))
    print(__doc__)
