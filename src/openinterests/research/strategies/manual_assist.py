"""A MANUAL TRADE'S ASSISTED PRICES, SERVED BY THE STRATEGY EDITOR'S PROCESS (manual trade process mandate §1.3, lot 2b):
Entry Limit, Stop, Target on the chart's unit (`entry_options.manual_options`, the Builder's own levels, Fib, EMAs and
swings), from the candles of the network the order goes to, closed now and kept a minute; the preparation's own prices as
anchors. Here and not in the approval service: no order path imports the strategies package (`test_strategies_guard`) —
a price offered is only typed into the preparation, which the desk then sizes and gates as any typed price."""
from __future__ import annotations

import time
from decimal import Decimal

from openinterests.research import manual
from openinterests.research.momentum_breakout import candles as cd, plans

from . import entry_options as eo

#: THE CANDLES READ PER UNIT: the unit's own for its swings and EMAs, the Daily and 4h for the key levels
READS = (("unit", 320), ("1d", 800), ("4h", 60))
#: CLOSED CANDLES DO NOT CHANGE BEFORE THEIR UNIT'S NEXT CLOSE (Vincent's test, 2026-11-03: the menu was slow to fill):
#: kept until it, an hour at most
KEEP_S = 3600
#: THE MARKET READ ONCE FOR A FEW SECONDS (Vincent, 2026-11-04: « charger les prix proposés »): Entry then Stop opened
#: within seconds read it twice; its mid only says which side of the price now an option stands — Confirm reads afresh
MARKET_KEEP_S = 5
UNIT_MS = {"1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}


def assisted(root, *, post, clock=time.time, pacer=None):
    """`run(body)` for `/api/strategies/assisted`: `{coin, unit}` → `{entry, stop, target, unknown, chosen}`, or why none
    in `unknown["*"]` — never a guessed price."""
    cache = {}

    def options(coin, unit, d, mid, sizes, now_ms):
        """The options of `unit` for the preparation `d`, each carrying its unit and the close it was computed at."""
        hit = cache.get((coin, unit))
        if hit is None or time.monotonic() - hit[0] > KEEP_S or hit[4] != now_ms // UNIT_MS[unit]:
            def read(interval, n):
                try:
                    return cd.read(coin, interval, now_ms - n * cd.INTERVAL_MS[interval], now_ms, post=post, pacer=pacer)
                except Exception as exc:                    # noqa: BLE001 — not read: said, never guessed
                    return f"{interval} candles not read ({type(exc).__name__})"
            #: THE THREE SERIES ASKED TOGETHER (2026-11-04: one after the other, 0.38 s each from the VPS)
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=len(READS)) as pool:
                series = list(pool.map(lambda r: read(unit if r[0] == "unit" else r[0], r[1]), READS))
            hit = (time.monotonic(), *series, now_ms // UNIT_MS[unit])
            cache[(coin, unit)] = hit
        _t, unit_c, daily, four, _close = hit
        out = eo.manual_options(unit_c, daily, four, unit=unit, at_ms=now_ms, direction=d.get("direction", "long"),
                                price=Decimal(str(mid)), entry=d.get("entry") if d.get("kind") == "limit" else None,
                                stop=d.get("stop"), step=lambda v: plans.price_step(Decimal(str(v)), sizes[coin]),
                                sz=sizes[coin], reference="price" if d.get("reference") == "price" else "entry")
        close = manual.last_close(unit, now_ms)
        for k in ("entry", "stop", "target"):
            out[k] = [dict(o, unit=unit, close_ms=close) for o in out.get(k) or ()]
        #: A MARKET WITHOUT CANDLES ON THIS UNIT SAYS SO (Vincent's test, 2026-11-06: ZEC's windows empty on Testnet,
        #: its reasons kept but never shown) — the window's one line, never an empty list
        if isinstance(unit_c, list) and not unit_c and not any(out[k] for k in ("entry", "stop", "target")):
            out["unknown"] = dict(out.get("unknown") or {}, **{"*": f"No {eo.ui_unit(eo.MANUAL_UNITS[unit])} candles for {coin}"})
        return out

    def run(body: dict) -> dict:
        coin, unit = str(body.get("coin") or ""), str(body.get("unit") or "")
        none = {"unit": unit, "entry": [], "stop": [], "target": []}
        if unit not in eo.MANUAL_UNITS and not body.get("refresh"):
            return dict(none, unknown={"*": "not available on this unit"})
        try:
            #: ONE READ OF THE MARKET PER OPENING (2026-11-03): the contracts' steps and the mid together, kept a few
            #: seconds (2026-11-04)
            seen = cache.get("market")
            if seen is None or clock() - seen[0] > MARKET_KEEP_S:
                seen = (clock(), post({"type": "metaAndAssetCtxs"}))
                cache["market"] = seen
            meta, ctxs = seen[1]
            sizes = {a["name"]: int(a["szDecimals"]) for a in meta["universe"]}
            ctx = next((c for a, c in zip(meta["universe"], ctxs) if a["name"] == coin), {})
            mid = ctx.get("midPx") or ctx.get("markPx")
        except Exception as exc:                            # noqa: BLE001 — not read: said, never guessed
            return dict(none, unknown={"*": f"market not read ({type(exc).__name__})"})
        if coin not in sizes:
            return dict(none, unknown={"*": f"{coin} is not listed"})
        if mid is None:
            return dict(none, unknown={"*": "no price read"})
        now_ms = int(clock() * 1000)
        #: A POSITION'S MOVE STOP (§0quinquies.9, UX-M1 t6): its side, from the price now — never the preparation's
        if body.get("reference") == "price":
            d = {"direction": "short" if body.get("direction") == "short" else "long", "reference": "price"}
        else:
            d = dict(manual.draft(root, coin) or {"direction": "long"})
        if body.get("refresh"):
            return {"refresh": refresh(coin, d, mid, sizes, now_ms)}
        out = options(coin, unit, d, mid, sizes, now_ms) if unit in eo.MANUAL_UNITS else dict(none)
        return dict(out, unit=unit,
                    chosen={k: d.get(f"{k}_from") for k in ("entry", "stop", "target") if d.get(f"{k}_from")})

    def refresh(coin, d, mid, sizes, now_ms) -> dict:
        """EACH ASSISTED PRICE APPLIED, RECOMPUTED ON ITS OWN UNIT at its last close (mandate §1.3: until Confirm),
        whatever unit the chart shows — the Entry first, the Stop from it; a typed price and the Target are never
        here. An option gone or now on the wrong side: why, its price left as it was."""
        got = {}
        for k in ("entry", "stop"):
            opt = d.get(f"{k}_opt")
            if not opt or opt.get("unit") not in eo.MANUAL_UNITS or (k == "entry" and d.get("kind") != "limit"):
                continue
            out = options(coin, opt["unit"], d, mid, sizes, now_ms)
            o = next((x for x in out[k] if x["name"] == opt["name"]), None)
            if o is None or o.get("why"):
                #: NOT USABLE AT THIS CLOSE — not read, gone, or now on the wrong side: the choice kept, why said, its
                #: close the one it was checked at; never turned into a typed price (independent review of UX-M2)
                #: ITS OWN UNIT'S CANDLES FIRST (an EMA, a swing, a Fib read them), then the key levels' (Daily, 4h)
                unk = out.get("unknown") or {}
                #: A FIB NO LONGER PROPOSED (D3's guards): its own reason, never another option's
                fib_why = (out.get("fib") or {}).get("why") if opt["name"].startswith("Fib ") else None
                why = (o or {}).get("why") or fib_why or unk.get("swing") or unk.get("Fib") \
                    or next(iter(unk.values()), None) or "not available now"
                got[k] = {"name": opt["name"], "unit": opt["unit"], "why": why,
                          "close_ms": manual.last_close(opt["unit"], now_ms)}
                continue
            got[k] = {"price": o["price"], "words": o["words"], "name": o["name"], "unit": o["unit"],
                      "close_ms": o["close_ms"]}
            d = dict(d, **{k: o["price"]})
        return got
    return run
