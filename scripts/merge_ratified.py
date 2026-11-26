#!/usr/bin/env python3
"""A MERGE EXCLUSION IS MERGED ONLY ON VINCENT'S OWN RATIFICATION — checked by `scripts/merge_when_green.sh` itself,
where the PR number is resolved (docs/LIVRAISON.md, « Merger »: « livrer, rapporter la tête exacte et ses preuves,
attendre la ratification unique de Vincent, puis merger mécaniquement » ; la liste, `mots`: « seuls ses mots nomment une
validation »). Two security reviews of 2026-11-26 asked for it here rather than in a hook parsing shell.

    python3 scripts/merge_ratified.py <pr>          exit 0: the merge may go; 1: refused, the reason on stdout

A PR touching no merge exclusion goes. A PR touching one — the capital contract, the workflows, `deploy/` but
`run-qa.sh`, the `checkpoint` skill, LIVRAISON, CLAUDE.md, a path naming a secret; the pinned references stay with the
CI, which requires their named validation — goes only when Vincent typed, in the session that merges, a message that is
exactly a ratification:
- « Je ratifie #<pr> » (optionally « la PR », « à <sha> »), or
- « Je ratifie » alone, when the assistant's message just before it names exactly one PR, #<pr>.
The whole message must be that statement: a question, a quotation, a condition or a negation is not one.

**The source, and why**: the session's own transcript (Claude Code's JSONL, the user's typed messages, never a tool's
result, a summary or a notification). It is what Vincent typed, written by the harness; a PR comment is written by the
agent and proves nothing. The transcript's path comes from `OI_MERGE_TRANSCRIPT`, or from the PreToolUse hook
(`scripts/command_rules.py`), which leaves it for the canonical merge command it lets through
(`~/.cache/openinterests/merge-session.json`, the same PR, under five minutes). FAIL CLOSED: files GitHub does not
return, or no transcript to read, refuse a merge that may touch an exclusion."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

EXCLUDED = re.compile(r"^(?:docs/CONTRAT-CAPITAL\.md|\.github/workflows/|deploy/(?!run-qa\.sh$)|\.claude/skills/checkpoint/"
                      r"|docs/LIVRAISON\.md$|CLAUDE\.md$)"
                      r"|(?:^|/)\.env|secret|credential|\.pem$|\.key$", re.I)
HANDOFF = Path(os.environ.get("OI_MERGE_SESSION") or Path.home() / ".cache/openinterests/merge-session.json")
HANDOFF_S = 300
#: THE WHOLE MESSAGE, A RATIFICATION — nothing before, nothing after but a full stop
STATEMENT = re.compile(r"^\s*je\s+ratifie(?:\s+(?:la\s+)?(?:pr\s+)?#(\d+))?"
                       r"(?:\s+(?:à|a|sur)\s+(?:la\s+tête\s+)?`?[0-9a-f]{7,40}`?)?\s*[.!]?\s*$", re.I)
NOT_TYPED = re.compile(r"^\s*(?:<|\[|This session is being continued|Another Claude session)")
PR_NAMED = re.compile(r"(?:#|\bPR\s*)(\d{2,6})\b", re.I)


def files(number: str) -> "list | None":
    try:
        got = subprocess.run(["gh", "pr", "view", number, "--json", "files"], capture_output=True, text=True, timeout=30)
        return [f["path"] for f in json.loads(got.stdout)["files"]] if got.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return None


def transcript_for(number: str, now: "float | None" = None) -> "str | None":
    if os.environ.get("OI_MERGE_TRANSCRIPT"):
        return os.environ["OI_MERGE_TRANSCRIPT"]
    now = time.time() if now is None else now
    try:
        h = json.loads(HANDOFF.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    fresh = str(h.get("pr")) == number and now - float(h.get("epoch") or 0) < HANDOFF_S
    return h.get("transcript") if fresh else None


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


def ratified(transcript: str, number: str) -> bool:
    """Vincent's own message, exactly a ratification of #<number> (see the module's text)."""
    last_said = ""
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
                last_said = said
                continue
            typed = _typed(e)
            if typed is None:
                continue
            m = STATEMENT.match(typed)
            if m and (m.group(1) == number if m.group(1) else set(PR_NAMED.findall(last_said)) == {number}):
                return True
    return False


def judge(number: str, paths, transcript) -> "str | None":
    if not number.isdigit():
        return f"« {number} » n'est pas un numéro de PR."
    if paths is None:
        return (f"Fusion de #{number} refusée (échec fermé) : ses fichiers n'ont pas pu être lus chez GitHub, donc rien ne "
                "prouve qu'elle ne touche aucune exclusion de fusion. Relance quand `gh pr view` répond.")
    touched = sorted(p for p in paths if EXCLUDED.search(p))
    if not touched:
        return None
    if not transcript or not Path(transcript).is_file():
        return (f"Fusion de #{number} refusée (échec fermé) : elle touche une exclusion de fusion ({', '.join(touched[:4])}) "
                "et aucune session n'est lisible pour y trouver la ratification de Vincent. Lance la commande canonique "
                "depuis la session où il a écrit « je ratifie ».")
    if ratified(transcript, number):
        return None
    return (f"Fusion de #{number} refusée : elle touche une exclusion de fusion ({', '.join(touched[:4])}) et Vincent n'a "
            f"pas écrit dans cette session « Je ratifie #{number} », ni « Je ratifie » juste après ton message qui ne "
            f"nomme qu'elle (docs/LIVRAISON.md, « Merger »). Demande-lui : « Réponds « Je ratifie #{number} » à la tête "
            "<sha> » — une ratification donnée dans une autre session se redonne dans celle qui fusionne.")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__)
        return 1
    number = argv[0]
    why = judge(number, files(number) if number.isdigit() else None, transcript_for(number))
    if why:
        print(why)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
