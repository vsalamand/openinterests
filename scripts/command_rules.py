#!/usr/bin/env python3
"""THE DELIVERY RULES JUDGED AT A COMMAND, REFUSED BEFORE IT RUNS (Vincent, 2026-11-26: « Je veux que ce contrôle soit
fait pour toutes les règles établies pour le cadrage, la livraison et la qualité »). Claude Code's PreToolUse hook on
`Bash` (event JSON on stdin), beside `scripts/local_tests_guard.py`:

    python3 scripts/command_rules.py hook

Refused — exit 2, the reason on stderr, which Claude reads:
- `gh pr merge`, or the GitHub merge API, run directly: every autonomous merge goes through `scripts/merge_when_green.sh`,
  which updates a branch behind main, waits for the CI on the final head, refuses a PR alone while another is ready
  (docs/LIVRAISON.md, « Merger »; memory « Merger une branche en retard »);
- one command merging several PRs one after the other (`merge_when_green.sh 1541 && merge_when_green.sh 1542`, or a
  loop): several PRs ready together are ONE integration PR, one CI (rule #1482; deviances of 2026-11-25, 1 and 6);
- `merge_when_green.sh <n>` on a PR touching a merge exclusion (the capital contract, the workflows, `deploy/`, the
  `checkpoint` skill, LIVRAISON, CLAUDE.md, a path naming a secret) while no message of Vincent's in this session names
  that PR with a word of ratifying (« Merger »: « attendre la ratification unique de Vincent, puis merger
  mécaniquement »; « seuls ses mots nomment une validation »). The pinned references are left to the CI, which already
  requires their named validation;
- a PR body passed inline with backquotes or `$(printf …)` (memory « Accents graves dans un corps de PR »: the shell runs
  them) — `--body-file`; a quoted heredoc (`"$(cat <<'EOF' …)"`) runs nothing and goes;
- a test run piped into `tail`/`head`/`grep` and then `git commit` without `pipefail` (memory « Un pipe vers tail masque
  l'échec avant un commit »).

Each was measured on every Bash command of the project's transcripts (docs/machine/RULES-ENFORCED.md). One recorded
deviance is NOT here: the wait loop that waited on itself (`pgrep -f`, 2026-11-25, 6) — macOS's `pgrep` leaves out its
own ancestors, so the self-match needs a second, detached shell, and a refusal of `pgrep -f` would have hit 586
legitimate polls.

Anything unread lets the command go (exit 0): this guard never blocks what it does not understand, and never blocks on
its own failure. It weakens no permission: it only adds refusals. Python 3.9: the Mac's own `python3` runs it."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

MERGE_SCRIPT = "scripts/merge_when_green.sh"
#: « CE QU'UN MERGE AUTONOME NE TOUCHE JAMAIS » (docs/LIVRAISON.md, « Merger »), but the pinned references
#: (`tests/fixtures/…`, `tests/test_ux_coverage.py`): the CI already refuses them without Vincent's named validation
EXCLUDED = re.compile(r"^(?:docs/CONTRAT-CAPITAL\.md|\.github/workflows/|deploy/(?!run-qa\.sh$)|\.claude/skills/checkpoint/"
                      r"|docs/LIVRAISON\.md$|CLAUDE\.md$)"
                      r"|(?:^|/)\.env|secret|credential|\.pem$|\.key$", re.I)
#: A WORD OF RATIFYING, in Vincent's own message — never a question about it (« où en est la ratification ? »)
RATIFY = re.compile(r"\bje\s+(?:ratifie|valide|approuve|autorise|accepte)\b|\bratifiée?s?\b|\bvalidée?s?\b|\bgo\b|\bok\b"
                    r"|d'accord|\bvas-y\b|\b(?:merge|fusionne)-la\b", re.I)


HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_]\w*)\1")


def without_heredocs(command: str) -> str:
    """The command without the bodies of its here-documents: a file written, a script fed to python, a commit message —
    text, never a command run here (2 of the 783 direct merges measured were a test file's text)."""
    out, pending = [], []
    for line in command.split("\n"):
        if pending:
            if line.strip() == pending[0]:
                pending.pop(0)
            continue
        out.append(line)
        pending += [m.group(2) for m in HEREDOC.finditer(line)]
    return "\n".join(out)


def _direct_merge(command: str) -> bool:
    """`gh pr merge` at a command's place — after `&&`, `;`, `|`, a newline, `(`, a `do`/`then`, variables set before."""
    for part in re.split(r"&&|\|\||;|\n|\||\(|\b(?:do|then|else)\b", command):
        tokens = part.split()
        while tokens and re.fullmatch(r"\w+=\S*", tokens[0]):
            tokens.pop(0)
        if len(tokens) >= 3 and tokens[0].rsplit("/", 1)[-1] == "gh" and tokens[1:3] == ["pr", "merge"] \
                and not ({"--help", "-h"} & set(tokens[3:])):
            return True
    return bool(re.search(r"(?:^|[;&|(\n]\s*)gh\s+api\b[^\n;&|]*\bpulls/\d+/merge\b", command))


def merged(command: str) -> list:
    """The PRs this command hands to `merge_when_green.sh`: their numbers, or `$` for one taken from a variable."""
    return re.findall(r"merge_when_green\.sh['\"]?\s+['\"]?(\d+|\$)", command)


def pr_files(number: str) -> "list | None":
    """The paths PR `number` changes, from GitHub; None when they cannot be read."""
    try:
        got = subprocess.run(["gh", "pr", "view", number, "--json", "files", "-q", ".files[].path"],
                             capture_output=True, text=True, timeout=12)
    except (OSError, subprocess.SubprocessError):
        return None
    return [p for p in got.stdout.split("\n") if p] if got.returncode == 0 else None


#: NOT VINCENT TYPING: a harness note, a summary of the conversation, a notification
NOT_TYPED = re.compile(r"^\s*(?:<|\[|This session is being continued|Another Claude session)")
#: VINCENT'S WORDS COUNT FOR THE PR THE ASSISTANT NAMED within this many of his messages before (« Réponds « Je ratifie
#: #1543 » » … « Je ratifie »: the session of 2026-11-26)
REPLY_WINDOW = 2
#: WHO SPEAKS IN A TRANSCRIPT LINE: its message's role, early in the line (an assistant entry's own `type` comes after
#: its whole message)
ROLE = re.compile(r'"role":\s*"(user|assistant)"')


def _typed(line: str) -> "str | None":
    """The text Vincent typed, when this transcript line is his own message; else None."""
    try:
        e = json.loads(line)
    except ValueError:
        return None
    if e.get("type") != "user" or e.get("isMeta") or e.get("isSidechain"):
        return None
    content = (e.get("message") or {}).get("content")
    if isinstance(content, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
            return None
        content = " ".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    if not isinstance(content, str) or NOT_TYPED.match(content):
        return None
    return content


def _names(line: str, named) -> bool:
    """The assistant's words to Vincent in this transcript line name the PR — its text, never a command it ran."""
    try:
        content = (json.loads(line).get("message") or {}).get("content")
    except (ValueError, AttributeError):
        return False
    if isinstance(content, str):
        return bool(named.search(content))
    return any(isinstance(b, dict) and b.get("type") == "text" and named.search(b.get("text", ""))
               for b in content or [])


def vincent_said(transcript: "str | None", number: str) -> bool:
    """A message Vincent typed in this session — not a tool's result, a summary or a note of the harness — with a word
    of ratifying that names PR `number`, or that answers the assistant's message naming it (at most `REPLY_WINDOW` of
    his messages after it)."""
    if not transcript:
        return False
    try:
        fh = open(transcript, encoding="utf-8", errors="replace")
    except OSError:
        return False
    named = re.compile(rf"(?<![\w.]){re.escape(number)}(?!\d)")
    since = None                                        # Vincent's messages since the assistant last named the PR
    with fh:
        for line in fh:
            role = ROLE.search(line[:600])
            kind = role.group(1) if role else None
            if kind == "assistant":
                if number in line and named.search(line) and _names(line, named):
                    since = 0
                continue
            if kind != "user" or '"tool_result"' in line:
                continue
            said = _typed(line)
            if said is None:
                continue
            if RATIFY.search(said) and (named.search(said) or (since is not None and since < REPLY_WINDOW)):
                return True
            since = None if since is None else since + 1
    return False


def refused(command: str, transcript: "str | None" = None, files=pr_files) -> "str | None":
    """Why this shell command is refused, or None."""
    command = without_heredocs(command)
    if _direct_merge(command):
        return ("Fusion directe refusée (docs/LIVRAISON.md, « Merger » ; mémoire « Merger une branche en retard ») : toute "
                f"fusion autonome passe par `{MERGE_SCRIPT} <n>` — mise à jour d'une branche en retard, CI sur la tête "
                "finale, refus d'une PR seule quand une autre est prête.")
    prs = merged(command)
    looped = re.search(r"\b(?:for|while|until)\b[^\n]*?\bdo\b[^\n]*?merge_when_green\.sh", command)
    if len(set(p for p in prs if p != "$")) > 1 or ("$" in prs and looped):
        return ("Fusions successives refusées (règle #1482 ; déviances du 2026-11-25, 1 et 6) : plusieurs PR prêtes "
                "ensemble font UNE PR d'intégration (branche `integration/<lot>`), une seule CI, un seul "
                f"`{MERGE_SCRIPT}`.")
    if len(prs) == 1:
        paths = files(prs[0])
        touched = sorted(p for p in (paths or []) if EXCLUDED.search(p))
        if touched and not vincent_said(transcript, prs[0]):
            return (f"Fusion de #{prs[0]} refusée : elle touche une exclusion de fusion ({', '.join(touched[:4])}) et "
                    f"aucun message de Vincent dans cette session ne la ratifie en la nommant (docs/LIVRAISON.md, "
                    "« Merger » : livrer, rapporter la tête exacte, attendre sa ratification unique, puis merger). "
                    "Demande-lui sa ratification de cette PR à sa tête, ici, avec ses mots ; une ratification donnée "
                    "dans une autre session se redonne dans celle qui agit.")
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


def hook(stdin) -> int:
    try:
        ev = json.loads(stdin.read())
        command = (ev.get("tool_input") or {}).get("command") or ""
        why = refused(command, ev.get("transcript_path"))
    except Exception:                                   # noqa: BLE001 — never blocks on its own failure
        return 0
    if why:
        sys.stderr.write(why + "\n")
        return 2
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["hook"]:
        sys.exit(hook(sys.stdin))
    print(__doc__)
