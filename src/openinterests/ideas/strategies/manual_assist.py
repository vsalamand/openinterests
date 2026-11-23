"""A MANUAL TRADE'S ASSISTED PRICES, SERVED BY THE STRATEGY EDITOR'S PROCESS (manual trade process mandate §1.3, lot 2b):
Entry Limit, Stop, Target on the chart's unit (`entry_options.manual_options`, the Builder's own levels, Fib, EMAs and
swings), from the candles of the network the order goes to, closed now and kept a minute; the preparation's own prices as
anchors. Here and not in the approval service: no order path imports the strategies package (`test_strategies_guard`) —
a price offered is only typed into the preparation, which the desk then sizes and gates as any typed price."""
from __future__ import annotations

import time
from decimal import Decimal

from openinterests.orders import manual
from openinterests.market import candles as cd
from openinterests.ideas import plans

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
            #: THE SERIES A DEFERRED REQUEST READ, KEPT TO ITS UNIT'S CLOSE (Codex adversarial review of fbefbab2): asked
            #: again, it reads only the rest
            part = cache.setdefault(("part", coin, unit, now_ms // UNIT_MS[unit]), {})

            def read(r):
                if r in part:
                    return part[r]
                interval, n = unit if r[0] == "unit" else r[0], r[1]
                try:
                    got = cd.read(coin, interval, now_ms - n * cd.INTERVAL_MS[interval], now_ms, post=post, pacer=pacer)
                except cd.Deferred as later:                # its bound reached: the request answers the wait
                    return later
                except Exception as exc:                    # noqa: BLE001 — not read: said, never guessed
                    return f"{interval} candles not read ({type(exc).__name__})"
                part[r] = got
                return got
            #: THE THREE SERIES ASKED TOGETHER (2026-11-04: one after the other, 0.38 s each from the VPS)
            from concurrent.futures import ThreadPoolExecutor
            from openinterests.account.files import carried
            with ThreadPoolExecutor(max_workers=len(READS)) as pool:            # each read in the request's context
                series = list(pool.map(carried(read), READS))
            later = [x for x in series if isinstance(x, cd.Deferred)]
            if later:
                raise cd.Deferred(max(x.seconds for x in later))
            cache.pop(("part", coin, unit, now_ms // UNIT_MS[unit]), None)
            hit = (time.monotonic(), *series, now_ms // UNIT_MS[unit])
            cache[(coin, unit)] = hit
        _t, unit_c, daily, four, _close = hit
        out = eo.manual_options(unit_c, daily, four, unit=unit, at_ms=now_ms, direction=d.get("direction", "long"),
                                price=Decimal(str(mid)), entry=d.get("entry") if d.get("kind") == "limit" else None,
                                stop=d.get("stop"), target=d.get("target"), sz=sizes[coin],
                                reference="price" if d.get("reference") == "price" else "entry",
                                #: THE MOVE A FIB'S PRICE WAS TAKEN ON (R2): kept, first, whatever the unit shown
                                frozen=(d.get("entry_opt") or {}).get("move") if d.get("kind") == "limit" else None)
        #: EACH OPTION ITS UNIT AND THAT UNIT'S LAST CLOSE — a move's levels their move's (a 4H move kept, read on 1H)
        def stamped(o):
            u = o.get("unit") or unit
            return dict(o, unit=u, close_ms=manual.last_close(u, now_ms))
        for k in ("entry", "stop", "target"):
            out[k] = [stamped(o) for o in out.get(k) or ()]
        out["moves"] = [dict(m, levels=[stamped(o) for o in m.get("levels") or ()]) for m in out.get("moves") or ()]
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
                #: SPENT AS ITS CANDLES ARE (Codex adversarial review of 5f181104: read outside every share, 20 each
                #: time its few seconds passed — 200 in a minute of refreshes): Hyperliquid's weight, 20
                if pacer is not None:
                    pacer.spend(cd.BASE_WEIGHT)
                seen = (clock(), post({"type": "metaAndAssetCtxs"}))
                cache["market"] = seen
            meta, ctxs = seen[1]
            sizes = {a["name"]: int(a["szDecimals"]) for a in meta["universe"]}
            ctx = next((c for a, c in zip(meta["universe"], ctxs) if a["name"] == coin), {})
            mid = ctx.get("midPx") or ctx.get("markPx")
        except cd.Deferred as later:                        # past its pacer's bound: asked again after the wait
            return dict(none, wait=later.seconds)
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
        elif body.get("reference") == "order":
            #: AN ORDER ON THE BOOK (manual trade mandate §0decies): its Stop and Target measured from its entry
            d = {"direction": "short" if body.get("direction") == "short" else "long", "kind": "limit",
                 **{k: str(body[k]) for k in ("entry", "stop", "target") if body.get(k)}}
        else:
            d = dict(manual.draft(root, coin) or {"direction": "long"})
        if body.get("refresh"):
            return {"refresh": refresh(coin, d, mid, sizes, now_ms)}
        try:
            out = options(coin, unit, d, mid, sizes, now_ms) if unit in eo.MANUAL_UNITS else dict(none)
        except cd.Deferred as later:
            #: DEFERRED (Codex adversarial review of fbefbab2: held inside the request up to the proxy's 120 s, 502):
            #: the wait said, the series read kept — its page asks again then
            return dict(none, unit=unit, wait=later.seconds)
        #: THE PRICES SET, FOR THE FIELD'S RR (R5): a limit's entry, the stop, the Target
        return dict(out, unit=unit,
                    chosen={k: d.get(f"{k}_from") for k in ("entry", "stop", "target") if d.get(f"{k}_from")},
                    set={k: d.get(k) for k in ("stop", "target") if d.get(k)}
                    | ({"entry": d["entry"]} if d.get("kind") == "limit" and d.get("entry") else {}))

    def refresh(coin, d, mid, sizes, now_ms) -> dict:
        """EACH ASSISTED PRICE TAKEN, CHECKED AT ITS UNIT'S CLOSE (R2, reviews/47, ratified by Vincent 2026-11-07: « un
        prix pris ne bouge jamais tout seul » — never recomputed): its price kept; its side judged — the Entry against
        the price now, the Stop against the Entry —, why said when it no longer serves. A typed price and the Target are
        never here."""
        got = {}
        short = d.get("direction") == "short"
        for k in ("entry", "stop"):
            opt = d.get(f"{k}_opt")
            if not opt or opt.get("unit") not in eo.MANUAL_UNITS or (k == "entry" and d.get("kind") != "limit") \
                    or d.get(k) in (None, ""):
                continue
            v = Decimal(str(d[k]))
            ref = Decimal(str(mid)) if k == "entry" else Decimal(str(d["entry"])) if d.get("kind") == "limit" and d.get("entry") \
                else Decimal(str(mid))
            word = "price" if k == "entry" or d.get("kind") != "limit" else "entry"
            #: A STOP AT THE ENTRY IS SAID SO, AS THE WINDOW SAYS IT (independent review of the built windows)
            if k == "stop" and v == ref:
                why = f"at the {word}"
            elif k == "entry":
                why = None if (v > ref if short else v < ref) else ("under the price" if short else "above the price")
            else:
                why = None if (v > ref if short else v < ref) else (f"under the {word}" if short else f"above the {word}")
            close = manual.last_close(opt["unit"], now_ms)
            item = {"name": opt["name"], "unit": opt["unit"], "close_ms": close, **({"move": opt["move"]} if opt.get("move") else {})}
            got[k] = dict(item, why=why) if why else dict(item, price=d[k], words=d.get(f"{k}_from") or opt["name"])
        return got
    return run
