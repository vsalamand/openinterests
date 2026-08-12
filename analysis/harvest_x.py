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

THE FILTER, AND WHY IT IS AT CAPTURE
------------------------------------
An idea enters only if **at least two distinct accounts** describe the
same mechanism (Gemini, idea-engine round 4). One trader narrating a
candle is noise; two describing the same mechanism independently is a
weak but real signal. The filter runs at capture because a queue full of
noise costs the scarcest thing in this project, which is attention, and
because filtering later means having already read it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import harvest as hv                                       # noqa: E402

REPO = Path(__file__).resolve().parent.parent

#: Distinct accounts required before an idea is captured at all.
MIN_ACCOUNTS = 2

#: The question, FIXED. A prompt that changes with the market is a
#: selection rule in disguise: today's wording would decide which of
#: today's ideas exist, and nobody could tell afterwards whether the flow
#: changed or the question did.
QUESTION = """Tu observes X (Twitter) sur les dernières 24 heures.

Liste les setups de trading intraday sur BTC, ETH et SOL qui sont
discutés avec un MÉCANISME CAUSAL EXPLICITE — « quand X se produit, Y
tend à suivre, parce que Z » — et non de simples commentaires de prix ou
des prédictions.

Pour chaque idée, donne :
- `mechanism` : le mécanisme en une phrase, au présent général, sans
  niveau de prix, sans direction sur le marché actuel, sans échéance.
- `trigger` : la condition observable qui déclencherait le setup, décrite
  assez précisément pour qu'un développeur puisse la coder.
- `instruments` : les instruments concernés.
- `accounts` : le nombre de comptes DISTINCTS que tu as vus décrire ce
  même mécanisme.
- `specifiable` : true si le déclencheur s'exprime en fonction de bougies
  et de données de marché seules, sans jugement humain à l'exécution.

Réponds UNIQUEMENT par un tableau JSON, sans texte autour.
Si rien ne qualifie, réponds `[]`."""


#: THE SOURCE IS BLOCKED AT THE VENDOR. Established by five probe rounds
#: on 2026-08-12, recorded here so nobody re-derives it:
#:
#:   1. `search_parameters` at the top level -> HTTP 410 Gone,
#:      "Live search is deprecated. Please switch to the Agent Tools API".
#:   2. `tools[0].type` accepts exactly `function` or `live_search` — the
#:      serde deserializer echoes its COMPLETE variant set. Both
#:      `x_search` and `x_keyword_search` (the latter is what Grok said
#:      about its own API) are rejected identically to a deliberately
#:      bogus string.
#:   3. `sources` is a SIBLING of `type` on the tool object, not a nested
#:      key: the 422 anchors at `tools[0]`, and supplying it nested
#:      changed nothing.
#:   4. Source types are `x`, `web`, `news`, `rss` — again the complete
#:      enumerated set, and the one piece of schema truth this cost us.
#:   5. And the well-formed body `{"type":"live_search","sources":
#:      [{"type":"x"}]}` STILL returns 410. Deserialization runs before
#:      the deprecation gate, so the shape parsed and was then refused on
#:      policy: the block is unconditional and downstream of anything the
#:      body can say.
#:
#: Migration target, named by the vendor's own error body: the Agent
#: Tools API, which its quickstart reaches through `/v1/responses` rather
#: than `/v1/chat/completions`. That is a different endpoint with a
#: different request and response shape, so it is a build, not a tweak —
#: and it needs Vincent's go, because the whole X source is worth what he
#: judges a daily idea flow to be worth.
#:
#: Until then this constant stays as the record of what was tried. The
#: call below still sends it, which is deliberate: the source reports a
#: BREAKDOWN every day rather than silently pretending X is quiet, and a
#: loud daily failure is the correct state for something that is broken.
#:
#: Also found, unrelated but load-bearing: `grok-4` (our configured id)
#: is absent from `/v1/models`, which serves `grok-4.3`, `grok-4.5`,
#: `grok-4.20-*`. It still answers — but a plain completion without
#: search invented BTC levels at "66-68k", which is exactly what the
#: citation count exists to expose.
SEARCH = {"mode": "on", "sources": [{"type": "x"}],
          "max_search_results": 30, "return_citations": True}


def _vendor_call(prompt: str, question: str) -> dict:
    """The live call, returning the FULL response.

    Full, not just the text, because the citations are the only evidence
    that live search actually ran. Without them, "the source is quiet"
    and "the source is not plugged into X" are the same output — the
    exact confusion this file has already made once today.
    """
    import panel                                           # noqa: PLC0415
    from openinterests.data.http import post_json          # noqa: PLC0415
    key = os.environ.get("XAI_API_KEY")
    if not key:
        raise RuntimeError("XAI_API_KEY absent: the X source is not wired")
    body = {
        "model": os.environ.get("OI_XAI_MODEL", panel.XAI_MODEL),
        "messages": [{"role": "system", "content": prompt},
                     {"role": "user", "content": question}],
        "max_completion_tokens": 8000,
        "search_parameters": SEARCH,
    }
    return post_json("https://api.x.ai/v1/chat/completions", body,
                     headers={"Authorization": f"Bearer {key}"}, timeout=180)


def unpack(resp: dict) -> tuple:
    """(text, citations) from an OpenAI-compatible response."""
    if not isinstance(resp, dict):
        return "", []
    choices = resp.get("choices") or []
    msg = (choices[0].get("message") or {}) if choices else {}
    citations = (resp.get("citations")
                 or msg.get("citations")
                 or [])
    return (msg.get("content") or ""), list(citations)


def parse(text: str) -> list:
    """Ideas from the model's answer, tolerantly.

    A model that wraps its JSON in prose or a code fence has still
    answered; a run that throws that away pays for a call and reports
    nothing. What is NOT tolerated is inventing structure — a row missing
    `mechanism` is dropped, because a mechanism is the only thing this
    source exists to produce.
    """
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
    if not isinstance(rows, list):
        return []
    out = []
    for row in rows:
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
    """(kept, refused) — the two-account filter, applied at capture.

    Refusals are returned rather than dropped: without a trace, a refusal
    is indistinguishable from an idea never captured, and the sequence of
    refusals is what measures whether this source is worth its API bill.
    """
    kept, refused = [], []
    for row in rows:
        try:
            accounts = int(row.get("accounts") or 0)
        except (TypeError, ValueError):
            accounts = 0
        if accounts < MIN_ACCOUNTS:
            refused.append((row, f"{accounts} compte(s) — il en faut "
                                 f"{MIN_ACCOUNTS}"))
        elif not row.get("specifiable"):
            refused.append((row, "non spécifiable en règles déterministes"))
        else:
            kept.append(row)
    return kept, refused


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
        out.append({
            "kind": "x_mechanism", "scope": scope,
            "observation": (
                f"{mechanism} — déclencheur : "
                f"{str(row.get('trigger') or '').strip() or 'non précisé'} "
                f"· instruments : {', '.join(map(str, instruments)) or '—'} "
                f"· {row.get('accounts')} comptes distincts."),
            "n": int(row.get("accounts") or 0), "mean_r": None,
            "id": hashlib.sha256(
                f"x_mechanism:{scope}".encode()).hexdigest()[:12]})
    return out


def harvest_x(caller=None) -> dict:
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
    resp = caller(QUESTION, "Réponds pour les dernières 24 heures.")
    # A caller may hand back the full response or just its text; both are
    # accepted so the tests can stay strings while production carries the
    # citations that prove live search ran.
    text, citations = (unpack(resp) if isinstance(resp, dict)
                       else (resp or "", []))
    raw = parse(text)
    kept, refused = qualify(raw)
    return {"seen": len(raw), "kept": to_anomalies(kept), "refused": refused,
            "raw_len": len(text), "raw_prefix": text[:400],
            "citations": citations}


def render(result: dict, pool: Path) -> str:
    out = ["# Moisson X — les mécanismes discutés ces 24 heures", ""]
    cites = result.get("citations") or []
    if cites:
        out.append(f"Recherche live : **{len(cites)} citation(s)** — le "
                   "modèle a bien lu X.")
    else:
        # The line that turns an assumption into a reading. Without it,
        # "X was quiet" and "we never plugged into X" produce the same
        # page, which is how the first live run wasted a day.
        out.append("**ZÉRO citation** : le modèle a répondu de mémoire, "
                   "pas depuis X. Tant que cette ligne dit zéro, cette "
                   "source n'est pas la source qu'on croit interroger, et "
                   "un résultat vide ne dit rien du marché.")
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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pool", default=hv.POOL)
    ap.add_argument("--captured", default=None,
                    help="capture date (YYYY-MM-DD); required with --write")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    pool = Path(args.pool)
    if not pool.is_absolute():
        pool = REPO / pool
    try:
        result = harvest_x()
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
    if args.write:
        if not args.captured:
            print("--write requires --captured YYYY-MM-DD")
            return 2
        fresh = hv.to_write(result["kept"], pool)
        pool.parent.mkdir(parents=True, exist_ok=True)
        with pool.open("a", encoding="utf-8") as fh:
            for item in fresh:
                row = hv.entry(item, args.captured)
                row["source"] = "x"
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"{len(fresh)} idée(s) ajoutée(s) à {pool}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
