#!/usr/bin/env python3
"""STAGE 1 — the X source, via Grok. The one Vincent asked for.

    PYTHONPATH=src ./.venv/bin/python analysis/harvest_x.py
    PYTHONPATH=src ./.venv/bin/python analysis/harvest_x.py --write \
        --captured 2026-08-12

Vincent, 2026-08-12: *« Est-ce qu'on récupère les trades ideas de X via
Grok ? Il y a des idées tous les jours »*. The answer was no. It was
source #1 of `docs/IDEA-ENGINE.md`, specified across five scored rounds
and never built.

WHY THIS SOURCE MATTERS MORE THAN THE OTHER ONE
-----------------------------------------------
`harvest.py` reads our own journal, and the first real run showed it is
CIRCULAR at this N: it needs five observations per anomaly and the whole
journal holds ten resolutions, so the source built to diagnose a starved
funnel is starved by it. This source is not — X produces ideas every day
regardless of how thin our tape is, and Grok has live access to it that
no other voice in the panel has.

It is also the source the temporal lock was invented for: an idea from
outside our tape did not come from the window it will be tested on, so
it is the CLEANEST input the lab can take. That is the opposite of the
journal harvest, which is the most dangerous one.

WHAT IT DOES AND DOES NOT PRODUCE
---------------------------------
It produces CANDIDATE MECHANISMS — "when X happens, Y tends to follow,
because Z" — and nothing else. No level, no direction, no size, no
number that could ever reach a card. Turning a mechanism into
deterministic rules stays the human/agent work, and it stays the
bottleneck on purpose: the denominator prices claims, not ideas.

WHAT IS CHECKED, AND WHAT IS NOT
--------------------------------
Capture needs ATTRIBUTION — at least one named account whose post URL
carries that same author — and a trigger that is SPECIFIABLE from market
data alone. Those are the two things that decide whether an idea can ever
become a detector.

There is deliberately NO popularity bar and NO account priority — see
NO POPULARITY GATE below. Counting how many strangers repeat a mechanism
measures the crowd, not the edge; steering toward a style of account
decides in advance what may be discovered. Both were removed on
2026-08-12, and both had looked like rigour.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import harvest as hv                                       # noqa: E402

REPO = Path(__file__).resolve().parent.parent

#: NO POPULARITY GATE. There was one — "at least two distinct accounts
#: describing the same mechanism" — and it was wrong, removed 2026-08-12
#: on Vincent's objection (*« cette règle de 2 comptes… n'importe quoi,
#: ça n'a aucun sens »*). He is right, and it is worth writing down why,
#: because the rule LOOKED like rigour, which is how it got adopted from
#: an AI panel suggestion without being challenged:
#:
#:   - It measures POPULARITY, not validity. For a trading edge that is
#:     the wrong sign: a mechanism ten accounts repeat is more likely to
#:     be in the price already, not less.
#:   - It measures an ARTEFACT of retrieval. Whether the model reports
#:     one account or five for a mechanism depends on how it grouped and
#:     how many searches it ran — a property of the search, not of the
#:     market.
#:   - The real filter is downstream and already exists: an idea only
#:     matters once it is a deterministic detector measured against the
#:     null arm on our own tape. Agreement between strangers adds nothing
#:     to that falsification, and the denominator prices claims, not
#:     ideas.
#:   - And it was an ANTI-VOLUME filter at the top of a funnel starved at
#:     0.33 setups/day — optimising against the actual problem.
#:
#: What survives is the handle RECORD (Vincent asked for it, and it gives
#: a per-trader quality signal over months) and the attribution CHECK,
#: which catches a fabricated URL. Neither of those is a popularity bar.

#: MEASURED COST, twice, and the second measurement is the live one.
#:
#: The first working run billed about **$0.23 a call** — 180k input
#: tokens (142k cached) for 17 server-side X searches — against the
#: $2-4/month I had written when specifying this source. Three times the
#: estimate, and the estimate was in the plan.
#:
#: The written search plan then cut 17 searches to 3. The first
#: production-shaped run under it (2026-08-13, on the VPS) billed
#: **$0.069** for 23 624 input tokens and 5 X calls, and returned FOUR
#: attributed mechanisms with 18 citations — so the cut did not buy
#: silence. Weekdays only, that is about **$1.50 a month** against the
#: ~$50 cap.
#:
#: The driver is retrieval, not generation, which is why shortening the
#: prompt saves almost nothing and cutting searches saves ~70%. One
#: earlier call spent 3655 of its 3660 output tokens on reasoning and
#: emitted `[]` — the same question, same window, returns four mechanisms
#: or none. That variance is a property of the source, and a count of
#: empty days is not a market fact until it is understood.
COST_PER_CALL_USD = 0.07

#: The question, FIXED. A prompt that changes with the market is a
#: selection rule in disguise: today's wording would decide which of
#: today's ideas exist, and nobody could tell afterwards whether the flow
#: changed or the question did.
#:
#: THE MODEL REPORTS, OUR CODE JUDGES — and the first version of this
#: prompt broke that. Telling the model "un compte sans URL ne compte
#: pas" put OUR gate inside ITS job, so ideas it saw but could not fully
#: attribute never reached us, and the refusal ledger went blind: we
#: could not even count what we were losing. That inverts the whole
#: design, in which every refusal is traced with its motive precisely so
#: a filter that is too strict announces itself.
#:
#: THE COST ADVICE, SORTED (2026-08-12, Grok's own optimisation pass).
#: One factual correction reorders its whole ranking: shortening the
#: PROMPT saves almost nothing. Measured, the call carried 180 617 input
#: tokens of which the prompt is about 1 000 — cutting it by 70% saves
#: ~0.5%. The cost is RETRIEVAL, not instruction.
#:
#: So the only real lever is the search count, adopted above: 17 -> 3
#: measured at -82%. Its effect on QUALITY is unmeasured (the one capped
#: call also returned `[]`, at n=1), and the yield count is what will
#: settle that.
#:
#: Three of its recommendations are REFUSED, and they are the same shape:
#: a whitelist of 8 "priority" accounts, a `min_faves:3` filter on the
#: search itself, and "stop searching once you have 3+ strong
#: mechanisms" — which uses the model's own `strength` as a stopping
#: rule, i.e. to decide. Every one of them saves money by NARROWING THE
#: APERTURE, which is precisely what this source must not do, and
#: `min_faves` is the two-account popularity rule wearing a search
#: operator.
#:
#: WHAT WAS REFUSED, AND WHAT THAT REFUSAL BECAME. Grok proposed naming
#: priority orderflow handles; that was refused as circular — we would
#: have measured agreement among accounts we pre-selected. Vincent then
#: pushed the same argument further and he was right: *« il ne faut pas
#: limiter les comptes au style »*. Prioritising a STYLE is the same
#: pre-selection wearing looser clothes — a mechanism from a macro
#: trader, an options specialist or someone who does not use this
#: vocabulary would be buried. So no account steering of any kind
#: survives.
#:
#: `strength` was also refused, as a model-asserted number. It is now
#: RECORDED instead, because the objection was to it DECIDING, not to it
#: existing: nothing gates on it, and stored beside the outcome it turns
#: from a hidden opinion into a testable one.
#:
#: Measured on 2026-08-12: the written search plan cut 17 searches to 3,
#: 180k input tokens to 15k and $0.226 to $0.040 — and returned `[]`
#: where the unplanned call had returned four mechanisms hours earlier
#: on the same tape. Cheaper by 82%, and empty. Two changes had shipped
#: together (the plan AND the in-prompt filter), so this loosens ONE of
#: them, to keep the next measurement attributable.
#: The window phrase, because "the last 24 hours" is wrong on a Monday:
#: it would harvest Sunday, and the weekend tape is exactly what the
#: weekday-only guard exists to avoid (Vincent: *« les requêtes ne
#: tournent évidemment pas le week-end non plus »*). On Monday the window
#: reaches back to Friday instead.
def window_phrase(day: str) -> str:
    try:
        y, m, d = (int(part) for part in day.split("-"))
        monday = date(y, m, d).weekday() == 0
    except (ValueError, AttributeError):
        monday = False
    if monday:
        return ("depuis la clôture de vendredi (ignore le week-end : la "
                "tape y est trop mince pour dire quoi que ce soit)")
    return "sur les dernières 24 heures"


#: Grok's own rewrite of this prompt, adopted 2026-08-12 on Vincent's
#: instruction, with two notes on what that changes.
#:
#: `strength` is now RECORDED. It was refused earlier as a model-asserted
#: number, and that objection stands against using it to DECIDE — nothing
#: gates on it. Stored beside the outcome it becomes the opposite of a
#: hidden judgement: a testable hypothesis, since months from now the
#: register can say whether "strong" ideas actually survived
#: specification more often. A number that predicts nothing is then
#: droppable on evidence rather than on taste.
#:
#: The account priority is a STYLE, not a whitelist — "orderflow, CVD,
#: volume profile" rather than named handles. The earlier refusal was
#: specifically about naming accounts, which would have made the
#: attribution signal circular; a topical focus does not.
QUESTION_TEMPLATE = """Tu es un extracteur spécialisé d'idées de trading
intraday.

Mission du jour : analyser X {window} et extraire uniquement les setups
de trading intraday (scalping / day trading) sur BTC, ETH et SOL qui
contiennent un MÉCANISME CAUSAL clair ou fortement implicite.

### Définition d'un mécanisme valide
Un mécanisme est valide s'il explique une relation de type :
« Quand [condition observable de marché] se produit → [comportement de
prix] a tendance à suivre, parce que [raison orderflow / liquidité /
positionnement / volume / funding / OI / structure] »

Formulations acceptées (exemples) :
- absorption of aggressive selling while price holds → squeeze
- liquidity attracts price before the next directional decision
- CVD divergence + falling OI → weak move / potential reversal
- stop run into thin liquidity → exaggerated move then reversal if reclaimed
- rapid price rise + rising OI + positive funding → vulnerable to long liquidations
- POC / Value Area migration + acceptance → change of auction

### À exclure systématiquement
- Commentaires de prix purs (« BTC looks strong »)
- Prédictions sans mécanisme
- Niveaux d'entrée / stop / target isolés
- Analyses purement techniques sans raison orderflow/liquidité/positionnement
- Mécanismes purement macro ou multi-jours
- Opinions sans condition observable

### Format de sortie (strict)
Réponds UNIQUEMENT par un tableau JSON. Aucun texte avant ou après.

Chaque objet doit contenir exactement :
{{
  "mechanism": "phrase claire au présent général, sans niveau de prix, sans direction actuelle, sans échéance",
  "trigger": "condition observable la plus précise possible (idéalement codable avec bougies + CVD/delta/OI/funding/volume/liquidations/FVG/OB/VWAP)",
  "instruments": ["BTC"] ou ["ETH"] ou ["SOL"] ou combinaison,
  "accounts": [
    {{"handle": "@xxx", "post_url": "https://x.com/xxx/status/ID"}}
  ],
  "specifiable": true/false,
  "strength": "strong" | "moderate" | "weak",
  "notes": "optionnel – info utile (ex: plusieurs comptes, thread important, nuance)"
}}

Règles :
- Regroupe les posts qui décrivent le même mécanisme sous une seule entrée.
- Inclus TOUT mécanisme qui passe le filtre, même s'il n'est exprimé que
  par un seul compte ou que l'URL est manquante (dans ce cas
  "post_url": null).
- Ne mets QUE des comptes et des URLs que tu as réellement lus :
  n'invente jamais une URL et ne la reconstruis pas à partir d'un nom.
- Ne filtre pas toi-même sur la qualité perçue : le tri se fera ensuite.
- Si aucun mécanisme valide → retourne simplement []

### Stratégie de recherche obligatoire
BUDGET DE RECHERCHE : au plus TROIS appels, avec une limite de 5 à 6
résultats chacun. C'est le seul levier de coût qui ait été mesuré — 17
recherches contre 3, soit -82 % — et il ne rétrécit pas l'ouverture,
il évite les requêtes redondantes. N'alterne pas keyword et sémantique
sur les MÊMES termes : c'est payer deux fois la même chose.

Combine dans ces appels :

Instruments : BTC OR ETH OR SOL OR Bitcoin OR Ethereum OR Solana

Concepts orderflow/liquidité :
CVD OR "order flow" OR delta OR absorption OR divergence OR "stop run"
OR "stop hunt" OR "liquidity grab" OR "liquidity sweep" OR "open
interest" OR OI OR funding OR "volume profile" OR POC OR "value area"
OR FVG OR "fair value gap" OR "order block" OR VWAP OR "liquidation"

Marqueurs de causalité :
because OR "tends to" OR "leads to" OR "when ... then" OR attracts OR
causes OR "as a result" OR "parce que" OR "quand" OR "tend à"

N'écarte AUCUN compte a priori : un mécanisme peut venir d'un trader
macro, d'un spécialiste options, d'un compte peu suivi ou de quelqu'un
qui n'emploie pas ce vocabulaire. Ce qui compte est le mécanisme, jamais
qui le dit. Explore les threads et les réponses, pas seulement les posts
principaux — un mécanisme s'explique souvent dans une réponse.

Temps : strictement la fenêtre indiquée ci-dessus.

### Critères de strength
- strong : mécanisme très clair + formulé explicitement + idéalement
  plusieurs comptes ou fort engagement
- moderate : mécanisme compréhensible et utile, même s'il est un peu
  moins net
- weak : mécanisme présent mais flou ou faiblement étayé"""


def question(day: "str | None" = None) -> str:
    """The prompt for a given day, with its window resolved."""
    return QUESTION_TEMPLATE.format(
        window=window_phrase(day or date.today().isoformat()))


#: Back-compat for callers and tests that read a plain constant.
QUESTION = question("2026-08-12")

#: LA SECONDE QUESTION FIGÉE — les mécanismes SPÉCIFIQUES AU WEEK-END
#: (2026-08-23, Vincent : *« il y a probablement des setups spéciales
#: week-end à chercher. Le but est d'augmenter le débit »*, le jour où
#: la strate d'observation intraday-2.8-weekend est entrée en
#: production). Une question à part, figée à sa date comme la première :
#: modifier la question quotidienne aurait rendu tout changement de
#: rendement inattribuable (la doctrine « une question qui bouge est une
#: règle de sélection déguisée »), et sa fenêtre du lundi — qui SAUTE le
#: week-end, décision de Vincent du 2026-08-12 — reste intacte : les
#: deux décisions coexistent explicitement au lieu que la nouvelle
#: écrase l'ancienne en silence. Même contrat que la première :
#: attribution par compte nommé, déclencheur spécifiable, budget de
#: trois recherches, aucun pilotage de compte ou de style.
WEEKEND_QUESTION = QUESTION_TEMPLATE.format(
    window="sur le week-end qui vient de s'écouler (samedi et dimanche)"
) + """

### Focalisation week-end (obligatoire pour CETTE mission)
Ne retiens QUE les mécanismes dont la condition ou la raison est
SPÉCIFIQUE au week-end : carnet mince, CME fermé, événements de funding
du samedi/dimanche, cascades de liquidation sur faible profondeur,
comportement de l'ouverture du dimanche soir / re-ouverture CME, écarts
week-end (« CME gap »), rotations propres aux sessions sans horaires de
bourse US. Un mécanisme valable tous les jours n'appartient PAS à cette
moisson — il sera capté par la moisson quotidienne."""


#: HOW THIS ENDPOINT WAS FOUND — six probe rounds on 2026-08-12,
#: recorded so nobody re-derives it and nobody trusts prose over the
#: API's own answers:
#:
#:   1. `search_parameters` on /v1/chat/completions -> 410 Gone, naming
#:      the Agent Tools API as the replacement.
#:   2. On that endpoint `tools[0].type` accepts only `function` or
#:      `live_search`; `x_search` and `x_keyword_search` are rejected
#:      exactly like a deliberately bogus string.
#:   3. `sources` is a sibling of `type` there, not a nested key.
#:   4. Its source types are `x`, `web`, `news`, `rss`.
#:   5. And a WELL-FORMED `live_search` body still returns 410 —
#:      deserialization runs BEFORE the deprecation gate, so the shape
#:      parsed and was refused on policy. That endpoint is dead for
#:      search, unconditionally.
#:   6. On /v1/responses the same falsification gave a different and
#:      complete set: `function`, `web_search`, `x_search`,
#:      `image_generation`, `collections_search`, `file_search`,
#:      `code_execution`, `code_interpreter`, `mcp`, `shell`.
#:      `x_search` works, `live_search` does not exist here.
#:
#: Two lessons worth more than the schema. Grok's own account of its API
#: named `x_keyword_search` and the model `grok-3` — a tool that does not
#: exist and a model its own provider no longer serves; a model
#: self-describing its API is not evidence. And the docs are a
#: client-rendered shell that curl cannot read, so the API's own error
#: bodies were the only documentation available — which is why every
#: round sent something deliberately impossible.

#: THE RESPONSES API — this is where Grok reads X, and it is a different
#: endpoint from the panel's, with a different request and response
#: shape. `input`, not `messages`.
RESPONSES_URL = "https://api.x.ai/v1/responses"

#: The tool, established by asking the API rather than by believing
#: anyone. Sending a deliberately impossible type made the deserializer
#: enumerate its COMPLETE accepted set: `function`, `web_search`,
#: `x_search`, `image_generation`, `collections_search`, `file_search`,
#: `code_execution`, `code_interpreter`, `mcp`, `shell`. Grok's own
#: account of its API had said `x_keyword_search`; that is rejected here
#: exactly like a bogus string, which is why a model self-describing its
#: own API is not evidence.
TOOLS = [{"type": "x_search"}]

#: `grok-4` — configured for the panel — is ABSENT from /v1/models,
#: which serves grok-4.3, grok-4.5, grok-4.20-*. It still answers on
#: chat/completions, but this source uses the id the vendor's own
#: quickstart uses and that was verified working here. The panel's
#: constant is left alone: a pipeline model is a product decision.
X_MODEL = "grok-4.5"


def _vendor_call(prompt: str, question: str) -> dict:
    """The live call, returning the FULL response.

    Full, not just the text, because the TOOL CALLS are the evidence
    that the search actually ran. Without that evidence, "the source is
    quiet" and "the source is not plugged into X" are the same output —
    a confusion this file made twice before the proof became structural.
    """
    from openinterests.data.http import post_json          # noqa: PLC0415
    key = os.environ.get("XAI_API_KEY")
    if not key:
        raise RuntimeError("XAI_API_KEY absent: the X source is not wired")
    body = {"model": os.environ.get("OI_X_MODEL", X_MODEL),
            "input": f"{prompt}\n\n{question}",
            "tools": TOOLS}
    return post_json(RESPONSES_URL, body,
                     headers={"Authorization": f"Bearer {key}"}, timeout=300)


def unpack(resp: dict) -> tuple:
    """(text, searches, annotations) from a Responses-API payload.

    The Responses API returns an `output` LIST of items — reasoning,
    tool calls, then the message — rather than a single choice. The
    answer is the last `message` item's text; the searches are the
    `custom_tool_call` items, and they are the better proof of live
    retrieval than any citation field: a citation list can be empty for
    a dozen reasons, but a tool call that ran is a tool call that ran.
    """
    if not isinstance(resp, dict):
        return "", [], []
    text, searches, annotations = "", [], []
    for item in resp.get("output") or []:
        kind = item.get("type")
        if kind in ("custom_tool_call", "tool_call", "function_call"):
            searches.append(item.get("name") or kind)
        elif kind == "message":
            for block in item.get("content") or []:
                if block.get("text"):
                    text = block["text"]
                annotations.extend(block.get("annotations") or [])
    return text, searches, (annotations or list(resp.get("citations") or []))


def parse_array(text: str) -> list:
    """Le tableau JSON de la réponse, tolérant sur l'emballage (prose,
    code fence) et STRICT sur la structure. Partagé avec x_setups.py —
    une deuxième extraction divergerait au premier modèle qui change son
    emballage (surface jumelle)."""
    if not text:
        return []
    blob = text.strip()
    fence = re.search(r"```(?:json)?\s*(.+?)```", blob, re.S)
    if fence:
        blob = fence.group(1).strip()
    if not blob.startswith("["):
        start, end = blob.find("["), blob.rfind("]")
        if start == -1 or end <= start:
            return []
        blob = blob[start:end + 1]
    try:
        rows = json.loads(blob)
    except ValueError:
        return []
    return rows if isinstance(rows, list) else []


def parse(text: str) -> list:
    """Ideas from the model's answer, tolerantly.

    A model that wraps its JSON in prose or a code fence has still
    answered; a run that throws that away pays for a call and reports
    nothing. What is NOT tolerated is inventing structure — a row missing
    `mechanism` is dropped, because a mechanism is the only thing this
    source exists to produce.
    """
    out = []
    for row in parse_array(text):
        if isinstance(row, dict) and str(row.get("mechanism") or "").strip():
            out.append(row)
    return out


def _slug(mechanism: str) -> str:
    """A stable scope for the anomaly id, so the same mechanism captured
    on two days is ONE entry and not two. Lowercased, punctuation
    dropped, first eight words — enough to be stable against rewording,
    coarse enough that two genuinely different mechanisms do not
    collide."""
    words = re.findall(r"[a-z0-9]+", mechanism.lower())
    return "-".join(words[:8])


def qualify(rows: list) -> tuple:
    """(kept, refused) — capture needs ATTRIBUTION, not agreement.

    THE BAR MOVED, on evidence, 2026-08-12. The first real harvest out of
    the Grok app returned five mechanisms, each attributed to exactly one
    account with a verifiable post URL — and the two-account rule refused
    all five. A filter biting 100% on day one is not a strict filter, it
    is a filter in the wrong place.

    So the rule that survives at CAPTURE is the one that cannot be faked:
    at least one named account whose post URL carries that same author.
    The two-account rule keeps its full force one step later, deciding
    what may be SPECIFIED — `ready` on the pool row. Nothing is weakened;
    the register simply stops throwing away attributed observations
    before anyone can count them.

    That also makes the queue self-correcting: an idea's id is stable
    across days, so a second account describing the same mechanism next
    week finds the entry already waiting for it.

    Refusals are returned rather than dropped: without a trace, a refusal
    is indistinguishable from an idea never captured, and the sequence of
    refusals is what measures whether this source is worth its bill.
    """
    kept, refused = [], []
    for row in rows:
        handles, posts, problems = validate_accounts(row.get("accounts"))
        if not handles:
            # Fall back to a bare handle list, which the register keeps
            # but which cannot clear the gate — no post, no proof.
            unverified = normalise_handles(row.get("handles"))
            if unverified:
                refused.append((row, f"{len(unverified)} compte(s) nommé(s) "
                                     f"sans URL de post vérifiable "
                                     f"({', '.join(unverified)})"))
                continue
        row["_posts"] = posts
        row["_problems"] = problems
        if not handles:
            # An idea that cannot name its accounts cannot have its
            # filter checked, and an unverifiable filter is not a filter.
            # Strict on purpose, and traced — WITH THE NAMES: a refusal
            # that says only "nobody named" loses the very thing the
            # register exists to keep, and a refusal nobody can audit is
            # indistinguishable from an idea that never arrived.
            detail = ("; ".join(problems) if problems
                      else "aucun compte nommé")
            refused.append((row, f"{detail} — le filtre ne peut pas être "
                                 "vérifié"))
        elif not row.get("specifiable"):
            refused.append((row, "non spécifiable en règles déterministes"))
        else:
            row["handles"] = handles
            row["posts"] = posts
            kept.append(row)
    return kept, refused


#: X handles are 1-15 characters of [A-Za-z0-9_]. Anything else is not a
#: handle, whatever the model called it.
HANDLE_RE = re.compile(r"^[A-Za-z0-9_]{1,15}$")

#: A real post URL carries its AUTHOR in the path — which is what makes
#: an attribution checkable without a network call. `/i/status/<id>` is
#: the anonymous form the API's own citations use: a valid post, but one
#: that attributes nothing.
POST_RE = re.compile(
    r"^https?://(?:www\.)?(?:x|twitter)\.com/([A-Za-z0-9_]{1,15})/status/(\d+)")


def validate_accounts(value) -> tuple:
    """(handles, posts, problems) — attribution the model cannot fake.

    Grok's own advice on this was right and is the reason it is code and
    not a prompt line: *« sans l'étape de validation, aucune formulation
    de prompt seule n'est fiable à 100 % sur les handles/URLs »*. Models
    invent plausible `status/…` links.

    Three checks, none of which needs the network:
      - the handle is shaped like a handle;
      - the post URL is shaped like a post URL;
      - the AUTHOR IN THE URL is the handle claimed. This one is free and
        catches the expensive error — a real post attributed to the wrong
        trader would put an innocent name in the register and, worse,
        make two citations of one author look like two distinct accounts.

    A handle with no verifiable post is kept in `problems` and does NOT
    count toward the two-account gate: an unverifiable claim does not get
    to decide anything, which is the rule this whole day has been about.
    """
    if isinstance(value, dict):
        value = [value]
    elif not isinstance(value, (list, tuple)):
        # A model answering the OLD shape — `accounts: 9`, a bare count —
        # must not crash the harvest. It attributes nothing, so it
        # validates to nothing, which is also the correct verdict.
        value = []
    handles: list = []
    posts: list = []
    seen_status: set = set()
    problems: list = []
    for item in value or []:
        if isinstance(item, str):
            item = {"handle": item}
        if not isinstance(item, dict):
            continue
        handle = str(item.get("handle") or "").strip().lstrip("@")
        url = str(item.get("post_url") or item.get("url") or "").strip()
        if not HANDLE_RE.match(handle):
            problems.append(f"handle invalide : {handle or '(vide)'}")
            continue
        match = POST_RE.match(url)
        if not match:
            problems.append(f"@{handle} sans URL de post vérifiable")
            continue
        author, status_id = match.group(1), match.group(2)
        if author.lower() != handle.lower():
            problems.append(
                f"@{handle} attribué à un post de @{author}")
            continue
        if status_id in seen_status:
            continue
        seen_status.add(status_id)
        if handle.lower() not in handles:
            handles.append(handle.lower())
            posts.append(url)
    return handles, posts, problems


def normalise_handles(value) -> list:
    """Distinct @handles from a bare list, lowercased, order preserved.

    Kept for the shape where a handle arrives without its post — those
    are recorded but never counted, so this exists to read them, not to
    qualify them.
    """
    if isinstance(value, str):
        value = [value]
    out: list = []
    for item in value or []:
        handle = str(item).strip().lstrip("@").lower()
        handle = handle.split("/")[-1].split("?")[0]
        if handle and handle not in out:
            out.append(handle)
    return out


def to_anomalies(rows: list) -> list:
    """Pool entries in the shape `harvest.py` already writes, so the two
    sources share one file, one dedupe and one reader."""
    out = []
    for row in rows:
        mechanism = str(row["mechanism"]).strip()
        scope = _slug(mechanism)
        instruments = row.get("instruments") or []
        if isinstance(instruments, str):
            instruments = [instruments]
        handles = normalise_handles(row.get("handles"))
        posts = [str(p) for p in (row.get("posts") or []) if p]
        out.append({
            "kind": "x_mechanism", "scope": scope,
            "observation": (
                f"{mechanism} — déclencheur : "
                f"{str(row.get('trigger') or '').strip() or 'non précisé'} "
                f"· instruments : {', '.join(map(str, instruments)) or '—'} "
                f"· traders : {', '.join('@' + h for h in handles)}"
                + (f" · force déclarée : {row.get('strength')}"
                   if row.get("strength") else "")
                + (f" · note : {str(row.get('notes')).strip()}"
                   if row.get("notes") else "") + "."),
            # The count is DERIVED from the named handles, never taken
            # from the model's assertion: a number nobody can check is
            # not a measurement.
            "n": len(handles), "mean_r": None,
            "handles": handles, "posts": posts,
            # RECORDED, never decisive. `strength` is the model's own
            # judgement, so it may not gate anything — but stored beside
            # the outcome it stops being a hidden opinion and becomes a
            # testable one: months from now the register can say whether
            # "strong" ideas actually survived specification more often.
            # A field that predicts nothing is then droppable on
            # evidence rather than on taste.
            "strength": (str(row.get("strength")).strip().lower()
                         if row.get("strength") else None),
            "notes": (str(row.get("notes")).strip()
                      if row.get("notes") else None),
            "id": hashlib.sha256(
                f"x_mechanism:{scope}".encode()).hexdigest()[:12]})
    return out


def harvest_x(caller=None, question_text=None) -> dict:
    """One call, parsed, filtered. `caller` is injectable so the tests
    never touch the network — the seam `oi_fetcher` had to be added
    retroactively for, and which no new fetch ships without.

    The response is carried out RAW alongside the parsed ideas. The first
    live run returned nothing and the render said "empty day", which made
    two entirely different facts look identical: the source was quiet, or
    the source answered in a shape `parse` drops. That is the same defect
    as a gate ruling on an unstamped population — an absence of
    measurement wearing the clothes of a measurement — and it is the
    second time in one day, so the diagnostic is now part of the return
    rather than something to add when it bites.
    """
    caller = caller or _vendor_call
    # `question_text` : la SECONDE question figée (WEEKEND_QUESTION) —
    # jamais un texte libre. Le défaut reste la question quotidienne.
    q = question_text or QUESTION
    followup = ("Réponds pour le week-end qui vient de s'écouler."
                if question_text is not None
                else "Réponds pour les dernières 24 heures.")
    resp = caller(q, followup)
    # A caller may hand back the full response or just its text; both are
    # accepted so the tests can stay strings while production carries the
    # citations that prove live search ran.
    text, searches, citations = (unpack(resp) if isinstance(resp, dict)
                                 else (resp or "", [], []))
    raw = parse(text)
    kept, refused = qualify(raw)
    return {"seen": len(raw), "kept": to_anomalies(kept), "refused": refused,
            "raw_len": len(text), "raw_prefix": text[:400],
            "searches": searches, "citations": citations,
            # The vendor's own accounting, carried out of the ONE call.
            # The probe used to make a second paid call just to read
            # this, which is both wasteful and misleading: two calls of a
            # source this variable are two different experiments, and
            # printing them side by side invites reading them as one.
            "usage": (resp.get("usage") or {}) if isinstance(resp, dict)
                     else {}}


def render(result: dict, pool: Path) -> str:
    out = ["# Moisson X — les mécanismes discutés ces 24 heures", ""]
    usage = result.get("usage") or {}
    ticks = usage.get("cost_in_usd_ticks")
    if ticks or usage.get("input_tokens"):
        # Cost on the page, every run. A source whose yield is variable
        # can only be judged on cost-per-idea over many days, and that
        # ratio is uncomputable if the price is not written down beside
        # the result.
        out.append(f"Coût : ~{(ticks or 0) / 1e10:.3f} $ · "
                   f"{usage.get('input_tokens')} tokens d'entrée.")
        out.append("")
    searches = result.get("searches") or []
    cites = result.get("citations") or []
    if searches:
        out.append(f"Recherche live : **{len(searches)} appel(s) X** "
                   f"({', '.join(sorted(set(searches)))})"
                   + (f", {len(cites)} citation(s)" if cites else "")
                   + " — le modèle a bien lu X.")
    else:
        # The line that turns an assumption into a reading. Without it,
        # "X was quiet" and "we never plugged into X" produce the same
        # page, which is how the first live run wasted a day. The proof
        # is the TOOL CALL, not the citation list: a citation list can be
        # empty for a dozen reasons, a tool call that ran is a fact.
        out.append("**ZÉRO recherche X** : le modèle a répondu de "
                   "mémoire. Tant que cette ligne dit zéro, cette source "
                   "n'est pas celle qu'on croit interroger, et un "
                   "résultat vide ne dit rien du marché.")
    out.append("")
    if not result["seen"]:
        if not result.get("raw_len"):
            out.append("La source n'a **rien renvoyé du tout** (réponse "
                       "vide). Ce n'est pas une journée calme, c'est un "
                       "appel qui n'a pas répondu — à traiter comme une "
                       "panne, pas comme une donnée.")
        else:
            # The distinction that cost a probe: a quiet day and an
            # unparseable answer are different facts, and rendering them
            # identically is how an absence of measurement passes for one.
            out.append(f"La source a répondu ({result['raw_len']} "
                       "caractères) mais **aucune idée n'a été extraite**. "
                       "Soit la journée est vide, soit la réponse n'a pas "
                       "la forme attendue — les 400 premiers caractères "
                       "ci-dessous tranchent :")
            out.append("")
            out.append("```")
            out.append(result.get("raw_prefix") or "")
            out.append("```")
        out.append("")
        out.append("Une journée vide est une donnée : c'est le compte des "
                   "journées vides qui dira si cette source vaut son "
                   "abonnement. Une journée illisible n'en est pas une.")
        return "\n".join(out) + "\n"
    known = hv.existing(pool)
    fresh = [i for i in result["kept"] if i["id"] not in known]
    out.append(f"{result['seen']} idée(s) vue(s) · "
               f"{len(result['kept'])} retenue(s) · "
               f"{len(fresh)} nouvelle(s) · "
               f"{len(result['refused'])} refusée(s).")
    out.append("")
    for item in result["kept"]:
        flag = "déjà captée" if item["id"] in known else "**nouvelle**"
        out.append(f"## {item['scope']} — {flag}")
        out.append("")
        out.append(item["observation"])
        out.append("")
    if result["refused"]:
        out.append("## Refusées, avec leur motif")
        out.append("")
        for row, why in result["refused"]:
            out.append(f"- {str(row.get('mechanism'))[:120]} — *{why}*")
        out.append("")
    out.append("Ces mécanismes ne sont PAS des trades : aucun niveau, "
               "aucune direction, aucune échéance. Les transformer en "
               "règles déterministes reste le travail, et reste le goulot.")
    return "\n".join(out) + "\n"


def is_weekday(day: str) -> bool:
    """True Monday-Friday, for a YYYY-MM-DD date.

    Weekends do not run (Vincent, 2026-08-12). The reason is the same one
    that made the scan weekday-only: the weekend tape is thin, so the
    ideas discussed over it describe a market that will not be there on
    Monday — and every weekend call would cost a real amount for a worse
    input. Unparseable dates return True: a guard that silently swallows
    a run because it could not read a date is worse than one that runs.
    """
    try:
        y, m, d = (int(part) for part in day.split("-"))
        return date(y, m, d).weekday() < 5
    except (ValueError, AttributeError):
        return True


def _write(result: dict, args, pool: Path) -> int:
    """Append the fresh ideas, whichever path produced them.

    One writer for the API call and the pasted answer: a second copy
    would drift, and the pool's dedupe and its temporal lock are exactly
    the invariants that must not differ between two ways in.
    """
    if not args.write:
        return 0
    # The lock is about WHEN THE IDEA WAS SEEN, and the two paths in here
    # differ on exactly that. A LIVE call harvests X at this instant, so
    # the clock is the true capture date and reading it back-dates
    # nothing. A PASTE (`--from`) carries an answer produced earlier —
    # possibly days earlier — and clocking that one would silently move a
    # measurement window, which is the garden of forking paths with extra
    # steps. So the requirement stays where it protects something.
    #
    # Found in production: with the requirement on both paths, the daily
    # runner harvested every morning and wrote nothing at all. The pool
    # did not exist on the box (probe, 2026-08-13).
    if not args.captured and args.source_file:
        print("--write depuis --from exige --captured YYYY-MM-DD : une "
              "réponse collée a été produite AVANT, et l'horloge la "
              "post-daterait")
        return 2
    captured = args.captured or date.today().isoformat()
    if not args.captured:
        print(f"date de capture horodatée : {captured} (appel vif — la "
              "moisson a lieu maintenant)")
    fresh = hv.to_write(result["kept"], pool)
    pool.parent.mkdir(parents=True, exist_ok=True)
    with pool.open("a", encoding="utf-8") as fh:
        for item in fresh:
            row = hv.entry(item, captured)
            row["source"] = "x"
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"{len(fresh)} idée(s) ajoutée(s) à {pool}.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pool", default=hv.POOL)
    ap.add_argument("--captured", default=None,
                    help="capture date (YYYY-MM-DD); required with --write")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--today", default=None,
                    help="date for the weekend guard (YYYY-MM-DD); "
                         "defaults to --captured, then to the clock")
    ap.add_argument("--force", action="store_true",
                    help="run even on a weekend")
    ap.add_argument("--from", dest="source_file", default=None,
                    help="read Grok's answer from a file ('-' for stdin) "
                         "instead of calling the API — for the answer "
                         "pasted out of the Grok app")
    ap.add_argument("--prompt", action="store_true",
                    help="print the prompt to paste into Grok, and exit")
    ap.add_argument("--focus", choices=("weekend",), default=None,
                    help="run the SECOND fixed question (weekend-specific "
                         "mechanisms) instead of the daily one — fired on "
                         "Mondays, over the weekend just past")
    args = ap.parse_args()
    if args.prompt:
        print(WEEKEND_QUESTION if args.focus == "weekend" else QUESTION)
        return 0
    pool = Path(args.pool)
    if not pool.is_absolute():
        pool = REPO / pool
    if args.source_file:
        # The pasted path. It skips the weekend guard and the API on
        # purpose: a human who has already asked Grok has already spent
        # the effort, and refusing to read their answer because it is
        # Saturday would throw away work rather than save a call.
        text = (sys.stdin.read() if args.source_file == "-"
                else Path(args.source_file).read_text(encoding="utf-8"))
        rows = parse(text)
        kept, refused = qualify(rows)
        result = {"seen": len(rows), "kept": to_anomalies(kept),
                  "refused": refused, "raw_len": len(text),
                  "raw_prefix": text[:400], "searches": ["collé à la main"],
                  "citations": [], "usage": {}}
        print(render(result, pool))
        return _write(result, args, pool)
    today = args.today or args.captured or date.today().isoformat()
    if args.focus == "weekend":
        # La question week-end se tire le LUNDI, sur le week-end qui
        # vient de passer — le seul jour où sa fenêtre est à la fois
        # complète et fraîche. Exit 0 les autres jours, comme le garde
        # ci-dessous : un mauvais jour n'est pas une panne.
        try:
            y, m, d = (int(x) for x in today.split("-"))
            monday = date(y, m, d).weekday() == 0
        except (ValueError, AttributeError):
            monday = False
        if not args.force and not monday:
            print(f"# Moisson X week-end — {today} n'est pas un lundi, "
                  "pas d'appel.")
            return 0
    elif not args.force and not is_weekday(today):
        # $0 and silent, like the scan's own weekend guard. Exit 0: a
        # weekend is not a failure, and a runner must not alert on it.
        print(f"# Moisson X — {today} est un week-end, pas d'appel.")
        return 0
    try:
        result = harvest_x(question_text=WEEKEND_QUESTION
                           if args.focus == "weekend" else None)
    except Exception as exc:  # noqa: BLE001
        # A daily cron that prints a traceback is noise, and noise is how
        # a broken source survives for weeks unnoticed. The vendor's own
        # error body carries the diagnosis — xAI's 410 named its
        # replacement API in the body — so it is printed, and the exit
        # code is non-zero so the runner cannot call this a good day.
        print("# Moisson X — LA SOURCE EST EN PANNE\n")
        print(f"`{type(exc).__name__}` : {exc}\n")
        print("Aucune idée n'est captée aujourd'hui, et ce n'est PAS une "
              "journée calme : le compteur de journées vides ne doit pas "
              "avancer sur une panne, sinon la source paraîtra stérile "
              "alors qu'elle est débranchée.")
        return 1
    print(render(result, pool))
    return _write(result, args, pool)


if __name__ == "__main__":
    raise SystemExit(main())
