#!/usr/bin/env python3
"""THE RULES OF A MESSAGE TO VINCENT, REFUSED BEFORE HE READS IT (Vincent, 2026-11-26: « Encore un exemple de règle censée
être automatique et qui n'est pas respectée […] Je veux que ce contrôle soit fait pour toutes les règles établies pour le
cadrage, la livraison et la qualité »). The rules that held were those something refused; the rules that relied on the
assistant remembering drifted. This is Claude Code's `Stop` hook (`.claude/settings.json`): it reads the turn's last
assistant message and, when a rule that can be judged from that text and the Mac's local state is broken, refuses the
end of the turn — `{"decision": "block", "reason": …}` on stdout — so the message is fixed before Vincent reads it.

    python3 scripts/message_rules.py hook             the Stop hook (event JSON on stdin)
    python3 scripts/message_rules.py check FILE       the rules on a message held in FILE (exit 1 when one is broken)

The rules — docs/machine/RULES-ENFORCED.md lists them with every other written rule, its mechanism and the false-block
rate measured on the project's own transcripts:
- `dora` — a message announcing a delivery or a closed chantier carries the five DORA lines in French words
  (docs/LIVRAISON.md, « DORA », « Sans rappel »);
- `references` — a message asking Vincent to validate screens or pages comes after `python3 scripts/local_tests.py
  --references` ran on the head presented (« Avant de présenter à Vincent — la liste », `ecrans`): its marker,
  `~/.cache/openinterests/references-ran.json`, is read;
- `recommandation` — a message asking Vincent to choose carries a recommendation (« Décider et avancer »);
- `commande` — a command handed to Vincent to paste (`! …`) says the assistant's own attempt was refused by the
  permission check (deviances of 2026-11-25, 3; « Merger »: a refused permission never moves the gesture to him);
- `francais` — the message is in French: English sentences outside code, paths, quotations and quoted labels, and the
  English words Vincent named, are refused (CLAUDE.md: « Répondre en français »);
- `fusion` — the message never offers Vincent to merge (« Merger »);
- `codex` — a Codex finding or verdict reported comes after a review obtained (`scripts/codex_review.py`, exit 0) in the
  last day (« La chaîne de qualité »: « jamais un avis Codex écrit sans sortie obtenue »): its record,
  `~/.cache/openinterests/codex-ran.json`, is read.

Detection is conservative: a rule that cannot tell stays silent. The loop guard: when Claude Code says the turn already
continues because of this hook (`stop_hook_active`) and only rules already refused still fail, it does not refuse again
— a `systemMessage` warns instead, so it never loops. It never blocks on its own error: whatever fails lets the turn end,
with a `systemMessage` saying the check could not run. `OI_MESSAGE_RULES=off` turns it off for a session. Standard
library only; the Mac's own `python3` (3.9) runs it."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

CACHE = Path.home() / ".cache" / "openinterests"
#: WRITTEN BY `scripts/local_tests.py --references`: per worktree, the head the references ran on
MARKER = Path(os.environ.get("OI_REFERENCES_MARKER") or CACHE / "references-ran.json")
#: WRITTEN BY `scripts/codex_review.py`: each review, its outcome
CODEX = Path(os.environ.get("OI_CODEX_RECORD") or CACHE / "codex-ran.json")
#: THE RULES REFUSED LAST, PER SESSION: the loop guard's memory
STATE = Path(os.environ.get("OI_MESSAGE_RULES_STATE") or CACHE / "message-rules")
#: A RUN OF THE REFERENCES IN ANOTHER WORKTREE COUNTS THIS LONG, while that worktree has not moved since
FRESH_S = 12 * 3600
#: A CODEX REVIEW OBTAINED COUNTS THIS LONG
CODEX_S = 24 * 3600

# ---------------------------------------------------------------------------------------------------------- the text

FENCE = re.compile(r"^\s*(```|~~~).*?^\s*\1[^\n]*$", re.M | re.S)
INLINE = re.compile(r"`[^`\n]*`")
URL = re.compile(r"\bhttps?://\S+|\bwww\.\S+")
#: QUOTED WORDS — a label of the interface, a phrase of Vincent's, a reply offered to him: never judged as prose
QUOTED = re.compile(r"«[^»]*»|“[^”]*”|\"[^\"\n]*\"|‘[^’\n]*’")
#: A PATH, A FILE, A SHA, A PR
TOKENS = re.compile(r"(?:[\w.~-]+/)+[\w.-]*|\b[\w-]+\.(?:py|md|json|jsonl|sh|yml|yaml|html|css|js|txt|toml)\b"
                    r"|\b[0-9a-f]{7,40}\b|#\d+")


def without_code(text: str) -> str:
    """The message without its fenced blocks and inline code."""
    return INLINE.sub(" ", FENCE.sub("\n", text or ""))


def prose(text: str) -> str:
    """What the message says in its own words: no code, no quotation, no link, no quoted label, no path."""
    t = without_code(text)
    t = re.sub(r"^\s*>.*$", " ", t, flags=re.M)               # a quotation: a text quoted, a copy proposed
    t = re.sub(r"\[[^\]\n]*\]\([^)]*\)", " ", t)              # a markdown link: its title is the source's
    t = URL.sub(" ", t)
    t = QUOTED.sub(" ", t)
    return TOKENS.sub(" ", t)


def sentences(text: str) -> list:
    """The sentences of a text; a table's cells and a list's items each on their own."""
    out = []
    for line in text.split("\n"):
        for cell in line.split("|"):
            out += [s.strip() for s in re.split(r"(?<=[.!?;:])\s+", cell) if s.strip()]
    return out


def _sentence(par: str, at: int, end: int) -> tuple:
    """`(start, end)` of the sentence of `par` holding `par[at:end]`."""
    start = max(par.rfind(c, 0, at) for c in ".!?\n") + 1
    stop = min([i for i in (par.find(c, end) for c in ".!?\n") if i >= 0] or [len(par)])
    return start, stop


# ------------------------------------------------------------------------------------------- dora: a delivery's DORA

#: A DELIVERY OR A CLOSED CHANTIER ANNOUNCED (docs/LIVRAISON.md, « DORA », « Sans rappel »: « le constructeur les écrit
#: à la clôture de chaque chantier livré »)
ANNOUNCE = re.compile(
    r"\bchantier\s+(?:est\s+)?(?:clos|clôturé|terminé|livré)\b"
    r"|\blivraison\s+(?:est\s+)?(?:terminée|close|achevée)\b"
    r"|\b(?:est|sont)\s+(?:bien\s+|désormais\s+|maintenant\s+)?livrée?s?\b"
    r"|\bc'est\s+livré\b"
    r"|\b(?:est|sont|a\s+été|ont\s+été)\s+(?:installée?s?|déployée?s?|ouverte?s?)\s+sur\s+Mainnet\b"
    r"|\bMainnet\s+est\s+(?:livré|installé|ouvert)\b", re.I)
#: NOT AN ANNOUNCEMENT: negated, conditional or to come, said before it in its sentence
NOT_YET = re.compile(r"(?:\bn'|\bne\s|\bpas\s|\brien\s|\bdès\s+qu|\bquand\b|\blorsqu|\bune\s+fois\b|\bsi\s|\bs'il|"
                     r"\bavant\s+qu|\bsera\b|\bseront\b|\bserait\b|\battend)", re.I)
#: A MACHINE DELIVERED BY ITS PROVIDER is not a delivery of ours
PROVIDER = re.compile(r"\b(?:VPS|machine|serveur)\b", re.I)
DORA = (("délai", re.compile(r"délai", re.I)),
        ("fréquence", re.compile(r"fréquence", re.I)),
        ("taux d'échec", re.compile(r"échec|correctif|corrig", re.I)),
        ("temps de rétablissement", re.compile(r"rétabli|récupér|réparation|répar[ée]", re.I)),
        ("taux de reprise", re.compile(r"reprise|repass|retravail|plus d'une (?:fois|soumission)|relanc", re.I)))


def announced(text: str) -> "str | None":
    """The words announcing a delivery, or None — never in a quotation (Codex, 765ce0f0: « Le chantier est clos » quoted
    in a rule explained)."""
    t = QUOTED.sub(" ", re.sub(r"^\s*>.*$", " ", without_code(text), flags=re.M))
    for s in sentences(t):
        for m in ANNOUNCE.finditer(s):
            if not NOT_YET.search(s[:m.start()]) and not PROVIDER.search(s):
                return m.group(0)
    return None


def rule_dora(text: str, ctx: dict) -> "str | None":
    said = announced(text)
    if not said:
        return None
    lack = [name for name, rx in DORA if not rx.search(text)]
    if not lack:
        return None
    return (f"Indicateurs de livraison manquants (docs/LIVRAISON.md, « DORA », « Sans rappel ») : ce message annonce une "
            f"livraison (« {said} ») sans les cinq lignes DORA en français. Manque : {', '.join(lack)}. Ajoute les cinq "
            "lignes de la semaine — délai, fréquence, taux d'échec, temps de rétablissement, taux de reprise — avec la "
            "semaine d'avant et ce qu'elles font changer (skill `dora`, `python3 scripts/dora_week.py`).")


# --------------------------------------------------------------------------- references: a validation asked of Vincent

#: VINCENT ASKED, NOW, TO VALIDATE (« Avant de présenter à Vincent — la liste », `ecrans`)
ASK_VALIDATION = re.compile(
    r"prêtes?\s+à\s+(?:être\s+)?valid|\bvoici\b[^.\n]{0,60}\bà\s+valider\b"
    r"|\b(?:te\s+|vous\s+)?reste(?:nt)?\s+(?:\w+\s+){0,3}à\s+valider\b|^\W*à\s+valider\b|\bà\s+valider\W{0,4}:"
    r"|\bvalides?[- ]tu\b|\bvalidez[- ]vous\b|\bpeux[- ]tu\s+(?:la\s+|les\s+)?valider"
    r"|\b(?:attend|attendent|faut|reste|demande|manque)\s+(?:\w+\s+){0,2}ta\s+validation"
    r"|\btes\s+mots\s+pour\s+(?:valider|réépingler)"
    r"|(?:écris|réponds?|dis)[- ]?(?:moi|le)?\s*:?\s*(?:\*\*)?«\s*(?:je\s+valide|ok\s+pour\s+les\s+écrans)", re.I | re.M)
#: …SCREENS OR PAGES
SCREEN = re.compile(r"écran|capture|maquette|référence|réépingl|\bpages?\b|rendu|visuel", re.I)
#: NOT A QUESTION ASKED NOW: recorded, to come, conditional, a rule stated, nothing to validate
NOT_ASKED = re.compile(r"\b(?:enregistrée|inscrite|inscrits|reçue|notée|nommée|présenterai|montrerai|présenterons|"
                       r"sera|seront|serait|ferai|viendra|viendront|devras|faudra|pourra|toute?s?|chaque|rien\s+à|"
                       r"pas\s+à|aucune?|si|quand|lorsqu|dès\s+qu|une\s+fois|après|\w+aient)\b", re.I)


def asks_validation(text: str) -> bool:
    """A sentence asking Vincent, now, to validate screens or pages: the ask and a word of screens in its sentence or
    just after it (a heading « À valider : » and its list)."""
    for par in re.split(r"\n\s*\n", without_code(text)):
        for m in ASK_VALIDATION.finditer(par):
            start, stop = _sentence(par, m.start(), m.end())
            offered = "«" in m.group(0)                 # a reply offered to him: asked, even « si tu es d'accord »
            if not offered and NOT_ASKED.search(par[start:stop]):
                continue
            if SCREEN.search(par[start:stop]) or SCREEN.search(par[stop:stop + 200]):
                return True
    return False


def _git(root, *args) -> "str | None":
    try:
        got = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return None
    return got.stdout.strip() if got.returncode == 0 else None


def _head(root) -> "str | None":
    return _git(root, "rev-parse", "HEAD")


def _toplevel(root) -> "str | None":
    return _git(root, "rev-parse", "--show-toplevel")


def references_fresh(cwd, marker: Path = MARKER, now: "float | None" = None, head=_head, toplevel=_toplevel) -> "str | None":
    """None when the pinned references ran on the head presented; else what is wrong. The head presented is the
    session's worktree's, or — the work validated is often built in its own worktree — any worktree where they ran in
    the last twelve hours and which has not moved since. A run whose pytest failed does not count."""
    now = time.time() if now is None else now
    try:
        runs = json.loads(marker.read_text(encoding="utf-8")).get("runs") or {}
    except (OSError, ValueError, AttributeError):
        return "aucune trace de `python3 scripts/local_tests.py --references` sur ce Mac"
    here = toplevel(cwd) if cwd else None
    why = "aucune exécution de `--references` sur une tête encore en place depuis moins de douze heures"
    for root, run in runs.items():
        ran, ok = run.get("head"), run.get("pytest_exit") == 0
        current = head(root) if ran else None
        if root == here:
            if ran != current:
                why = (f"`--references` a tourné sur {str(ran)[:8]}, pas sur la tête actuelle de {root} "
                       f"({str(current)[:8]})")
                continue
            if not ok:
                why = f"le dernier `--references` sur cette tête a échoué (sortie de pytest {run.get('pytest_exit')})"
                continue
            return None
        if ok and ran and ran == current and now - float(run.get("epoch") or 0) < FRESH_S:
            return None
    return why


def rule_references(text: str, ctx: dict) -> "str | None":
    if not asks_validation(text):
        return None
    why = references_fresh(ctx.get("cwd"), ctx.get("marker", MARKER), ctx.get("now"),
                           ctx.get("head", _head), ctx.get("toplevel", _toplevel))
    if why is None:
        return None
    return ("Validation demandée sans les références épinglées (docs/LIVRAISON.md, « Avant de présenter à Vincent — la "
            f"liste », `ecrans`) : {why}. Lance `python3 scripts/local_tests.py --references` sur la tête présentée, "
            "puis mets dans la même demande chaque page épinglée qu'il liste comme différente — une seule question par "
            "lot.")


# ------------------------------------------------------------------------ recommandation: a choice asked of Vincent

#: VINCENT ASKED TO CHOOSE (« Décider et avancer »: « Jamais un menu d'options à trancher à la place de l'agent »)
CHOICE = re.compile(
    r"\bà\s+toi\s+de\s+(?:trancher|choisir|décider)\b|\b(?:préfères|choisis|tranches)[- ]tu\b"
    r"|\bquelle?s?\s+(?:option|version|variante|piste|approche|solution)s?\s+(?:\w+\s+){0,2}(?:préfères|choisis|retiens|veux)"
    r"|\b(?:laquelle|lequel)\s+(?:\w+\s+)?(?:préfères|choisis|retiens|veux)"
    r"|\bdis[- ]moi\s+quelle\s+(?:option|version|variante)", re.I)
OPTIONS = re.compile(r"\b(?:option|version|variante|piste|scénario)\s+([A-D1-4])\b", re.I)
RECOMMEND = re.compile(r"recommand|approche\s+retenue|je\s+retiens|ma\s+proposition|je\s+propose|je\s+conseille", re.I)


def asks_choice(text: str) -> bool:
    t = prose(text)
    if CHOICE.search(t):
        return True
    return len({m.group(1).upper() for m in OPTIONS.finditer(t)}) >= 2 and "?" in t


def rule_recommendation(text: str, ctx: dict) -> "str | None":
    if not asks_choice(text) or RECOMMEND.search(without_code(text)):
        return None
    return ("Choix demandé sans recommandation (docs/LIVRAISON.md, « Décider et avancer » ; la liste, `recommandation`) : "
            "ce message demande à Vincent de choisir sans dire ce que tu recommandes. Tranche toi-même ce qui ne lui est "
            "pas réservé (« Approche retenue : …, parce que … ») ; sinon écris « Je recommande … » avec la raison et les "
            "sources, puis la seule décision qui lui revient.")


# ------------------------------------------------------------------------------ commande: a command for Vincent to paste

REFUSED = re.compile(r"refus|contrôle\s+des\s+permissions|geste\s+(?:humain\s+)?réservé", re.I)


def paste_lines(text: str) -> list:
    """The lines handed to Vincent to paste in Claude Code's prompt (`! …`), in a code block or inline."""
    out = [m.group(0) for b in FENCE.finditer(text or "") for m in re.finditer(r"^\s*!\s+\S.*$", b.group(0), re.M)]
    return out + [m.group(0) for m in re.finditer(r"`!\s+[^`\n]+`", text or "")]


def rule_command(text: str, ctx: dict) -> "str | None":
    lines = paste_lines(text)
    if not lines or REFUSED.search(without_code(text)):
        return None
    return ("Commande à coller sans essai refusé (déviances du 2026-11-25, point 3 ; docs/LIVRAISON.md, « Merger » : un "
            "refus de permission ne transfère pas la manipulation à Vincent) : ce message lui donne "
            f"« {lines[0].strip()[:80]} ». Lance-la toi-même ; si le contrôle des permissions l'a refusée, dis-le en une "
            "phrase et ce que la commande fait.")


# ------------------------------------------------------------------------------------------------- francais: French

#: ENGLISH AND FRENCH FUNCTION WORDS — none of the English ones is also a French word
EN = frozenset("the and is are was were be been being to of that this these those it its for with by not but from at "
               "which has have had will would should can could does do did they their them we you your if then than "
               "there what when where who why how into only also just it's don't i'm we're you're isn't doesn't "
               "here our my".split())
FR = frozenset("le la les de des du un une et est sont que qui pour dans sur avec pas ne il elle je tu nous vous ce "
               "cette ces son sa ses au aux en par mais ou plus se mon ma mes ton ta tes été être fait a y l d j qu n "
               "c s on leur leurs déjà encore aussi tout toute tous très sans comme".split())
WORD = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]+")
#: AN ENGLISH SENTENCE: six words at least, three English function words and a quarter of its words, few French ones
EN_MIN_WORDS, EN_MIN, EN_RATIO = 6, 3, 0.25
#: THE ENGLISH WORDS VINCENT NAMED (memory « Tout en français », 2026-11-23: « fetch, relay, Busy, single send, review,
#: push ») and their kin — never inside a name. « review » and « Busy » are left out: the product's own buttons and
#: states say them (« Review order »), unquoted in 7 of the 9 uses measured
JARGON = re.compile(r"(?<![\w*-])(push(?:é|ée|és|ées|er)?|fetch(?:é|ée|er)?|relay|single\s+send|rebase|"
                    r"flaky|feedback)(?![\w-]|\.\*\*)", re.I)


def english(text: str) -> list:
    """The sentences of the message's own words that are English."""
    out = []
    for s in sentences(prose(text)):
        words = [w.lower() for w in WORD.findall(s)]
        if len(words) < EN_MIN_WORDS:
            continue
        en = sum(w in EN for w in words)
        fr = sum(w in FR for w in words)
        if en >= EN_MIN and en / len(words) >= EN_RATIO and fr * 3 <= en:
            out.append(s)
    return out


def jargon(text: str) -> list:
    return sorted({m.group(1).lower() for m in JARGON.finditer(prose(text))})


def rule_french(text: str, ctx: dict) -> "str | None":
    found = english(text)
    if found:
        return ("Texte en anglais (CLAUDE.md : « Répondre en français » ; Vincent, 2026-11-23 : « arrête avec l'anglais, "
                f"écris toujours en français ») : « {found[0][:120]} ». Réécris ces phrases en français ; seuls le code, "
                "les chemins, les commandes et les libellés exacts entre guillemets restent tels quels.")
    words = jargon(text)
    if words:
        return ("Mots anglais (Vincent, 2026-11-23 : « aucun terme anglais […], traduire ») : "
                f"{', '.join(words)}. Traduis-les — pousser, récupérer, relais, envoi unique, remettre à jour, "
                "instable, retour ; un nom de fichier ou une commande va entre accents graves.")
    return None


# ------------------------------------------------------------------------------------------- fusion: merging offered

#: MERGING OFFERED TO VINCENT (« Merger »: « Il ne propose jamais à Vincent de merger lui-même une PR » ; « jamais
#: “mergée par Vincent” »)
OFFER_MERGE = re.compile(
    r"\b(?:veux|peux|pourrais|voudrais)[- ]tu\s+(?:la\s+|les\s+|le\s+)?(?:merger|fusionner)\b"
    r"|\btu\s+(?:peux|pourras|devras|dois)\s+(?:la\s+|les\s+|le\s+)?(?:merger|fusionner)\b"
    r"|\bà\s+toi\s+de\s+(?:la\s+|les\s+|le\s+)?(?:merger|fusionner)\b"
    r"|\bje\s+te\s+laisse\s+(?:la\s+|les\s+)?(?:merger|fusionner)\b"
    r"|\b(?:merge|fusionne)-la\b|\b(?:mergée?s?|fusionnée?s?)\s+par\s+(?:Vincent|toi)\b", re.I)


#: THE RULE ITSELF, SAID: « ne doit jamais être fusionnée par Vincent » (Codex, dd4480f0)
NEGATED = re.compile(r"\b(?:ne|n['’]|jamais|pas|non|aucune?)\b", re.I)


def rule_merge(text: str, ctx: dict) -> "str | None":
    t = prose(text)
    m = next((m for m in OFFER_MERGE.finditer(t) if not NEGATED.search(t[_sentence(t, m.start(), m.end())[0]:m.start()])),
             None)
    if not m:
        return None
    return ("Fusion proposée à Vincent (docs/LIVRAISON.md, « Merger » : l'agent intègre lui-même jusqu'au résultat livré "
            f"et ne propose jamais à Vincent de merger) : « {m.group(0)} ». Fusionne toi-même par "
            "`scripts/merge_when_green.sh` ; si une ratification lui est réservée, demande seulement elle — « ratifiée "
            "par Vincent, puis mergée par l'agent ».")


# ------------------------------------------------------------------------------------- codex: a Codex verdict reported

#: A CODEX FINDING OR VERDICT REPORTED (« La chaîne de qualité »: « jamais un avis Codex écrit sans sortie obtenue »)
CODEX_SAID = re.compile(
    r"\bCodex\s+(?:n'a\s+(?:relevé|trouvé|vu)|ne\s+(?:relève|trouve)|a\s+(?:relevé|trouvé|approuvé|validé)|approuve)\b"
    r"|\b(?:revue|relecture|passe)s?\s+(?:adverse\s+)?(?:de\s+|par\s+)?Codex\s+(?:est\s+|a\s+été\s+)?(?:favorable|"
    r"sans\s+constat|n'a\s+|ne\s+(?:relève|trouve)|a\s+(?:trouvé|relevé)|approuve|trouve|relève)", re.I)


def codex_obtained(record: Path = CODEX, now: "float | None" = None) -> bool:
    """A Codex review obtained (exit 0) in the last day, on this Mac."""
    now = time.time() if now is None else now
    try:
        runs = json.loads(record.read_text(encoding="utf-8")).get("runs") or []
    except (OSError, ValueError, AttributeError):
        return False
    return any(r.get("exit") == 0 and now - float(r.get("epoch") or 0) < CODEX_S for r in runs)


def rule_codex(text: str, ctx: dict) -> "str | None":
    t = prose(text)
    for m in CODEX_SAID.finditer(t):
        start, _ = _sentence(t, m.start(), m.end())
        if NOT_YET.search(t[start:m.start()]):
            continue
        if codex_obtained(ctx.get("codex", CODEX), ctx.get("now")):
            return None
        return ("Avis de Codex sans revue obtenue (docs/LIVRAISON.md, « La chaîne de qualité » : « jamais un avis Codex "
                f"écrit sans sortie obtenue ») : « {m.group(0)} », mais aucune revue `scripts/codex_review.py` sortie en 0 "
                "depuis 24 heures sur ce Mac. Lance la revue (`python3 scripts/codex_review.py code --cwd <worktree> "
                "--base origin/main`) et rapporte sa sortie, ou dis que Codex a échoué et quel repli a eu lieu.")
    return None


RULES = (("dora", rule_dora), ("references", rule_references), ("recommandation", rule_recommendation),
         ("commande", rule_command), ("francais", rule_french), ("fusion", rule_merge), ("codex", rule_codex))
#: CLAUDE CODE'S OWN LINES, NOT THE ASSISTANT'S: an API error, a usage limit, an interruption
SYNTHETIC = re.compile(r"^\s*(?:API Error\b|You've hit your\b|Claude AI usage limit\b|Prompt is too long\b|"
                       r"Request (?:was )?(?:aborted|interrupted)\b|No response requested\b|\[Request interrupted)", re.I)


def judge(text: str, ctx: "dict | None" = None) -> list:
    """`[(rule, reason)]`, the rules this message breaks."""
    ctx = ctx or {}
    if not text or SYNTHETIC.match(text):
        return []
    return [(key, why) for key, why in ((k, rule(text, ctx)) for k, rule in RULES) if why]


# ---------------------------------------------------------------------------------------------------------- the hook


def last_message(transcript: str, window: int = 4 << 20) -> str:
    """The last assistant message in a transcript (JSONL): its text blocks after the turn's last tool call."""
    p = Path(transcript)
    with p.open("rb") as fh:
        fh.seek(max(0, p.stat().st_size - window))
        lines = fh.read().decode("utf-8", errors="replace").split("\n")
    seg = []
    for line in reversed(lines):
        if not line.startswith("{"):
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("isSidechain"):
            continue
        content = (e.get("message") or {}).get("content")
        if e.get("type") == "user":
            break
        if e.get("type") != "assistant" or not isinstance(content, list):
            continue
        if any(isinstance(b, dict) and b.get("type") == "tool_use" for b in content):
            break
        texts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
        if texts:
            seg.insert(0, "\n".join(texts))
    return "\n\n".join(seg)


def _state(session: str) -> Path:
    return STATE / (re.sub(r"[^\w-]", "_", session or "session") + ".json")


def decide(event: dict, ctx: "dict | None" = None) -> "dict | None":
    """What the hook prints: a refusal, a warning, or None (the turn ends)."""
    ctx = dict(ctx or {})
    ctx.setdefault("cwd", event.get("cwd") or os.getcwd())
    text = event.get("last_assistant_message")
    if not isinstance(text, str):
        text = last_message(event["transcript_path"]) if event.get("transcript_path") else ""
    broken = judge(text, ctx)
    state = _state(str(event.get("session_id") or ""))
    if not broken:
        try:
            state.unlink()
        except OSError:
            pass
        return None
    if event.get("stop_hook_active"):
        try:
            before = set(json.loads(state.read_text(encoding="utf-8")).get("blocked") or [])
        except (OSError, ValueError, AttributeError):
            before = None                                   # unknown: never refuse twice
        fresh = [] if before is None else [(k, w) for k, w in broken if k not in before]
        if not fresh:
            return {"systemMessage": "Contrôle des messages : après correction, ce message enfreint encore "
                                     f"{', '.join(k for k, _ in broken)} — le tour se termine pour ne pas boucler ; "
                                     "à corriger au prochain message."}
        blocked, broken = sorted(before | {k for k, _ in fresh}), fresh
    else:
        blocked = [k for k, _ in broken]
    try:
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps({"blocked": blocked, "at": time.time()}), encoding="utf-8")
    except OSError:
        pass
    return {"decision": "block",
            "reason": "Message refusé par le contrôle des règles (scripts/message_rules.py) — corrige-le avant de "
                      "terminer le tour :\n" + "\n".join(f"- {w}" for _, w in broken)}


def hook(stdin) -> int:
    if os.environ.get("OI_MESSAGE_RULES", "").lower() in ("off", "0", "no"):
        return 0
    try:
        out = decide(json.loads(stdin.read() or "{}"))
    except Exception as exc:                                # noqa: BLE001 — the turn is never held by this check's failure
        out = {"systemMessage": f"Contrôle des messages non exécuté ({type(exc).__name__}) : ce message n'a pas été "
                                "vérifié."}
    if out:
        sys.stdout.write(json.dumps(out, ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["hook"]:
        return hook(sys.stdin)
    if argv[:1] == ["check"] and len(argv) == 2:
        broken = judge(Path(argv[1]).read_text(encoding="utf-8"), {"cwd": os.getcwd()})
        for k, w in broken:
            print(f"{k}: {w}")
        return 1 if broken else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
