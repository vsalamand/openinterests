#!/usr/bin/env python3
"""THE PHASE OF EACH OF VINCENT'S MESSAGES, AND ITS SKILL (remise à plat du process, Vincent 2026-11-26 : « les
controles de regles pour les phases de cadrages, livraison, et qualité […] sont oubliés à chaque nouvelle session ou en
cours de session »). Claude Code's UserPromptSubmit hook (event JSON on stdin):

    python3 scripts/phase_hint.py hook

A rule read at a session's start is far away when the phase begins; this one line arrives with the message that opens
the phase. It names the phase or phases the message belongs to and the skill that carries their steps
(`.claude/skills/{cadrage,livraison,qualite}`), as a factual statement (`additionalContext`). It never blocks a message
and never fails one: anything unread prints nothing and exits 0. Python 3.9: the Mac's own `python3` runs it."""
from __future__ import annotations

import json
import re
import sys

#: THE PHASES, IN THE ORDER THEY HAPPEN — each a skill and the words that open it, as Vincent writes them
PHASES = (
    ("cadrage", r"cadr|plan\b|plans\b|propos|mandat|strat[ée]gie de|architect|à plat|"
                r"que faut-il|qu'il y a à faire|quoi faire|stabilis|chantier|prochaine[s]? étape|priorit"),
    ("livraison", r"livr|\bpr\b|pull request|fusionn|\bmerg|ratifi|je valide|d[ée]ploi|mets? en prod|mise en prod|"
                  r"cl[ôo]tur|c'est fini|termin"),
    ("qualite", r"revue|review|v[ée]rifi|[ée]crans?\b|maquette|page publique|pr[ée]sentation|landing|marketing|"
                r"c'est pr[eê]t|s[ée]curit|\bbug|d[ée]faut|corrig|test"),
)


def phases(prompt: str) -> list:
    text = (prompt or "").lower()
    return [name for name, words in PHASES if re.search(words, text)]


def said(found: list) -> str:
    if not found:
        return ""
    skills = ", ".join(f"`{p}`" for p in found)
    return (f"Phase{'s' if len(found) > 1 else ''} of this message: {', '.join(found)}. The project skill{'s' if len(found) > 1 else ''} "
            f"{skills} (.claude/skills/) carr{'y' if len(found) > 1 else 'ies'} the steps of "
            f"{'these phases' if len(found) > 1 else 'this phase'} and end{'' if len(found) > 1 else 's'} with a trace; "
            f"docs/LIVRAISON.md is the authority.")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] != ["hook"]:
        print(__doc__)
        return 0
    try:
        event = json.load(sys.stdin)
        text = said(phases(event.get("prompt") or ""))
    except Exception:                                   # noqa: BLE001 — a message is never blocked by this hint
        return 0
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
