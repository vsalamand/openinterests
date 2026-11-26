#!/usr/bin/env python3
"""THE DELIVERY RULES JUDGED AT A COMMAND, REFUSED BEFORE IT RUNS (Vincent, 2026-11-26: « Je veux que ce contrôle soit
fait pour toutes les règles établies pour le cadrage, la livraison et la qualité »). Claude Code's PreToolUse hook on
`Bash` (event JSON on stdin), beside `scripts/local_tests_guard.py`:

    python3 scripts/command_rules.py hook

Refused — exit 2, the reason on stderr, which Claude reads:
- a merge run directly — `gh pr merge`, the GitHub merge API (`gh api …/pulls/<n>/merge`, `curl …/pulls/<n>/merge`) —
  whatever wraps it (`env`, `command`, `sudo`, `nice`, `nohup`, `xargs`, `timeout`, `caffeinate`, quotes, `sh -c`,
  `bash -c`, `eval`, `$(…)`, backquotes): every autonomous merge goes through `scripts/merge_when_green.sh`, which
  updates a branch behind main, waits for the CI on the final head and refuses a PR alone while another is ready
  (docs/LIVRAISON.md, « Merger »; memory « Merger une branche en retard »);
- several PRs merged by one command (rule #1482: one lot, one integration PR, one CI; deviances of 2026-11-25, 1 and 6);
- `merge_when_green.sh` given anything but a literal PR number (`$N`, `$(…)`): the merge gate cannot read what it would
  merge, so it refuses — FAIL CLOSED;
- `merge_when_green.sh <n>` on a PR touching a merge exclusion (the capital contract, the workflows, `deploy/` but
  `run-qa.sh`, the `checkpoint` skill, LIVRAISON, CLAUDE.md, a path naming a secret) unless Vincent typed, in this
  session, « je ratifie #<n> », or « je ratifie » as his direct answer to the assistant's message naming #<n>, with no
  negation (« Merger »: « attendre la ratification unique de Vincent, puis merger mécaniquement »; « seuls ses mots
  nomment une validation »). A PR whose files cannot be read is refused — FAIL CLOSED. The pinned references are left to
  the CI, which already requires their named validation;
- a PR body passed inline with backquotes or `$(printf …)` (memory « Accents graves dans un corps de PR »: the shell runs
  them) — `--body-file`; a quoted here-document (`"$(cat <<'EOF' …)"`) runs nothing and goes;
- a test run piped into `tail`/`head`/`grep` and then `git commit` without `pipefail` (memory « Un pipe vers tail masque
  l'échec avant un commit »).

The merge gates fail closed: a command that names a merge and cannot be read, or whose check errs, is refused. Every
other rule fails open: what this guard does not understand goes. It weakens no permission: it only adds refusals. The
robust layer stays GitHub's: its ruleset « Merga » requires only the `tests` check today; a required review on the
protected paths there would hold even outside Claude Code. Each rule was measured on every Bash command of the
project's transcripts (docs/machine/RULES-ENFORCED.md). Python 3.9: the Mac's own `python3` runs it."""
from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys

MERGE_SCRIPT = "scripts/merge_when_green.sh"
#: « CE QU'UN MERGE AUTONOME NE TOUCHE JAMAIS » (docs/LIVRAISON.md, « Merger »), but the pinned references
#: (`tests/fixtures/…`, `tests/test_ux_coverage.py`): the CI already refuses them without Vincent's named validation
EXCLUDED = re.compile(r"^(?:docs/CONTRAT-CAPITAL\.md|\.github/workflows/|deploy/(?!run-qa\.sh$)|\.claude/skills/checkpoint/"
                      r"|docs/LIVRAISON\.md$|CLAUDE\.md$)"
                      r"|(?:^|/)\.env|secret|credential|\.pem$|\.key$", re.I)
#: AN EXPLICIT RATIFICATION — never « ok », « go », « d'accord »: they answer anything
RATIFY = re.compile(r"\bje\s+ratifie\b", re.I)
#: …WITH NO NEGATION in the same message (« je ne ratifie pas #1543 », « non, je ratifie plus tard »)
NEGATION = re.compile(r"\bpas\b|\bnon\b|\bne\b|\bn['’]|\bjamais\b|\bplus\s+tard\b", re.I)
#: A COMMAND THAT NAMES A MERGE: the gates refuse it when it cannot be read
MERGISH = re.compile(r"\bpr\W+merge\b|merge_when_green|pulls/\S*/merge\b", re.I)

# ------------------------------------------------------------------------------------------------- reading a command

HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_]\w*)\1")
#: WHAT RUNS ANOTHER COMMAND: its own options are skipped (those taking a value listed)
WRAPPERS = {"command": set(), "builtin": set(), "exec": set(), "nohup": set(), "time": set(), "env": {"-u", "-C", "-S"},
            "sudo": {"-u", "-g", "-h", "-p", "-C", "-D", "-r", "-t", "-U"}, "nice": {"-n"}, "caffeinate": {"-t", "-w"},
            "xargs": {"-n", "-I", "-L", "-P", "-s", "-d", "-E", "-J", "-R", "-S"}, "timeout": {"-s", "-k"},
            "gtimeout": {"-s", "-k"}, "stdbuf": {"-i", "-o", "-e"}, "unbuffer": set(), "doas": {"-u"}}
SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
KEYWORDS = {"do", "then", "else", "elif", "if", "while", "until", "!", "{", "}", "time"}
OPERATOR = re.compile(r"^[;&|()<>]+$")


class Unreadable(Exception):
    """A command the guard cannot tokenise."""


#: A HERE-DOCUMENT FED TO A SHELL (`bash <<'EOF'`, `ssh host 'bash -s' <<EOF`): its body runs — never text
SHELL_FED = re.compile(r"(?:^|[;&|(]\s*|\s)['\"]?(?:\S*/)?(?:sh|bash|zsh|dash|ksh)\b(?:\s+-\w+)*['\"]?\s*<<")


def split_heredocs(command: str) -> tuple:
    """`(the command without its here-document bodies, the bodies a shell runs)`. A body written to a file, fed to
    python or used as a commit message is text, never a command run here (2 of the direct merges measured were a test
    file's text); a body fed to a shell is a script, read as one (Codex's review of 9056c95c)."""
    out, pending, fed = [], [], []
    for line in command.split("\n"):
        if pending:
            name, body = pending[0]
            if line.strip() == name:
                pending.pop(0)
            elif body is not None:
                body.append(line)
            continue
        out.append(line)
        for m in HEREDOC.finditer(line):
            body = [] if SHELL_FED.search(line[:m.start() + 2]) else None
            if body is not None:
                fed.append(body)
            pending.append((m.group(2), body))
    return "\n".join(out), ["\n".join(b) for b in fed]


def without_heredocs(command: str) -> str:
    return split_heredocs(command)[0]


def substitutions(text: str) -> tuple:
    """`(the text with each command substitution replaced by a placeholder, the substitutions' own texts)`: `$(…)` and
    backquotes, in double quotes too — never in single quotes, where the shell leaves them as text. Read apart, as the
    shell reads them: a quote inside `"$(printf '…'"'"'…')"` belongs to the substitution, not to the string around it."""
    out, subs, i, single, double = [], [], 0, False, False
    while i < len(text):
        c = text[i]
        if c == "\\" and not single:
            out.append(text[i:i + 2])
            i += 2
            continue
        if c == "'" and not double:
            single = not single
        elif c == '"' and not single:
            double = not double
        elif not single and (c == "`" or text.startswith("$(", i)):
            if c == "`":
                end = text.find("`", i + 1)
                end = len(text) if end < 0 else end
                subs.append(text[i + 1:end])
                i = end + 1
            else:
                depth, j = 1, i + 2
                while j < len(text) and depth:
                    depth += {"(": 1, ")": -1}.get(text[j], 0)
                    j += 1
                subs.append(text[i + 2:j - 1])
                i = j
            out.append(" __SUBST__ ")
            continue
        out.append(c)
        i += 1
    return "".join(out), subs


def _unwrap(tokens: list) -> list:
    """A simple command's tokens without what precedes the command run: keywords, `VAR=value`, wrappers and their
    options."""
    t = list(tokens)
    while t:
        head = t[0].rsplit("/", 1)[-1]
        if t[0] in KEYWORDS or re.fullmatch(r"\w+=.*", t[0]):
            t.pop(0)
            continue
        if head not in WRAPPERS:
            break
        t.pop(0)
        while t and (t[0].startswith("-") or (head == "env" and re.fullmatch(r"\w+=.*", t[0]))):
            flag = t.pop(0)
            if flag in WRAPPERS[head] and t:
                t.pop(0)
        if head in ("timeout", "gtimeout") and t and re.fullmatch(r"[\d.]+[smhd]?", t[0]):
            t.pop(0)
    return t


def simple_commands(command: str, depth: int = 0) -> list:
    """Every simple command this shell text runs, as its tokens, wrappers left out — recursing into `sh -c`, `bash -c`,
    `eval`, `$(…)` and backquotes. Raises `Unreadable` when the text cannot be tokenised."""
    if depth > 4:
        raise Unreadable("nested too deep")
    text, fed = split_heredocs(command)
    text, subs = substitutions(text)
    found = [t for body in fed + subs for t in simple_commands(body, depth + 1)]
    text = text.replace("\n", " ; ")
    try:
        lex = shlex.shlex(text, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        tokens = list(lex)
    except ValueError as exc:
        raise Unreadable(str(exc))
    out, cur = [], []
    for tok in tokens + [";"]:
        if OPERATOR.match(tok) or tok == "$":
            if cur:
                out.append(cur)
            cur = []
            continue
        cur.append(tok[1:] if tok.startswith("$") and len(tok) > 1 and tok[1] in "({" else tok)
    for raw in out:
        t = _unwrap(raw)
        if not t:
            continue
        head = t[0].rsplit("/", 1)[-1]
        if head in SHELLS:
            for i, a in enumerate(t[1:], 1):
                if re.fullmatch(r"-\w*c\w*", a) and i + 1 < len(t):
                    found += simple_commands(t[i + 1], depth + 1)
                    break
            else:
                if not any(a.endswith((".sh", ".bash")) for a in t[1:]):
                    found.append(["<stdin-shell>"])     # a shell reading what it is piped: judged on the whole text
        elif head == "eval":
            found += simple_commands(" ".join(t[1:]), depth + 1)
        found.append(t)
    return found


# ----------------------------------------------------------------------------------------------------- the merges

MERGE_TEXT = re.compile(r"\bgh\b[^\n;&|]*\bpr\s+merge\b|pulls/[^/\s]+/merge\b")


def direct_merge(cmds: list, text: str = "") -> bool:
    """A merge run without the merge script: `gh pr merge`, or the GitHub merge API by `gh api` or `curl` — or merge
    words anywhere in a command whose shell reads what it is piped (`echo 'gh pr merge 1' | bash`)."""
    if ["<stdin-shell>"] in cmds and MERGE_TEXT.search(without_heredocs(text)):
        return True
    for t in cmds:
        head = t[0].rsplit("/", 1)[-1]
        if head == "gh" and t[1:3] == ["pr", "merge"] and not ({"--help", "-h"} & set(t[3:])):
            return True
        if head in ("gh", "curl", "wget", "http", "https") and any(re.search(r"pulls/[^/\s]+/merge\b", a) for a in t[1:]):
            return True
    return False


def merges(cmds: list) -> list:
    """What each run of the merge script is given as its PR: the literal argument, `?` when there is none."""
    out = []
    for t in cmds:
        at = 0 if t[0].endswith("merge_when_green.sh") else (
            1 if t[0].rsplit("/", 1)[-1] in SHELLS and len(t) > 1 and t[1].endswith("merge_when_green.sh") else None)
        if at is None:
            continue
        args = [a for a in t[at + 1:] if not a.startswith("-")]
        out.append(args[0] if args else "?")
    return out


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
#: WHO SPEAKS IN A TRANSCRIPT LINE: its message's role, early in the line (an assistant entry's own `type` comes after
#: its whole message)
ROLE = re.compile(r'"role":\s*"(user|assistant)"')


def _entry(line: str) -> "dict | None":
    try:
        e = json.loads(line)
    except ValueError:
        return None
    return e if isinstance(e, dict) and not e.get("isSidechain") else None


def _typed(e: dict) -> "str | None":
    """The text Vincent typed, when this entry is his own message; else None."""
    if e.get("type") != "user" or e.get("isMeta"):
        return None
    content = (e.get("message") or {}).get("content")
    if isinstance(content, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
            return None
        content = " ".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    if not isinstance(content, str) or NOT_TYPED.match(content):
        return None
    return content


def _said(e: dict) -> str:
    """The assistant's words in this entry — its text blocks, never a command it ran."""
    content = (e.get("message") or {}).get("content")
    if isinstance(content, str):
        return content
    return " ".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def vincent_ratified(transcript: "str | None", number: str) -> bool:
    """Vincent typed, in this session, « je ratifie #<number> », or « je ratifie » as his direct answer — his next
    message — to the assistant's words naming #<number>; never with a negation."""
    if not transcript:
        return False
    try:
        fh = open(transcript, encoding="utf-8", errors="replace")
    except OSError:
        return False
    named = re.compile(rf"(?:#|\bPR\s*|\bpull request\s*){re.escape(number)}(?!\d)", re.I)
    asked = False                                       # the assistant's last words named #<number>
    with fh:
        for line in fh:
            role = ROLE.search(line[:600])
            if not role or (role.group(1) == "user" and '"tool_result"' in line):
                continue
            e = _entry(line)
            if e is None:
                continue
            if role.group(1) == "assistant":
                words = _said(e)
                if words.strip():
                    asked = bool(named.search(words))
                continue
            said = _typed(e)
            if said is None:
                continue
            other = [n for n in re.findall(r"#(\d+)", said) if n != number]
            if RATIFY.search(said) and not NEGATION.search(said) and not other and (named.search(said) or asked):
                return True                             # a PR named in his words must be this one (Codex, 9056c95c)
            asked = False                               # an answer was given: the next one is no longer direct
    return False


# ------------------------------------------------------------------------------------------------------- the rules

def _merge_gates(command: str, transcript: "str | None", files) -> "str | None":
    try:
        cmds = simple_commands(command)
    except Unreadable:
        if MERGISH.search(command):
            return ("Commande de fusion illisible, refusée (échec fermé) : le contrôle ne peut pas lire ce qu'elle "
                    f"fusionne. Écris-la simplement : `{MERGE_SCRIPT} <numéro>`.")
        return None
    if direct_merge(cmds, command):
        return ("Fusion directe refusée (docs/LIVRAISON.md, « Merger » ; mémoire « Merger une branche en retard ») : toute "
                f"fusion autonome passe par `{MERGE_SCRIPT} <n>` — mise à jour d'une branche en retard, CI sur la tête "
                "finale, refus d'une PR seule quand une autre est prête.")
    prs = merges(cmds)
    if not prs:
        return None
    if len(set(prs)) > 1:
        return ("Fusions successives refusées (règle #1482 ; déviances du 2026-11-25, 1 et 6) : plusieurs PR prêtes "
                "ensemble font UNE PR d'intégration (branche `integration/<lot>`), une seule CI, un seul "
                f"`{MERGE_SCRIPT}`.")
    number = prs[0]
    if not number.isdigit():
        return (f"Fusion refusée (échec fermé) : `{MERGE_SCRIPT}` reçoit « {number} », pas un numéro de PR écrit tel "
                "quel ; le contrôle des exclusions ne peut pas lire ce qui serait fusionné. Écris le numéro.")
    paths = files(number)
    if paths is None:
        return (f"Fusion de #{number} refusée (échec fermé) : ses fichiers n'ont pas pu être lus chez GitHub, donc rien "
                "ne prouve qu'elle ne touche aucune exclusion de fusion. Relance quand `gh pr view` répond.")
    touched = sorted(p for p in paths if EXCLUDED.search(p))
    if touched and not vincent_ratified(transcript, number):
        return (f"Fusion de #{number} refusée : elle touche une exclusion de fusion ({', '.join(touched[:4])}) et Vincent "
                f"n'a pas écrit dans cette session « je ratifie #{number} », ni « je ratifie » en réponse directe à ton "
                "message qui la nomme (docs/LIVRAISON.md, « Merger » : livrer, rapporter la tête exacte, attendre sa "
                "ratification unique, puis merger). Demande-la ici, à la tête exacte ; une ratification donnée dans une "
                "autre session se redonne dans celle qui agit.")
    return None


def refused(command: str, transcript: "str | None" = None, files=pr_files) -> "str | None":
    """Why this shell command is refused, or None."""
    why = _merge_gates(command, transcript, files)
    if why:
        return why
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


def hook(stdin) -> int:
    raw = ""
    try:
        ev = json.loads(stdin.read())
        raw = (ev.get("tool_input") or {}).get("command") or ""
        why = refused(raw, ev.get("transcript_path"))
    except Exception as exc:                            # noqa: BLE001
        if MERGISH.search(raw):                         # the merge gates fail closed
            sys.stderr.write(f"Contrôle de fusion en échec ({type(exc).__name__}) : fusion refusée (échec fermé).\n")
            return 2
        return 0                                        # every other rule fails open
    if why:
        sys.stderr.write(why + "\n")
        return 2
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["hook"]:
        sys.exit(hook(sys.stdin))
    print(__doc__)
