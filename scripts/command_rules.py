#!/usr/bin/env python3
"""THE DELIVERY RULES JUDGED AT A COMMAND, REFUSED BEFORE IT RUNS (Vincent, 2026-11-26: « Je veux que ce contrôle soit
fait pour toutes les règles établies pour le cadrage, la livraison et la qualité »). Claude Code's PreToolUse hook on
`Bash` (event JSON on stdin), beside `scripts/local_tests_guard.py`:

    python3 scripts/command_rules.py hook

**The merge gate — coarse, on the raw text, fail closed.** It does not parse shell: three security reviews and Codex's
found a dozen ways a parser reads a command differently from the shell. A command whose raw text — here-documents
included, quotes and backslashes removed — names a merge (`gh` and `merge` on one line; `pulls/…/merge`,
`repos/…/merges`; `gh api graphql` with « merge » in any case; `gh alias set|import`; the merge script given an
argument, or with `xargs`, `source` or `.`) goes ONLY when the whole command is, exactly, this project's script by its
absolute path:

    [nohup] [caffeinate -i] [bash] $CLAUDE_PROJECT_DIR/scripts/merge_when_green.sh <digits> [--alone "<reason>"]
        [> <log>] [2>&1] [| tail -<n>]

Anything else naming a merge is refused, with that form (docs/LIVRAISON.md, « Merger »; rule #1482: one lot, one
integration PR — one number per command). A `gh api` that writes (a method, a field) is refused too, but for a comment on
a PR or an issue and a PR opened — all this project writes. For the canonical command, the hook itself judges, from its
own copy of `scripts/merge_ratified.py`, the PR's complete file list and Vincent's ratification of its head in the
transcript the harness gives; then it leaves that transcript's path for the script, which judges again on the final head
(`~/.cache/openinterests/merge-session.json`).

The other rules, which fail open:
- a PR body passed inline with backquotes or `$(printf …)` (memory « Accents graves dans un corps de PR »: the shell runs
  them) — `--body-file`; a quoted here-document (`"$(cat <<'EOF' …)"`) runs nothing and goes;
- a test run piped into `tail`/`head`/`grep` and then `git commit` without `pipefail` (memory « Un pipe vers tail masque
  l'échec avant un commit »).

**A guard for this assistant, not a security boundary**: a renamed copy of the script, a program calling GitHub itself,
an encoded command, a terminal or GitHub's web page are not seen. The security boundary is GitHub's ruleset « Merga »,
which requires only the `tests` check today; a required review on the protected paths would hold everywhere. It weakens
no permission: it only adds refusals. Python 3.9: the Mac's own `python3` runs it."""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import merge_ratified  # noqa: E402 — the hook's own copy: the check never depends on code the command points to

MERGE_SCRIPT = "scripts/merge_when_green.sh"
#: WHERE THE HOOK LEAVES THE SESSION'S TRANSCRIPT for the merge script's own check on the final head
HANDOFF = Path(os.environ.get("OI_MERGE_SESSION") or Path.home() / ".cache/openinterests/merge-session.json")
PATH = r"[\w./~-]+"
#: A MERGE NAMED, in the text with its quotes and backslashes removed and its continuations joined
NAMES_MERGE = (
    re.compile(r"^(?=.*\bgh\b)(?=.*(?<!git )(?<![\w./-])merge(?![\w./-])).*$", re.M),   # gh … merge (not merge-1.log)
    re.compile(r"pulls/\S*merge|repos/\S*/merges\b", re.I),                    # the merge APIs, by any client
    re.compile(r"\bgh\s+api\s+graphql\b", re.I),   # any GraphQL: no read-only query of this project's scripts uses it
    re.compile(r"\bgh\s+alias\s+(?:set|import)\b"),                            # a merge under another name
    re.compile(r"merge_when_green\.sh[ \t]+[\w$({`\"'-]"),                     # the script given an argument
    re.compile(r"(?:\bxargs\b|\bparallel\b|\bsource\b|(?:^|[;&|(]\s*)\.\s)[^\n]*merge_when_green|"
               r"merge_when_green[^\n]*\|\s*(?:xargs|parallel)\b", re.M),
    re.compile(r"^(?=.*\bgh\b)(?=.*(?:\$'|\\x|\bpr\s+\$|\beval\b)).*$", re.M),  # gh with an encoded or variable verb
)
#: `gh api` THAT WRITES — a method, a field (`-f x`, `-fx`, `--field`, `--raw-field`), an input
API_CALL = re.compile(r"\bgh\s+api\b[^\n;|&]*")
API_WRITES = re.compile(r"(?:-X|--method)\s*=?\s*(?:PUT|POST|PATCH|DELETE)\b|(?<!\S)-[fF]|--(?:raw-)?field\b|--input\b",
                        re.I)
#: …ONLY WHAT THIS PROJECT WRITES: a comment on a PR or an issue (Vincent's words recorded), a PR opened — measured on
#: every `gh api` of the transcripts since 2026-11-01; the repository's scripts write none
API_ALLOWED = re.compile(r"^gh\s+api\s+(?:(?:-X|--method)\s*=?\s*POST\s+)?repos/[\w{}.-]+/[\w{}.-]+/"
                         r"(?:issues/\d+/comments|pulls)(?=\s|$)(?!.*(?:-X|--method)\s*=?\s*(?!POST)\w)(?!.*--input)", re.I)
ALLOWED = (f"[nohup] [caffeinate -i] [bash] <$CLAUDE_PROJECT_DIR>/{MERGE_SCRIPT} <numéro> [--alone \"<raison>\"] "
           "[> <journal>] [2>&1] [| tail -<n>]")


def canonical(raw: str, project: "str | None" = None) -> "str | None":
    """The PR number when the whole command is the canonical merge of THIS project's script (its absolute path), else
    None — anchored on the raw text."""
    project = project if project is not None else os.environ.get("CLAUDE_PROJECT_DIR", "")
    if not project:
        return None                                     # the script's path unknown: no merge goes (fail closed)
    script = re.escape(str(Path(project) / MERGE_SCRIPT))
    m = re.match(rf"^\s*(?:nohup\s+)?(?:caffeinate\s+-i\s+)?(?:bash\s+)?([\"']?){script}\1\s+(\d+)"
                 rf"(?:\s+--alone\s+\"[^\"$`\\\n]*\")?(?:\s*>\s*{PATH})?(?:\s+2>&1)?(?:\s*\|\s*tail\s+-\d+)?\s*$", raw)
    return m.group(2) if m else None


#: GH'S OWN GLOBAL FLAGS, which may sit between `gh` and its verbs
GH_FLAG_VALUE = {"-R", "--repo", "--hostname"}


def unresolved_verb(flat: str) -> "str | None":
    """A `gh` command whose group or verb is not a plain word — a variable, an expansion (Codex, dd4480f0: `verb=merge`
    on one line, `gh pr --repo o/r "$verb" 1543` on the next)."""
    for line in flat.split("\n"):
        for m in re.finditer(r"(?<![\w./-])gh(?=\s)", line):
            words, toks = [], line[m.end():].split()
            i = 0
            while i < len(toks) and len(words) < 2:
                t = toks[i]
                if t in GH_FLAG_VALUE:
                    i += 2
                    continue
                if t.startswith("-"):
                    i += 1
                    continue
                if re.match(r"[;&|)]", t):
                    break
                words.append(t)
                if t == "api":
                    break
                i += 1
            if any(not re.fullmatch(r"[a-z][a-z-]*", w) for w in words):
                return line.strip()[:80]
    return None


def api_writes(flat: str) -> "str | None":
    for call in API_CALL.finditer(flat):
        if API_WRITES.search(call.group(0)) and not API_ALLOWED.match(call.group(0)):
            return call.group(0)[:80]
    return None


#: `gh` RUN, by any path (the fifth security pass)
GH_RUN = re.compile(r"(?:^|[\s;&|(])(?:\S*/)?gh(?=\s)", re.M)
MENTIONS_MERGE = re.compile(r"(?<!\w)merge(?!\w)", re.I)


def variable_command(flat: str) -> bool:
    """A variable or an expansion in a command's place (`$GH pr …`, `${x} …`, `$(…) …`)."""
    for seg in re.split(r"[;&|(\n]|\b(?:do|then|else|elif)\b", flat):
        words = [w for w in seg.split() if not re.fullmatch(r"\w+=\S*", w)]
        if words and (words[0].startswith(("$", "`")) or "$(" in words[0]):
            return True
    return False


def names_merge(raw: str) -> bool:
    flat = re.sub(r"['\"\\]", "", re.sub(r"\\\n", "", raw))
    if MENTIONS_MERGE.search(flat) and (GH_RUN.search(flat) or variable_command(flat)):
        return True                                     # a merge named anywhere, `gh` run or a command unresolved
    return any(rx.search(flat) for rx in NAMES_MERGE) or any(rx.search(raw) for rx in NAMES_MERGE[4:6])


def merge_gate(raw: str, project: "str | None" = None) -> "tuple[str | None, str | None]":
    """`(why refused, the PR number of the canonical merge)`."""
    number = canonical(raw, project)
    if number:
        return None, number
    if names_merge(raw) or unresolved_verb(re.sub(r"['\"\\]", "", re.sub(r"\\\n", "", raw))):
        return ("Commande de fusion refusée : une fusion ne passe que par la commande canonique, seule sur sa ligne — "
                f"{ALLOWED} — avec le chemin absolu du script de ce projet, un seul numéro par commande "
                "(docs/LIVRAISON.md, « Merger » ; règle #1482 : plusieurs PR prêtes font une PR d'intégration). Ce "
                "contrôle lit le texte brut : relire ou modifier le script reste libre, le lancer autrement est refusé."
                ), None
    wrote = api_writes(re.sub(r"['\"\\]", "", re.sub(r"\\\n", "", raw)))
    if wrote:
        return ("Écriture par `gh api` refusée : seuls un commentaire de PR ou d'issue et l'ouverture d'une PR passent "
                f"par l'API (« {wrote} »). Une fusion passe par {ALLOWED} ; le reste par les commandes `gh pr …`."), None
    return None, None


def ratification(number: str, transcript: "str | None", session: "str | None" = None, judge=None) -> "str | None":
    """The hook's own judgement of the canonical merge: the exclusions and Vincent's ratification of the PR's head, in
    the transcript the harness names — the session's own file."""
    if judge is not None:
        return judge(number, transcript)
    os.environ.pop("OI_MERGE_TEST", None)               # the test-only override never reaches the hook's judgement
    return merge_ratified.judge(number, merge_ratified.files(number), merge_ratified.accepted(transcript, session or ""),
                                merge_ratified.head_of(number))


#: THE EVIDENCE THE GATE READS: the harness's transcripts (but the memory notes, which the assistant keeps) and the handoff
PROJECTS = Path.home() / ".claude" / "projects"
WRITES = re.compile(r">|\btee\b|\bcp\b|\bmv\b|\bln\b|\brm\b|\btouch\b|\btruncate\b|\bdd\b|\brsync\b|\binstall\b"
                    r"|\bsed\s+-i|\bperl\s+-[a-z]*i|['\"][wa]\+?['\"]|\.write|write_text", re.I)


#: THE GATE'S OWN CODE, IN THE CHECKOUT THE HOOKS RUN FROM (Codex, 765ce0f0: an edit of `merge_ratified.judge` disabled
#: both checks): changed only through a PR that Vincent ratifies, never edited in place
GATE_FILES = (".claude/settings.json", "scripts/merge_ratified.py", "scripts/merge_when_green.sh",
              "scripts/command_rules.py", "scripts/message_rules.py")


def gate_paths(project: "str | None" = None) -> list:
    project = project if project is not None else os.environ.get("CLAUDE_PROJECT_DIR", "")
    return [Path(project, f) for f in GATE_FILES] if project else []


def evidence(path: str, project: "str | None" = None) -> bool:
    """`path` is under `~/.claude/projects/` outside a `memory/` folder, the handoff file, or the gate's own code in the
    checkout the hooks run from."""
    try:
        p = Path(os.path.expanduser(path)).resolve()
    except (OSError, ValueError):
        return True
    if p == HANDOFF.resolve() or any(p == g.resolve() for g in gate_paths(project)):
        return True
    return PROJECTS.resolve() in p.parents and "memory" not in p.relative_to(PROJECTS.resolve()).parts


def _evidence_word(word: str, cwd: "str | None") -> bool:
    """A word of a command that may designate the evidence: a path into `~/.claude/projects/` outside a `memory/`
    folder, in any spelling, or one that cannot be resolved (another variable, a substitution, a glob)."""
    home = str(Path.home())
    w = word.replace("${HOME}", home).replace("$HOME", home)
    w = os.path.expanduser(w)
    if "$" in w or "`" in w or re.search(r"[*?\[\]{}]", w):
        return True                                     # unresolvable near the evidence: refused
    p = os.path.normpath(os.path.join(cwd or "/", w))
    root = os.path.normpath(str(PROJECTS))
    if p == root or p.startswith(root + os.sep):
        return "memory" not in Path(p).relative_to(root).parts
    return "projects" in w                              # « projects » beside « .claude », not a memory note: refused


def forges(raw: str, project: "str | None" = None, cwd: "str | None" = None) -> "str | None":
    """A Bash command touching the evidence or the gate's running code (the fifth security pass: no more path strings):
    any command naming `merge-session`, or naming `.claude` and `projects` in any spelling, unless every such word is a
    path inside a `memory/` folder of `~/.claude/projects/`; a write on the gate's own files."""
    if "merge-session" in raw:
        return "merge-session"
    if re.search(r"\.claude", raw) and re.search(r"projects", raw):
        words = [w for w in re.split(r"[\s'\";|&()<>`=]+", raw) if w]
        suspect = [w for w in words if "projects" in w or ".claude" in w]
        bad = [w for w in suspect if ("projects" in w or "$" in w or re.search(r"[*?\[\]]", w))
               and _evidence_word(w, cwd)]
        if bad:
            return bad[0][:80]
    hits = [str(g) for g in gate_paths(project) if str(g) in raw]
    here = project if project is not None else os.environ.get("CLAUDE_PROJECT_DIR", "")
    if here and cwd and Path(cwd).resolve() == Path(here).resolve():      # the same files by their relative names
        hits += [f for f in GATE_FILES if re.search(rf"(?<![\w/.-]){re.escape(f)}\b", raw)]
    if hits and WRITES.search(raw):
        return hits[0][:80]
    return None


FORGERY = ("Commande refusée sur une preuve ou sur le code du contrôle des fusions ({}) : les transcriptions de Claude Code "
           "et le fichier de passage ne s'écrivent que par le harnais (les notes `memory/` restent libres) ; le code du "
           "contrôle, dans le dépôt d'où les hooks s'exécutent, ne change que par une PR que Vincent ratifie — modifie-le "
           "dans un worktree.")


def handoff(number: str, transcript: "str | None", session: "str | None", path: "Path | None" = None) -> None:
    """The session's transcript, left for the script's check on the final head; never this hook's failure."""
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


def hook(stdin, judge=None) -> int:
    raw, tool = "", ""
    try:
        ev = json.loads(stdin.read())
        tool = ev.get("tool_name") or "Bash"
        inp = ev.get("tool_input") or {}
        if tool != "Bash":                              # Write, Edit, MultiEdit, NotebookEdit: never on the evidence
            path = inp.get("file_path") or inp.get("notebook_path") or ""
            if path and evidence(path):
                sys.stderr.write(FORGERY.format(path) + "\n")
                return 2
            return 0
        raw = inp.get("command") or ""
        forged = forges(raw, cwd=ev.get("cwd"))
        if forged:
            sys.stderr.write(FORGERY.format(forged) + "\n")
            return 2
        why, number = merge_gate(raw)
        if number:
            why = ratification(number, ev.get("transcript_path"), ev.get("session_id"), judge)
    except Exception as exc:                            # noqa: BLE001 — the merge gate and the evidence fail closed
        if tool not in ("", "Bash") or "merge" in raw or "gh" in raw or ".claude/projects" in raw:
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
