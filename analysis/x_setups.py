#!/usr/bin/env python3
"""LE FLUX QUOTIDIEN DES SETUPS X — bras témoin `x-setups-1.0`.

    PYTHONPATH=src ./.venv/bin/python analysis/x_setups.py --window 0633
    PYTHONPATH=src ./.venv/bin/python analysis/x_setups.py --window 1300 --write

Vincent, 2026-08-23 : *« Les traders sur X publient tous les jours des
setups. Un setup publié un jour est périmé le lendemain. Il faut
l'utiliser quotidiennement. […] Le but de tout ça est surtout de
découvrir des setups qui marchent et des traders qui performent. »*
Round comex daily-x-setups-v1, 4/4 voix, verdicts persistés dans
docs/consult/2026-08-23-daily-x-setups-answers.md.

CE QUE C'EST, ET CE QUE CE N'EST PAS
------------------------------------
Chaque setup CONCRET publié sur X (instrument, sens, niveau d'entrée,
invalidation, cible, auteur, lien) devient une carte témoin dans son
propre ruleset, résolue par notre résolveur sur les bougies Binance 5m
locales. JAMAIS publiée, JAMAIS poolée avec quoi que ce soit d'autre :
l'objet mesuré est L'ALPHA DE X — le R par auteur et par type de setup —
pas notre lecture. La clause « les cartes produit ne sont jamais
extraites par un LLM » reste vraie du produit ; ces cartes-ci portent
`source: llm-extracted` en toutes lettres, et le dissentiment de Grok
(« clause violée en pratique ») est enregistré au doc de réponses —
c'est exactement ce que ce bras tranche par la donnée.

LE FIREWALL MÉTRIQUE (siège ChatGPT/Risk) : aucune décision produit ne
s'optimise sur ce bras sans pré-enregistrement. Continuer ou arrêter la
collecte est la seule décision qu'il alimente directement.

LA GARDE ANTI-HALLUCINATION, 4/4, LA CONDITION POUR QUE LE R VAILLE
PREUVE : Grok peut inventer un prix, et un prix inventé fabrique un R
qui a l'air mesuré. Donc, AVANT toute journalisation, rejet déterministe
et compté : URL du post obligatoire ; instrument résolvable localement ;
cohérence interne du plan (long : invalidation < entrée < cible) ;
niveau d'entrée à moins de SPOT_BOUND_PCT du spot local au moment de la
capture (5 % majors / 10 % alts — chiffre délégué par Vincent le
2026-08-23, « prends le chiffre qui a le plus de sens ») ; niveau pas
déjà touché AVANT la capture (siège Claude : un niveau déjà pris rend le
« toucher » ambigu). Chaque motif de rejet est compté : sans les
agrégats, la dérive de Grok est invisible (siège ChatGPT).

PÉREMPTION (Vincent : « périmé le lendemain ») : horizon déclaré par
l'auteur s'il existe, sinon FIN DE JOURNÉE UTC, plafond 24 h. À
l'expiration sans touche : no_fill ; rempli et non résolu : clôture au
dernier prix (le résolveur le fait déjà — mark-to-market, jamais de
position témoin éternelle).

ANTI-SURVIVORSHIP : tout setup spécifiable est capté, aucun tri par
qualité perçue ; l'URL est journalisée au moment de la capture, ce qui
rend DÉTECTABLE la suppression a posteriori des posts perdants (siège
Claude — c'est une donnée en soi).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "analysis"))
sys.path.insert(0, str(REPO / "scripts"))

from openinterests.cards import journal as journal_mod   # noqa: E402
from openinterests.cards.ruleset import X_SETUPS_RULESET  # noqa: E402
from openinterests.cards.schema import iso                # noqa: E402
from openinterests.intraday import session as S           # noqa: E402

#: L'écart maximal entre le niveau d'entrée déclaré et le spot local au
#: moment de la capture. Vincent a délégué le chiffre (2026-08-23) ; le
#: milieu argumenté des trois propositions des sièges (0,8 / 5-10 / 15)
#: est retenu : 0,8 % ne garderait que le scalping immédiat, 15 % laisse
#: passer l'absurde. Un niveau au-delà est un rejet compté, jamais une
#: carte.
SPOT_BOUND_PCT = {"majors": 5.0, "alts": 10.0}
MAJORS = ("BTC", "ETH")

#: La durée de vie par défaut et son plafond.
EXPIRY_CAP_H = 24

#: LA QUESTION, FIGÉE (2026-08-23) — la troisième, après la moisson
#: mécanismes (2026-08-12) et sa sœur week-end (2026-08-23). Même
#: doctrine : une question qui bouge est une règle de sélection
#: déguisée. LE MODÈLE RAPPORTE, NOTRE CODE JUGE : aucun filtre de
#: qualité dans le prompt — les gardes vivent ici, comptées.
SETUPS_QUESTION = """Tu es un extracteur de SETUPS DE TRADING CONCRETS
publiés sur X {window}.

Mission : extraire les setups intraday/court-terme PRÉCIS sur les
cryptomonnaies liquides (BTC, ETH, SOL, XRP, DOGE, BNB, ZEC, HYPE) —
c'est-à-dire les posts qui donnent un PLAN CHIFFRÉ : un niveau d'entrée,
une invalidation (stop) et/ou une cible.

### Format de sortie (strict)
Réponds UNIQUEMENT par un tableau JSON. Chaque objet contient :
{{
  "instrument": "BTC" (un seul symbole par entrée),
  "direction": "long" | "short",
  "entry": 115200.0,
  "invalidation": 114500.0,
  "target": 117000.0,
  "horizon_h": 8 ou null (nombre d'heures si l'auteur le dit),
  "setup_type": "breakout-retest" (le type de setup dans les mots de
                 l'auteur, court),
  "accounts": [{{"handle": "@xxx",
                "post_url": "https://x.com/xxx/status/ID"}}],
  "quote": "la phrase exacte du post qui porte les niveaux",
  "strength": "strong" | "moderate" | "weak"
}}

Règles :
- Ne mets QUE des comptes et des URLs réellement lus : n'invente jamais
  une URL, ne la reconstruis pas.
- Recopie les niveaux EXACTEMENT comme publiés — jamais arrondis, jamais
  déduits d'un graphique sans chiffre écrit.
- Un post sans niveau chiffré n'est PAS un setup : ignore-le.
- Ne filtre pas sur la qualité perçue : le tri se fait ensuite, chez
  nous, et chaque rejet est compté.
- Si l'invalidation ou la cible manque, mets null — ne complète jamais.
- Si aucun setup : [].

### Stratégie de recherche obligatoire
BUDGET : au plus TROIS appels de recherche, 5-6 résultats chacun.
Combine symboles (BTC OR ETH OR SOL OR XRP OR DOGE OR BNB…) et
marqueurs de plan chiffré (entry OR long OR short OR stop OR target OR
TP OR SL OR invalidation OR "if we reclaim" OR "break below").
N'écarte AUCUN compte a priori — le but est de découvrir des setups qui
marchent et des TRADERS QUI PERFORMENT, pas de présumer qui performe.
Explore threads et réponses. Temps : strictement la fenêtre indiquée."""

WINDOWS = {
    "0633": "publiés depuis hier 13:00 UTC (fenêtre du matin : Asie et "
            "Londres, plus la nuit américaine)",
    "1300": "publiés depuis 06:30 UTC ce matin (fenêtre pré-New York, "
            "celle où l'intraday du jour se publie)",
}


def question(window: str) -> str:
    return SETUPS_QUESTION.format(window=WINDOWS[window])


def _spot_and_touched(asset: str, capture_ts: int, cache_dir: Path):
    """(spot local, niveau->déjà touché aujourd'hui ?) depuis le cache 5m
    du scan — local, causal, jamais le réseau. Cache absent ou muet
    aujourd'hui : (None, None) — ON REFUSE DE JUGER, on ne devine pas
    (l'inversion R-05 : l'absence de donnée n'est pas une donnée)."""
    import intraday_scan as scan
    path = cache_dir / scan.cache_path(asset).name
    if not path.exists():
        return None, None
    day = S.day_of(capture_ts)
    todays = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        try:
            c = json.loads(ln)
        except ValueError:
            continue
        if day <= c["t"] < capture_ts:
            todays.append(c)
    if not todays:
        return None, None
    spot = float(todays[-1]["c"])

    def touched(level: float) -> bool:
        return any(float(c["l"]) <= level <= float(c["h"]) for c in todays)
    return spot, touched


def qualify(rows: list, capture_ts: int, assets: tuple,
            cache_dir: Path) -> tuple:
    """(gardés, rejets comptés par motif). Chaque garde est déterministe
    et chaque rejet laisse son motif — la version qui juge en silence est
    celle qui laisse une dérive de Grok invisible."""
    kept, rejected = [], {}

    def reject(motif):
        rejected[motif] = rejected.get(motif, 0) + 1

    for row in rows or []:
        if not isinstance(row, dict):
            reject("not_a_dict")
            continue
        asset = str(row.get("instrument") or "").upper().strip()
        if asset not in assets:
            reject("unresolvable_instrument")
            continue
        direction = str(row.get("direction") or "").lower()
        if direction not in ("long", "short"):
            reject("no_direction")
            continue
        accounts = [a for a in (row.get("accounts") or [])
                    if isinstance(a, dict) and a.get("handle")
                    and str(a.get("post_url") or "").startswith("http")]
        if not accounts:
            reject("no_url")
            continue
        try:
            entry = float(row["entry"])
            inval = float(row["invalidation"])
        except (KeyError, TypeError, ValueError):
            reject("no_levels")
            continue
        target = row.get("target")
        try:
            target = float(target) if target is not None else None
        except (TypeError, ValueError):
            target = None
        sign = 1.0 if direction == "long" else -1.0
        # Cohérence interne (4/4) : pour un long, stop < entrée < cible.
        if sign * (entry - inval) <= 0 or (
                target is not None and sign * (target - entry) <= 0):
            reject("incoherent_plan")
            continue
        if target is None:
            # Pas de cible publiée : géométrie 2R par défaut, MARQUÉE —
            # la cible par défaut est la nôtre, jamais celle de l'auteur.
            target = entry + sign * 2.0 * abs(entry - inval)
            row["default_target"] = True
        spot, touched = _spot_and_touched(asset, capture_ts, cache_dir)
        if spot is None:
            reject("no_local_tape")
            continue
        bound = SPOT_BOUND_PCT["majors" if asset in MAJORS else "alts"]
        if 100.0 * abs(entry - spot) / spot > bound:
            reject("level_too_far_from_spot")
            continue
        if touched(entry):
            reject("already_touched")
            continue
        row.update({"asset": asset, "direction": direction, "entry": entry,
                    "invalidation": inval, "target": target,
                    "accounts": accounts})
        kept.append(row)
    return kept, rejected


def _expiry_ts(row: dict, capture_ts: int) -> int:
    h = row.get("horizon_h")
    try:
        h = float(h) if h is not None else None
    except (TypeError, ValueError):
        h = None
    eod = S.day_of(capture_ts) + S.DAY_S
    if h and h > 0:
        return min(capture_ts + int(h * 3600),
                   capture_ts + EXPIRY_CAP_H * 3600)
    return min(eod, capture_ts + EXPIRY_CAP_H * 3600)


def card_id_for(row: dict, capture_ts: int) -> str:
    """Déterministe par (auteur, actif, sens, niveau, jour) : le tir de
    13:00 qui re-voit le post du matin retombe sur le MÊME id, et le
    dédoublonnage devient une propriété au lieu d'une discipline."""
    author = (row["accounts"][0]["handle"] or "").lower()
    key = (f"{author}:{row['asset']}:{row['direction']}:"
           f"{round(float(row['entry']), 2)}:{S.day_of(capture_ts)}")
    return "xs-" + hashlib.sha256(key.encode()).hexdigest()[:20]


def to_card(row: dict, capture_ts: int, window: str) -> dict:
    dt = datetime.fromtimestamp(capture_ts, timezone.utc)
    weekend = not S.is_weekday(S.day_of(capture_ts))
    author = row["accounts"][0]["handle"]
    return {
        "card_id": card_id_for(row, capture_ts),
        "created_at": iso(dt),
        "meta": {"generated_at": iso(dt), "brief_hash": "0" * 64,
                 "lexicon_version": "0.6", "model_id": "grok-x-setups"},
        "asset": row["asset"], "timeframe": "intraday",
        "direction": row["direction"],
        "entry_zone": {"min": row["entry"], "max": row["entry"]},
        "invalidation": round(row["invalidation"], 4),
        "targets": [round(row["target"], 4)],
        "horizon_expiry": iso(datetime.fromtimestamp(
            _expiry_ts(row, capture_ts), timezone.utc)),
        "confidence": "low", "status": "open",
        "context": {
            "arm": "x", "family": _slug(row.get("setup_type") or "unspecified"),
            "author": author,
            "authors": [a["handle"] for a in row["accounts"]],
            "post_url": row["accounts"][0]["post_url"],
            "quote": str(row.get("quote") or "")[:280],
            "strength": row.get("strength"),
            "default_target": bool(row.get("default_target")),
            "fenetre_capture": window,
            "source": "llm-extracted",
            "weekend": weekend,
            "hour_bucket": int((capture_ts % S.DAY_S) // 3600),
        },
        # management None = sémantique TOUCH standard du résolveur : la
        # carte se remplit quand le niveau est touché, jamais avant.
        "ruleset": X_SETUPS_RULESET, "management": None,
    }


def _slug(text: str) -> str:
    out = "".join(ch if ch.isalnum() else "-" for ch in text.lower())
    return "-".join(p for p in out.split("-") if p)[:40] or "unspecified"


def existing_ids(journal_path: Path) -> set:
    if not journal_path.exists():
        return set()
    out = set()
    for ln in journal_path.read_text(encoding="utf-8").splitlines():
        if '"xs-' not in ln:
            continue
        try:
            out.add(json.loads(ln).get("card_id"))
        except ValueError:
            continue
    return out


def capture(window: str, capture_ts: int, journal_path: Path,
            cache_dir: Path, caller=None, assets=None,
            write: bool = False) -> dict:
    import harvest_x
    import intraday_scan as scan
    caller = caller or harvest_x._vendor_call
    assets = tuple(assets if assets is not None else scan.ASSETS)
    resp = caller(question(window), "Réponds pour la fenêtre indiquée.")
    text, searches, citations = (harvest_x.unpack(resp)
                                 if isinstance(resp, dict)
                                 else (resp or "", [], []))
    rows = harvest_x.parse_array(text)
    kept, rejected = qualify(rows, capture_ts, assets, cache_dir)
    seen_ids = existing_ids(journal_path)
    emitted = 0
    ts_iso = iso(datetime.fromtimestamp(capture_ts, timezone.utc))
    for row in kept:
        card = to_card(row, capture_ts, window)
        if card["card_id"] in seen_ids:
            rejected["duplicate"] = rejected.get("duplicate", 0) + 1
            continue
        if write:
            journal_mod.emit_raw(card, ts_iso, journal_path,
                                 reason="x-setups raw")
        seen_ids.add(card["card_id"])
        emitted += 1
    return {"window": window, "seen": len(rows), "kept": len(kept),
            "emitted": emitted, "rejected": rejected,
            "searches": searches, "n_citations": len(citations)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--window", choices=tuple(WINDOWS), required=True)
    ap.add_argument("--journal", default="data/filtered_cards.jsonl")
    ap.add_argument("--cache-dir", default="data")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--prompt", action="store_true",
                    help="print the fixed question and exit")
    args = ap.parse_args(argv)
    if args.prompt:
        print(question(args.window))
        return 0
    journal_path = Path(args.journal)
    if not journal_path.is_absolute():
        journal_path = REPO / journal_path
    cache_dir = Path(args.cache_dir)
    if not cache_dir.is_absolute():
        cache_dir = REPO / cache_dir
    import time
    now = int(time.time())
    try:
        result = capture(args.window, now, journal_path, cache_dir,
                         write=args.write)
    except Exception as exc:  # noqa: BLE001 — même doctrine que harvest_x :
        # une panne n'est pas une journée calme, le compteur ne doit pas
        # avancer dessus, et l'exit non nul le dit au runner.
        print("# x-setups — LA SOURCE EST EN PANNE\n")
        print(f"`{type(exc).__name__}` : {exc}")
        return 1
    # LE COMPTEUR DE SANTÉ (4/4) : une ligne JSON par tir dans cron.log —
    # captés / rejetés par motif / émis. « Un jour à zéro est-il un
    # marché calme ou une panne ? » se répond en lisant cette ligne.
    print("x-setups " + json.dumps(result, sort_keys=True,
                                   ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
