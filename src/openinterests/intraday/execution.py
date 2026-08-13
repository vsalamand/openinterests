"""STAGE 5, second half — what the FILL costs.

The R chain has printed `exécution : n'existe pas` since it was written.
The book (stage 5's first half) prices the trades a portfolio rule
REFUSES; this prices the gap between the fill the journal assumes and
the fill a real order would have got.

WHY IT IS MEASURABLE AT ZERO CAPITAL
------------------------------------
Cards fill `at_signal` — at the close of the candle that produced the
signal. That is a convention, and a generous one: an order decided on a
close cannot print at that close, it prints at whatever the market
offers next. The difference is deterministic from candles we already
store, so the cost of execution is computable today without an order
ever being sent.

WHY IT IS A VIRTUAL LINK AND NOT A REALISED ONE
-----------------------------------------------
The journal's R is computed at the theoretical fill, by a resolver that
walks the entry zone. Nothing in the journal was ever filled at the
modelled price, so calling this link "realised" would dress a
recomputation as an observation — the exact move `géométrie` is already
refused for. It is reported as VIRTUAL, recomputed from candles, and
the chain says so.

That is not a weaker answer. The question stage 5 owes is "how much R
does execution cost", and a number recomputed identically by anyone with
the same candles answers it. What it cannot do is prove the modelled
fill is the fill a venue would have given — only paper-live can, and
CAPITAL-RULES already puts paper-live before any euro.

THE MODEL, AND ITS ONE ASSUMPTION
---------------------------------
A market order decided on a 5m close reaches the book in the next
candle. The modelled fill is that candle's OPEN — the first price
actually available, and the one a taker order would cross into.

Deliberately NOT the next candle's VWAP or its midpoint: both are
kinder than reality, because they average away the very moment everyone
else's stops and entries are firing. Between two defensible
conventions, this takes the one that flatters the system less — the
opposite of the choice that produced the +0.50R router lookahead.
"""
from __future__ import annotations

#: Missing an adjacent candle is a missing measurement, never a zero
#: cost. A card whose next candle is absent from the cache is DROPPED
#: from the census, and the census reports how many it dropped — a
#: silently-zero slippage would report execution as free, which is the
#: single most flattering error this module could make.
UNMEASURABLE = "next candle absent"


def modelled_fill(card: dict, candles: list) -> "tuple[float | None, str]":
    """`(price, why)` — the open of the candle after the signal.

    `candles` is the instrument's 5m cache, ascending by `t`.
    """
    ts = card.get("signal_ts") or card.get("ts")
    if ts is None:
        return None, "no signal timestamp"
    nxt = next((c for c in candles if c["t"] > ts), None)
    if nxt is None:
        return None, UNMEASURABLE
    return float(nxt["o"]), "next candle open"


def slip_r(card: dict, fill: float) -> "float | None":
    """The fill gap in R — negative when execution COSTS.

    R is the card's own unit: the distance from entry to invalidation.
    Expressing slippage in it is what makes this comparable across eight
    instruments whose prices differ by four orders of magnitude, and it
    is the same unit the north star is counted in.
    """
    entry = card.get("entry")
    stop = card.get("invalidation")
    direction = card.get("direction")
    if entry is None or stop is None or direction not in ("long", "short"):
        return None
    risk = abs(float(entry) - float(stop))
    if risk <= 0:
        return None
    # A long filled ABOVE its intended entry paid more: adverse. A short
    # filled below sold cheaper: adverse. One sign convention, and it is
    # the one where negative always means "this cost us".
    sign = 1.0 if direction == "long" else -1.0
    return round(-sign * (float(fill) - float(entry)) / risk, 4)


def census(cards: list, candles_by_asset: dict) -> dict:
    """The execution link over a population of cards.

    Returns the mean slippage in R, the n it rests on, and — the part
    that keeps it honest — the count it could NOT measure. A census that
    reported only the mean would let a cache gap read as free execution.
    """
    measured, dropped = [], 0
    for card in cards:
        candles = candles_by_asset.get(card.get("asset")) or []
        fill, _why = modelled_fill(card, candles)
        if fill is None:
            dropped += 1
            continue
        value = slip_r(card, fill)
        if value is None:
            dropped += 1
            continue
        measured.append(value)
    return {"n": len(measured), "dropped": dropped,
            "mean_r": (sum(measured) / len(measured)) if measured else None,
            "worst_r": min(measured) if measured else None,
            "values": measured}


def render(result: dict) -> str:
    out = ["### Étape 5 — ce que le REMPLISSAGE coûte", ""]
    if not result["n"]:
        out.append("Aucune carte mesurable : la bougie suivant le signal "
                   "manque au cache. Ce n'est pas une exécution gratuite, "
                   "c'est une exécution non mesurée.")
        out.append("")
        return "\n".join(out)
    out.append(f"Glissement moyen : **{result['mean_r']:+.3f}R** par carte "
               f"(n={result['n']}, pire {result['worst_r']:+.3f}R).")
    out.append("")
    out.append("Modèle : un ordre décidé sur une clôture 5m est rempli à "
               "l'OUVERTURE de la bougie suivante — le premier prix "
               "réellement disponible. Ni le VWAP ni le milieu de la "
               "bougie suivante, qui sont tous deux plus cléments que la "
               "réalité parce qu'ils moyennent l'instant précis où les "
               "stops des autres se déclenchent.")
    if result["dropped"]:
        out.append("")
        out.append(f"**{result['dropped']} carte(s) non mesurable(s)** "
                   "(bougie suivante absente du cache) — exclues, jamais "
                   "comptées à zéro : un glissement nul par défaut "
                   "rapporterait l'exécution comme gratuite.")
    out.append("")
    out.append("**VIRTUEL, jamais réalisé** : le R du journal est calculé "
               "au prix théorique, et aucune carte n'a jamais été remplie "
               "au prix modélisé. Habiller ce recalcul en observation "
               "serait exactement ce qu'on refuse déjà pour la géométrie.")
    out.append("")
    return "\n".join(out)
