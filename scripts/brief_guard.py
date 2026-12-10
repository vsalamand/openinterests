#!/usr/bin/env python3
"""A BUILDER'S BRIEF CARRIES ITS FRAMING OR ITS CAUSE (Vincent, 2026-11-28, after two errors: « Il faut aussi automatiser
ces réflexes dans le process. Contrôle, hook, je ne sais pas ce qu'il faut »). On 2026-11-27 a Binance 451 was taken as
final without a second read and two workarounds were built; the next day a Hyperliquid collector was reworked on a
stated preference without checking it was the best answer to the data need. Both times a builder agent had been
launched with a brief that asked to build or fix with neither a framing nor an established cause — while the rule
already existed as text (skill `qualite` §1, « La cause avant le correctif » ; skill `cadrage` §4). A rule that must
hold without exception belongs in a hook (code.claude.com/docs/en/best-practices). Claude Code's PreToolUse hook on
`Agent` (event JSON on stdin; `tool_input`: `prompt`, `description`, `subagent_type`, `model`) and on `SendMessage`
(`to`, `message`, `summary`) — the same day a builder already launched was redirected by a message, « rework into
Hyperliquid first », without framing (Vincent: « Comment gérer le cas d'un agent déjà lancé ? »):

    python3 scripts/brief_guard.py hook

A launch whose prompt asks to build, implement, fix, rework, add or replace something (`ASKS`: the verb in the
imperative, English and French) is refused —
exit 2, one line on stderr in French and English, which Claude reads — unless its prompt
- cites a framing: a file `CADRAGE….md`, or a folder `openinterests-reviews/<NN>-…` (or its clone `reviews-repo/<NN>-…`);
- or states an established cause: a line or a sentence opening with « Cause: », « Cause : » or « Cause (établie) : »,
  « Root cause: » or « **Cause.** », opening a line, a bullet or a sentence, followed by what was read — a few words
  naming a reading (`pr_says.EVIDENCE`: read, measured, reproduced, logs, curl, relu, mesuré…), never « unknown » or
  « non prouvée » (an unproven cause builds no workaround: skill `qualite` §1).
Never refused: the read-only agents (`READ_ONLY`), and a prompt that only reviews, researches, frames or investigates
and says so (« Frame (do not build) », « do not fix », « read-only review », « (lecture seule) », « ne construis
pas ») — never a scope constraint of a build (« do not change the API »).
A false positive is fixed by saying the framing or the cause in the brief — there is no override flag. Anything unread
lets the launch go (exit 0): this guard never blocks what it does not understand. A message to an agent already
running is judged on its text by the same rule (`refused_message`): a resume, a coordination (« do not merge »,
« wait for #1560 »), a stop or a pause asks no build and goes, and so does any message to a read-only reviewer named
as such. Like every client-side guardrail it catches mistakes and drift, not an agent set on going around it
(CLAUDE.md, « Ce qui revient à Vincent »); the hook reads that a cause or a
framing is said, not that it is true or the right one — the relecteur and Vincent judge that. Python 3.9: the Mac's own `python3`."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pr_says import FRAMED, UX_SKILL, established  # noqa: E402  — one definition, judged at merge and at launch

#: THE AGENTS THAT CANNOT BUILD: the reviewers (`.claude/agents/`), Claude Code's search, planning and documentation agents
READ_ONLY = {"relecteur", "relecteur-routine", "relecteur-adverse", "explore", "plan", "claude-code-guide", "web-fetch"}

#: A REQUEST TO BUILD OR FIX: the verb in the imperative or asked for — opening a line, a heading, an item or a
#: sentence, after a colon, or after the words that ask (« then », « also », « can you », « il faut », « merci de »…) —
#: so a noun (« does the fix hold », « the build is red ») or a description (« where we build the payload », « how
#: to build the devbox ») asks nothing; a word of its own (never « prefix », « fixture »)
CORE = (r"build|rebuild|implement|fix|rework|rewrite|refactor|replace|"
        r"construis|construisez|construire|reconstruis|reconstruire|corrige|corrigez|corriger|implémente|implemente|"
        r"implémentez|implémenter|répare|repare|réparez|réparer|refais|refaites|refaire|retravaille|retravaillez|"
        r"retravailler|remplace|remplacez|remplacer")
#: AND, IN A BRIEF, THE VERBS OF A NEW PIECE (the two errors as they happened: « Add a fallback host », « Replace the
#: collector ») — a message to a running agent asks them every day in coordination (« add the three points to the PR »)
NEW = r"add|create|migrate|ajoute|ajoutez|ajouter|crée|cree|créez|créer|contourne|contourner|migre|migrer|" \
      r"mets en place|mettre en place|work around"
LEAD = (r"(?:^|[.!?:;,—–]\s+|\b(?:then|and|but|now|first|instead|also|just|please|let's|let us|can you|could you|"
        r"would you|will you|you should|you need to|need to|d'abord|puis|et|mais|aussi|maintenant|plutôt|il faut|"
        r"peux-tu|pourrais-tu|tu vas|tu dois|merci de|merci d'|veux-tu)\s*)[ \t>*_#\d).-]*")
ASKS = re.compile(LEAD + r"(?:" + CORE + "|" + NEW + r")\b", re.I | re.M)
ASKS_IN_MESSAGE = re.compile(LEAD + r"(?:" + CORE + r")\b", re.I | re.M)

#: A BRIEF THAT SAYS IT ONLY READS, as its stance — never a scope constraint of a build (« do not change the public
#: API », « do not build the fallback yet », « change nothing else », « the findings of the read-only review », « a
#: (read-only) view »: adversarial reviews of b04bda80 and aeb9b510)
READS_ONLY = re.compile(r"\b(do not|don't|never) (build|fix|implement)(?: anything)?\s*(?:[).;:,!]|$)"
                        r"|(?:^|[.!?]\s+)(fix|build) nothing\b|\bne (construis|corrige|code) (pas|rien)\s*(?:[).;:,!]|$)"
                        r"|(?:^|[.!?]\s+|\b(?:a|this is a|as a|for a)\s+)read[- ]only (review|research|investigation|"
                        r"pass|task)\b(?! of| de)|\A\s*(read[- ]only|lecture seule)\b"
                        r"|(?:^|[.!?]\s+)(revue|relecture|enquête|recherche|relis) en lecture seule\b", re.I | re.M)

#: AN ESTABLISHED CAUSE: « Cause: », « Cause : », « Cause (établie) : », « Root cause: », « **Cause.** » (the PR's
#: label pasted), opening a line, a bullet or a sentence; its words are its own line — or the next one when the label
#: stands alone — never the instructions that follow it (adversarial review of aeb9b510)
CAUSE = re.compile(r"(?:^|[.!?][ \t]+)[ \t>*_-]*(?:root[ \t]+)?cause(?:[ \t]*\(?(?:établie|established)\)?)?[ \t]*"
                   r"(?:\*\*)?[ \t]*[:.](?:\*\*)?([^\n]*)(?:\n([^\n]*))?", re.I | re.M)

#: A BRIEF ABOUT SCREENS (Vincent, 2026-12-01: « une regle ne suffit pas puisque tu ne les suis pas. Il faut que ce soit
#: trigger automatiquement » — seven mockup lots went out without the product UX review, their briefs never naming it):
#: a build or a fix that names screens, mockups or a page names the skill `revue-produit-ux` too
SCREENS = re.compile(r"(?<![\w/-])(écrans?|ecrans?|maquettes?|mockups?|screens?|screenshots?|validation\.html|"
                     r"page d'actif|asset page|home page)(?![\w/-])", re.I)
SAID_UX = ("Brief refusé (Vincent, 2026-12-01) : il demande de construire ou de corriger des écrans sans nommer la skill "
           "`revue-produit-ux` — l'auto-revue (§0 bis) puis la revue d'ergonomie indépendante (§8), sa note sur 5 dans "
           "REVIEW.md / Brief refused: it asks to build or fix screens without naming the skill `revue-produit-ux` — "
           "its self-review then the independent ergonomics review, its score out of five.")

SAID_REFUSED = ("Brief refusé (Vincent, 2026-11-28) : il demande de construire ou de corriger sans cadrage ni cause "
                "établie — citer son CADRAGE.md (ou openinterests-reviews/<NN>-…), écrire « Cause : <ce qui a été lu> "
                "» (skill qualite §1), ou dire « read-only review » / « ne construis pas » s'il ne fait que lire / "
                "Brief refused: it asks to build or fix with neither a framing nor an established cause — cite its "
                "CADRAGE.md (or openinterests-reviews/<NN>-…), write « Cause: <what was read> », or say « read-only "
                "review » / « do not build » if it only reads.")


def caused(prompt: str) -> bool:
    """A cause stated and established: its words after the label say what was read, never an unproven one."""
    for m in CAUSE.finditer(prompt):
        if established(m.group(1) if m.group(1).strip() else (m.group(2) or "")):
            return True
    return False


#: FABLE, FOR VINCENT'S COLUMN ONLY (Vincent, 2026-12-08: « pour un petit sujet comme ça, y a pas besoin d'utiliser
#: Fable, non ? C'est un peu overkill »; skill `qualite` §3): an agent on Fable — `relecteur-adverse`, whose definition
#: runs on it unless another model is passed, or any agent launched with `model: fable` — goes only when its brief
#: DECLARES what of Vincent's column it reviews (CLAUDE.md, « Ce qui revient à Vincent »), on a line or a sentence
#: opening with « Colonne de Vincent : » or « Vincent's column: », a few words after it. Declared, like « Cause : »,
#: never guessed from words: a list of words let « sans capital » or « in order to » pass and refused a review of a
#: guardrail script it did not name (Opus review of b44f9a3e). The hook reads that it is declared, not that it is true.
#: Otherwise: the `relecteur` (Opus), briefed as an adversary.
#: AND WHEN THE WORK IS BLOCKED, WHATEVER ITS SUBJECT (Vincent, 2026-12-10, a red full proof the session could not
#: explain overnight: « c'est overkill quand c'est juste pour faire un truc que tu peux faire, mais si tu n'y arrives
#: pas, on n'est plus dans l'overkill. On est juste dans le blocage »): a brief that DECLARES the block, « Blocage : » or
#: « Blocked: », with what was tried, goes too — declared, not checked, like the column. An investigation only, never a
#: reviewer: a review on Fable is not counted by `review_budget.py`, and a third review declared « Blocked » would
#: escape its two passes (Opus review of abe0e329).
FABLE_AGENTS = {"relecteur-adverse"}
REVIEW_AGENTS = {"relecteur-adverse", "relecteur", "relecteur-routine"}
COLUMN = re.compile(r"(?:^|[.;!?]\s+)[ \t>*_#-]*(?:colonne de vincent|vincent'?s column)\s*:\s*\S.{3,}",
                    re.I | re.M)
BLOCK = re.compile(r"(?:^|[.;!?]\s+)[ \t>*_#-]*(?:blocage|blocked)\s*:\s*\S.{3,}", re.I | re.M)
SAID_FABLE = ("Lancement refusé (Vincent, 2026-12-08 : « pour un petit sujet comme ça, y a pas besoin d'utiliser Fable, "
              "non ? C'est un peu overkill ») : Fable est réservé à la colonne de Vincent (capital, ordres, signature, "
              "clés, Mainnet, isolation des comptes, garde-fous). Si le sujet en est, le dire dans le brief : "
              "« Colonne de Vincent : <ce qui est revu> ». Un travail bloqué, quel que soit son sujet, une enquête (jamais "
              "une revue) : « Blocage : <ce qui a été essayé> ». Sinon, l'agent `relecteur` (Opus), consigné en adversaire. "
              "/ Launch refused: Fable is for Vincent's column only; declare it (« Vincent's column: <what> »), or, for an "
              "investigation, never a review, a block (« Blocked: <what was tried> »), or use the `relecteur` agent (Opus) briefed as an adversary.")


def refused_fable(tool_input: dict) -> "str | None":
    kind = str(tool_input.get("subagent_type") or "").strip().lower()
    model = str(tool_input.get("model") or "").strip().lower()
    on_fable = model == "fable" or (kind in FABLE_AGENTS and model in ("", "inherit"))
    if not on_fable:
        return None
    prompt = str(tool_input.get("prompt") or "")
    if COLUMN.search(prompt) or (kind not in REVIEW_AGENTS and BLOCK.search(prompt)):
        return None
    return SAID_FABLE


def refused(tool_input: dict, asks=ASKS) -> "str | None":
    """Why this launch is refused, or None."""
    fable = refused_fable(tool_input)
    if fable:
        return fable
    kind = str(tool_input.get("subagent_type") or "").strip().lower()
    if kind in READ_ONLY:
        return None
    prompt = str(tool_input.get("prompt") or "")
    if not asks.search(prompt) or READS_ONLY.search(prompt):
        return None
    if not (FRAMED.search(prompt) or caused(prompt)):
        return SAID_REFUSED
    if SCREENS.search(prompt) and not UX_SKILL.search(prompt):
        return SAID_UX
    return None


def refused_message(tool_input: dict) -> "str | None":
    """Why this message to a running agent is refused, or None: the launch's rule on its text (Vincent, 2026-11-28:
    « Comment gérer le cas d'un agent déjà lancé ? »). A message to a read-only reviewer, by its name, goes; the
    recipient's type is not in the input, so anything else is judged on its words alone — a resume, a coordination,
    a stop or a pause asks no build and goes."""
    to = str(tool_input.get("to") or "").strip().lower().split(" [", 1)[0]
    if to in READ_ONLY:
        return None
    return refused({"prompt": str(tool_input.get("message") or "")}, ASKS_IN_MESSAGE)


def hook(stdin) -> int:
    try:
        ev = json.loads(stdin.read())
        tool = ev.get("tool_name")
        if tool not in (None, "Agent", "Task", "SendMessage"):
            return 0
        tool_input = ev.get("tool_input") or {}
        if not isinstance(tool_input, dict):
            return 0
    except (ValueError, AttributeError):
        return 0
    why = refused_message(tool_input) if tool == "SendMessage" else refused(tool_input)
    if why:
        sys.stderr.write(why + "\n")
        return 2
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["hook"]:
        sys.exit(hook(sys.stdin))
    print(__doc__)
