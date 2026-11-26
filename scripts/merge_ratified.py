#!/usr/bin/env python3
"""A MERGE EXCLUSION IS MERGED ONLY ON VINCENT'S OWN RATIFICATION OF ITS HEAD (docs/LIVRAISON.md, « Merger »: « livrer,
rapporter la tête exacte et ses preuves, attendre la ratification unique de Vincent, puis merger mécaniquement » ; la
liste, `mots`: « seuls ses mots nomment une validation »). Judged twice: by the PreToolUse hook before the canonical merge
command runs (`scripts/command_rules.py`, from its own copy of this module), and by `scripts/merge_when_green.sh` on the
final head, just before `gh pr merge --match-head-commit <head>` (three security reviews and Codex's, 2026-11-26).

    python3 scripts/merge_ratified.py <pr> <head>     exit 0: the merge may go; 1: refused, the reason on stdout

A PR touching no merge exclusion goes. The exclusions: the capital contract, the workflows, `deploy/` but `run-qa.sh`,
the `checkpoint` skill, LIVRAISON, CLAUDE.md, a path naming a secret — and the gate itself (`.claude/settings.json`,
`scripts/merge_ratified.py`, `scripts/merge_when_green.sh`, `scripts/command_rules.py`, `scripts/message_rules.py`). The
pinned references stay with the CI, which requires their named validation. A PR touching one goes only when Vincent
typed, in the session that merges, a message that is exactly:
- « Je ratifie #<pr> à <sha> », or « Je ratifie #<pr> » / « Je ratifie » as his next message after the assistant's
  message naming only #<pr> (for a bare « Je ratifie ») and exactly one head <sha>;
- never a question, a quotation, a condition, a negation, another PR; the assistant's context is spent by his next
  message, whatever it says.
The ratified head must be the head merged, or a head whose protected files are byte-identical to the head merged (a
branch updated with main keeps its ratification; a change to a protected file needs a new one).

**The source**: the session's transcript (Claude Code's JSONL, under `~/.claude/projects/`): what Vincent typed, written
by the harness — a PR comment is written by the agent and proves nothing. The hook passes the path the harness gives it,
and leaves it for the script (`~/.cache/openinterests/merge-session.json`, same PR, under five minutes).
`OI_MERGE_TRANSCRIPT` is read only with `OI_MERGE_TEST=1`, which the hook never sets.

**The files**: `gh api --paginate repos/{owner}/{repo}/pulls/<pr>/files`, their count checked against the PR's
`changedFiles` — a truncated list refuses. FAIL CLOSED everywhere: files not read or truncated, no transcript, a head
unknown, a comparison that errs."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE = (r"\.claude/settings\.json$|scripts/(?:merge_ratified\.py|merge_when_green\.sh|command_rules\.py|message_rules\.py)$")
EXCLUDED = re.compile(r"^(?:docs/CONTRAT-CAPITAL\.md|\.github/workflows/|deploy/(?!run-qa\.sh$)|\.claude/skills/checkpoint/"
                      rf"|docs/LIVRAISON\.md$|CLAUDE\.md$|{GATE})"
                      r"|(?:^|/)\.env|secret|credential|\.pem$|\.key$", re.I)
HANDOFF = Path(os.environ.get("OI_MERGE_SESSION") or Path.home() / ".cache/openinterests/merge-session.json")
HANDOFF_S = 300
PROJECTS = Path.home() / ".claude" / "projects"
SHA = r"(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}"
#: THE WHOLE MESSAGE, A RATIFICATION — nothing before, nothing after but a full stop
STATEMENT = re.compile(rf"^\s*je\s+ratifie(?:\s+(?:la\s+)?(?:pr\s+)?#(\d+))?"
                       rf"(?:\s+(?:à|a|sur)\s+(?:la\s+tête\s+)?`?({SHA})`?)?\s*[.!]?\s*$", re.I)
NOT_TYPED = re.compile(r"^\s*(?:<|\[|This session is being continued|Another Claude session)")
PR_NAMED = re.compile(r"(?:#|\bPR\s*)(\d{1,6})\b", re.I)
HEAD_NAMED = re.compile(rf"\b{SHA}\b")


def _gh(*args, timeout=30) -> "str | None":
    try:
        got = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return got.stdout if got.returncode == 0 else None


def files(number: str) -> "list | None":
    """Every path the PR changes — a renamed file's former path too (Codex, dd4480f0: `CLAUDE.md` renamed away escaped)
    — or None: read, paginated, the files counted against `changedFiles`."""
    listed = _gh("api", "--paginate", f"repos/{{owner}}/{{repo}}/pulls/{number}/files", "--jq",
                 '.[] | "F\\t" + .filename, (if .previous_filename then "P\\t" + .previous_filename else empty end)')
    count = _gh("pr", "view", number, "--json", "changedFiles", "-q", ".changedFiles")
    if listed is None or count is None or not count.strip().isdigit():
        return None
    rows = [r.split("\t", 1) for r in listed.split("\n") if r.strip()]
    if any(len(r) != 2 or r[0] not in ("F", "P") for r in rows):
        return None
    return [p for _, p in rows] if sum(k == "F" for k, _ in rows) == int(count) else None


def head_of(number: str) -> "str | None":
    out = _gh("pr", "view", number, "--json", "headRefOid", "-q", ".headRefOid")
    return out.strip() if out and re.fullmatch(r"[0-9a-f]{40}", out.strip()) else None


def accepted(transcript: "str | None", session: "str | None" = None) -> "str | None":
    """A transcript path the harness wrote — under `~/.claude/projects/`, named after the session the hook saw — else
    None."""
    if not transcript:
        return None
    if os.environ.get("OI_MERGE_TEST") == "1":
        return transcript if Path(transcript).is_file() else None    # tests only; the hook never sets OI_MERGE_TEST
    try:
        p = Path(transcript).resolve()
        ok = p.is_file() and p.suffix == ".jsonl" and PROJECTS.resolve() in p.parents
        return str(p) if ok and (session is None or p.stem == session) else None
    except OSError:
        return None


def transcript_for(number: str, now: "float | None" = None) -> "str | None":
    """The transcript the hook left for this PR's canonical merge (same PR, fresh, its session's own file)."""
    if os.environ.get("OI_MERGE_TEST") == "1" and os.environ.get("OI_MERGE_TRANSCRIPT"):
        return os.environ["OI_MERGE_TRANSCRIPT"]              # tests only; the hook never sets OI_MERGE_TEST
    now = time.time() if now is None else now
    try:
        h = json.loads(HANDOFF.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    fresh = str(h.get("pr")) == number and now - float(h.get("epoch") or 0) < HANDOFF_S
    return accepted(h.get("transcript"), str(h.get("session") or "")) if fresh else None


def _typed(e: dict) -> "str | None":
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


def _said(e: dict) -> "str | None":
    if e.get("type") != "assistant" or e.get("isSidechain"):
        return None
    content = (e.get("message") or {}).get("content")
    if isinstance(content, str):
        return content
    text = " ".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")
    return text if text.strip() else None


def ratified_heads(transcript: str, number: str) -> list:
    """The heads of #<number> Vincent ratified in this transcript (see the module's text)."""
    heads, context = [], None                           # context: the assistant's last words, spent by his next message
    with open(transcript, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if '"user"' not in line and '"assistant"' not in line:
                continue
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if not isinstance(e, dict):
                continue
            said = _said(e)
            if said is not None:
                context = said
                continue
            typed = _typed(e)
            if typed is None:
                continue
            asked, context = context or "", None
            m = STATEMENT.match(typed)
            if not m:
                continue
            target = m.group(1) or (number if set(PR_NAMED.findall(asked)) == {number} else None)
            if target != number:
                continue
            presented = {h.lower() for h in HEAD_NAMED.findall(asked)}
            head = (m.group(2) or (presented.pop() if len(presented) == 1 else "")).lower()
            if head:
                heads.append(head)
    return heads


def same_protected(ratified: str, head: str, paths: list, root: Path = ROOT) -> bool:
    """The protected files are byte-identical at the ratified head and at the head merged (git, fetched from origin)."""
    try:
        for sha in (ratified, head):
            if subprocess.run(["git", "-C", str(root), "cat-file", "-e", f"{sha}^{{commit}}"],
                              capture_output=True, timeout=10).returncode != 0:
                subprocess.run(["git", "-C", str(root), "fetch", "-q", "origin", sha], capture_output=True, timeout=60)
        got = subprocess.run(["git", "-C", str(root), "diff", "--quiet", ratified, head, "--", *paths],
                             capture_output=True, timeout=30)
        return got.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def judge(number: str, paths, transcript, head, same=same_protected) -> "str | None":
    """None when the merge may go; else why not, in French."""
    if not number.isdigit():
        return f"« {number} » n'est pas un numéro de PR."
    if paths is None:
        return (f"Fusion de #{number} refusée (échec fermé) : la liste de ses fichiers n'a pas pu être lue en entier chez "
                "GitHub, donc rien ne prouve qu'elle ne touche aucune exclusion de fusion. Relance quand GitHub répond.")
    touched = sorted(p for p in paths if EXCLUDED.search(p))
    if not touched:
        return None
    ask = (f"Demande-lui, avec la tête exacte : « Réponds « Je ratifie #{number} à <tête> » » — une ratification donnée "
           "dans une autre session se redonne dans celle qui fusionne.")
    if not head:
        return f"Fusion de #{number} refusée (échec fermé) : sa tête n'a pas pu être lue. {ask}"
    if not transcript or not Path(transcript).is_file():
        return (f"Fusion de #{number} refusée (échec fermé) : elle touche une exclusion de fusion ({', '.join(touched[:4])}) "
                f"et aucune session n'est lisible pour y trouver la ratification de Vincent. {ask}")
    heads = ratified_heads(transcript, number)
    if any(head.startswith(h) for h in heads) or any(same(h, head, touched) for h in heads):
        return None
    return (f"Fusion de #{number} refusée : elle touche une exclusion de fusion ({', '.join(touched[:4])}) et Vincent n'a "
            f"pas ratifié dans cette session sa tête {head[:8]} — ni une tête aux fichiers protégés identiques "
            f"(docs/LIVRAISON.md, « Merger »). {ask}")


def main(argv=None) -> int:
    """`<pr> <head> [--transcript <path>]`, or `--resolve <pr>`: the transcript the hook left, printed once at the start of
    the merge script, which then passes it to each judgement (Codex, dd4480f0: the handoff expired while CI ran)."""
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--resolve"] and len(argv) == 2:
        print(transcript_for(argv[1]) or "")
        return 0
    transcript = None
    if len(argv) == 4 and argv[2] == "--transcript":
        transcript, argv = accepted(argv[3]), argv[:2]
    elif len(argv) == 2:
        transcript = transcript_for(argv[0])
    else:
        print(__doc__)
        return 1
    number, head = argv
    why = judge(number, files(number) if number.isdigit() else None, transcript,
                head if re.fullmatch(r"[0-9a-f]{40}", head or "") else None)
    if why:
        print(why)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
