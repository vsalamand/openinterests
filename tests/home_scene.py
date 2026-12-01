"""THE HOME'S SCENES (lot H1): Markets' facts of a real capture (`tests/fixtures/market_reading/real-capture-2026-11-30`,
357 markets) and the Break / Bounce engine's views of a close (`hypotheses.view`, as `hypotheses.judge` returns it, its
`publishable` set, its Decimals as strings — the document `ideas/home_ideas.VIEWS` the pass writes) at that capture's
prices: no view, zero, one, several Ready, all out of their zone, and the same with the capture late. Shared by the
Home's tests and its captures."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from openinterests.app import columns
from openinterests.ideas import hypotheses as hx, system_rules

HERE = Path(__file__).resolve().parent
REAL = HERE / "fixtures" / "market_reading" / "real-capture-2026-11-30.json.gz"
H4 = hx.H4
RULES = system_rules.latest(hx.SYSTEM)
F, U, N, X = hx.FAVORABLE, hx.UNFAVORABLE, hx.NEUTRAL, hx.NOT_READ


def real():
    """`(capture, bases, facts document)` of the real capture."""
    doc = json.loads(gzip.decompress(REAL.read_bytes()))
    return doc["capture"], doc["bases"], doc["facts"]


def rows():
    cap, bases, facts = real()
    return columns.facts(cap, bases, facts, now_ms=cap["t_ms"])


def prices():
    """`home_ideas.read`'s `prices`, as `pages.home` builds them."""
    return {c: f.get("mark") for c, f in rows().items()}


def close_ms() -> int:
    cap, _b, _f = real()
    return cap["t_ms"] // H4 * H4


def view(coin, side, scenario, level, *, elements, atr, universe="Crypto", plan=None, publishable=True) -> dict:
    """One market's view as the engine returns it (`hypotheses.view`), with `publishable` and `held` (`judge`)."""
    first = close_ms() - 20 * H4
    state = hx.READY if plan else hx.WATCHING
    return {"coin": coin, "identity": f"{coin}:{side}:{scenario}:{first}", "state": state, "side": side,
            "scenario": scenario, "level": str(level), "invalidation": str(level),
            "configuration": hx.NAMES[(scenario, True)], "distance_atr_daily": str(atr),
            "execution": None if not plan else {"state": hx.EXECUTABLE, "toward": None},
            "plan": None if not plan else dict(plan, target_kind="next strong level",
                                               valid_until_ms=str(close_ms() + 5 * H4)),
            "universe": universe, "elements": elements, "publishable": publishable,
            "held": None if publishable else f"{universe}: session rule pending (spec §9.4)"}


def watching_views() -> list:
    """Seven Watching of Crypto at the capture's prices — the engine's ranking (count, fewer not read, distance in Daily
    ATR) is not their distance in % — and two held from publication (Stocks, Indices)."""
    out = [view("HYPE", "long", hx.BREAK, "66.10", elements={"a": F, "b": F}, atr="0.6"),         # 2.0 % away
           view("XRP", "short", hx.BOUNCE, "0.9300", elements={"a": F, "b": N}, atr="0.1"),        # 0.3 %
           view("LIT", "short", hx.BREAK, "2.700", elements={"a": F, "b": F}, atr="1.0"),          # 4.2 %
           view("WLFI", "long", hx.BOUNCE, "0.01250", elements={"a": F, "b": X}, atr="0.4"),       # 2.0 %
           view("TAO", "short", hx.BOUNCE, "185.0", elements={"a": F, "b": U}, atr="0.5"),         # 2.0 %
           view("ENA", "short", hx.BREAK, "0.09800", elements={"a": U, "b": U}, atr="0.2"),        # 1.0 %
           view("DOGE", "long", hx.BREAK, "0.06000", elements={"a": N, "b": N}, atr="0.9"),        # 4.0 %
           view("xyz:GOOGL", "long", hx.BREAK, "290.00", elements={"a": F, "b": F}, atr="0.1",
                universe="Stocks", publishable=False),
           view("xyz:SP500", "long", hx.BREAK, "7330.0", elements={"a": F, "b": F}, atr="0.1",
                universe="Indices", publishable=False)]
    return out


#: THE MARKET'S TAKER FEE THE ENGINE COUNTS THE NET RR WITH (CLAUDE.md, 2026-08-31: 0.045 %)
FEE = "0.00045"


def plan(side, *, close, worst, stop, target) -> dict:
    """A Ready's plan as the engine writes it: its net reward-to-risk COMPUTED from the zone's worst price by the
    engine's own function (`hypotheses.net_rr`, O58) — never typed (ergonomics review of faff0cc0, finding 3)."""
    from decimal import Decimal as D_
    rr = hx.net_rr(s=hx.SIDES[side], worst=D_(worst), stop=D_(stop), target=D_(target), fee_rate=FEE)
    assert rr >= hx.parameters(RULES)["min_net_rr"], (side, close, rr)          # the engine would refuse it
    return dict(close=close, worst=worst, stop=stop, target=target, net_rr=str(rr))


#: AT THE CAPTURE'S PRICES: PAXG 3,621.6, xyz:GOLD 3,632.3, AAVE 92.522, kPEPE 0.003464, SOL 70.771
IN_PAXG = plan("short", close="3625.0", worst="3600.0", stop="3660.0", target="3520.0")
IN_GOLD = plan("short", close="3640.0", worst="3620.0", stop="3680.0", target="3540.0")
OUT_AAVE = plan("short", close="92.00", worst="90.00", stop="95.00", target="84.00")          # toward its stop, 0.6 %
OUT_KPEPE = plan("short", close="0.003440", worst="0.003400", stop="0.003550", target="0.003200")
OUT_SOL = plan("long", close="72.00", worst="73.50", stop="69.00", target="80.00")            # long, toward its stop
#: GOLD JUST ABOVE ITS ZONE, TOWARD ITS STOP (0.1 %): it lives and may come back in
OUT_GOLD = plan("short", close="3630.0", worst="3615.0", stop="3680.0", target="3540.0")
#: PAST THE ZONE'S FAR EDGE TOWARD THE TARGET: « Out of zone » until the engine's hourly pass ends it (`late`, on a
#: closed 1h candle) — the Home decides no end (D6, Q-LATE-PRICE, O59)
LATE_GOLD = plan("short", close="3660.0", worst="3645.0", stop="3700.0", target="3560.0")


def ready_views(state: str) -> list:
    """The Ready of a scene, in an order the engine's ranking changes (its count first)."""
    paxg = view("PAXG", "short", hx.BREAK, "3630.0", elements={"a": F}, atr="0.1", plan=IN_PAXG)
    if state in ("one", "stale"):
        return [paxg]
    aave = view("AAVE", "short", hx.BOUNCE, "93.00", elements={"a": F, "b": F}, atr="0.2", plan=OUT_AAVE)
    kpepe = view("kPEPE", "short", hx.BREAK, "0.003450", elements={"a": F, "b": N}, atr="0.3", plan=OUT_KPEPE)
    if state == "several":
        gold = view("xyz:GOLD", "short", hx.BOUNCE, "3650.0", elements={"a": N}, atr="0.2", plan=IN_GOLD,
                    universe="Commodities")
        return [paxg, aave, kpepe, gold]
    if state == "out":
        sol = view("SOL", "long", hx.BREAK, "71.50", elements={"a": F, "b": F, "c": F}, atr="0.5", plan=OUT_SOL)
        gold = view("xyz:GOLD", "short", hx.BOUNCE, "3650.0", elements={"a": N}, atr="0.2", plan=LATE_GOLD,
                    universe="Commodities")
        return [aave, kpepe, sol, gold]
    return []


def views(state: str) -> list:
    """THE SCENES: « none » (no view), « watching » (zero Ready), « one », « several » (2 in zone, 2 out), « out »
    (four Ready all out of their zone), « stale » (one Ready, the capture late — the caller says it). A market with a
    Ready has no Watching in view (one view per market, spec §6)."""
    if state == "none":
        return []
    return ready_views(state) + watching_views()


STATES = ("none", "watching", "one", "several", "out", "stale")


def outlook(at_ms=None) -> dict:
    """THE INTERPRETATION BRICK'S DOCUMENT of a scene, in its schema (`market.interpretation`: cells in their order, ⓘ
    text by its own `info`, stale after 25 h): framing 84's words of 1 Dec 05:00 UTC on the four classes — the scene
    has no Daily candles for the brick to compute them; the real Home reads the file its pass computed. Dated the
    morning of the capture's day."""
    from openinterests.market import interpretation as it
    cap, _b, _f = real()
    at = at_ms if at_ms is not None else cap["t_ms"] // 86_400_000 * 86_400_000 + 5 * 3_600_000
    words = (("Overall", "Overall", "Broad weakness", None), ("Crypto", "Crypto", "Downtrend", None),
             ("Stocks", "Stocks", "Broad weakness", None), ("Commodities", "Commodities", "Downtrend", None),
             ("FX", "FX · EUR", "Downtrend", "xyz:EUR"))
    doc = {"schema": it.SCHEMA, "at_ms": at, "close_ms": at // 86_400_000 * 86_400_000 - 86_400_000,
           "stale_after_ms": at + it.STALE_MS, "markets_listed": 75, "markets_read": 72,
           "cells": [{"cell": c, "label": lb, "word": w, **({"lead": ld} if ld else {})} for c, lb, w, ld in words],
           "overall": {"word": "Broad weakness"},
           "classes": {c: {"word": w, **({"lead": ld} if ld else {})} for c, _lb, w, ld in words if c != "Overall"}}
    doc["info"] = it.info(doc)
    return doc


OUTLOOK = outlook()


def doc(state: str) -> dict:
    """The pass's document (`home_ideas.VIEWS`) of a scene."""
    return {"system_id": RULES["id"], "version": RULES["version"], "close_ms": close_ms(),
            "at_ms": close_ms() + 60_000, "views": views(state)}


def page(state: str) -> str:
    """The Home of a scene, as the common pass renders it (`pages.home`'s composition), a minute after the capture —
    or, « stale », 2 h 18 min after it."""
    from openinterests.app import home_page
    from openinterests.ideas import home_ideas
    cap, _b, _f = real()
    t = cap["t_ms"]
    now = t + (2 * 60 + 18) * 60_000 if state == "stale" else t + 60_000
    current = not columns.is_stale(cap, now)
    got = home_ideas.read(views(state), prices(), RULES, current=current, now_ms=now,
                          closed_ms=close_ms() if state != "stale" else None)
    #: « NONE » IS THE HOME AS SERVED TODAY: no pass has written its views — unknown, never « nothing qualified »
    got["unread"] = state == "none"
    return home_page.page(got, OUTLOOK, updated_ms=close_ms() if state != "none" else None, checked_ms=t, now_ms=now,
                          current=current)
